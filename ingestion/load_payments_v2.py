"""Atomic, resumable ingestion into raw_finance_v2, never the V1 tables."""
import argparse
import csv
import hashlib
import io
import os
from contextlib import closing
from datetime import date
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from ingestion import generate_payments_v2 as simulator

DEFAULT_AS_OF = date(2025, 12, 31)
FETCH_SIZE = 10000
ROOT = Path(__file__).resolve().parents[1]

INSTALLMENT_COLUMNS = (
    "order_key", "installment_number", "expected_amount",
    "discount_amount", "due_date", "currency_code",
)
PAYMENT_COLUMNS = (
    "payment_id", "order_key", "installment_number", "payment_type",
    "payment_amount", "payment_date", "payment_method", "currency_code",
)
COPY_COMMANDS = {
    "payment_installments": (
        "COPY raw_finance_v2.payment_installments "
        "(order_key, installment_number, expected_amount, discount_amount, "
        "due_date, currency_code, _batch_id) FROM STDIN WITH (FORMAT CSV)"
    ),
    "payments": (
        "COPY raw_finance_v2.payments "
        "(payment_id, order_key, installment_number, payment_type, "
        "payment_amount, payment_date, payment_method, currency_code, _batch_id) "
        "FROM STDIN WITH (FORMAT CSV)"
    ),
}
CONTROL_SQL = """
SELECT batch_id::TEXT, order_count, first_order_key, last_order_key,
       orders_sha256, orderrows_sha256
FROM raw.order_ingestion_batches
WHERE batch_number = %s
"""
SOURCE_SQL = """
SELECT o.order_key, o.customer_key, d.calendar_date, o.currency_code,
       o.net_amount_local, o.net_amount_usd
FROM dev_gold.fct_orders o
LEFT JOIN dev_gold.dim_date d ON o.order_date_key = d.date_key
WHERE o.order_batch_id = %s::UUID
ORDER BY o.order_key
"""


def copy_rows(cur, table, rows, batch_id):
    if not rows:
        return 0
    columns = INSTALLMENT_COLUMNS if table == "payment_installments" else PAYMENT_COLUMNS
    if table not in COPY_COMMANDS:
        raise ValueError("Tabela de destino invalida")
    with io.StringIO(newline="") as buffer:
        writer = csv.writer(buffer)
        for row in rows:
            writer.writerow([row[column] for column in columns] + [batch_id])
        buffer.seek(0)
        cur.copy_expert(COPY_COMMANDS[table], buffer)
    return len(rows)


def generate_chunk(orders, cutoff, previous_key):
    installments = []
    payments = []
    for order_key, customer_key, order_date, currency, amount_local, amount_usd in orders:
        if (
            customer_key is None or order_date is None or currency is None
            or amount_local is None or amount_usd is None
        ):
            raise ValueError(f"Pedido incompleto na Gold: {order_key}")
        if previous_key is not None and order_key <= previous_key:
            raise ValueError(f"Pedido duplicado ou fora de ordem: {order_key}")
        previous_key = order_key
        if order_date > cutoff:
            raise ValueError(f"Pedido posterior a data de corte: {order_key}")
        i, p = simulator.generate_order(
            order_key=order_key,
            customer_key=customer_key,
            order_date=order_date,
            currency_code=currency,
            total_amount_local=amount_local,
            total_amount_usd=amount_usd,
            as_of=cutoff,
        )
        if not i or sum(row["expected_amount"] for row in i) != simulator.money(amount_local):
            raise ValueError(f"Parcelas nao reconciliadas: {order_key}")
        installments.extend(i)
        payments.extend(p)
    return installments, payments, previous_key


def generator_sha():
    return hashlib.sha256(Path(simulator.__file__).read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def load_batch(source_conn, writer_conn, batch_number, cutoff, simulate_failure=False):
    started = perf_counter()
    signature = (simulator.VERSION, generator_sha())
    with source_conn.cursor() as source_cur, writer_conn.cursor() as cur:
        # Serializes V2 executions (transaction-scoped lock).
        # No writes to the original raw schema.
        cur.execute("SELECT pg_advisory_xact_lock(27122026, 2)")
        source_cur.execute(CONTROL_SQL, (batch_number,))
        source = source_cur.fetchone()
        if source is None:
            raise RuntimeError(f"Lote comercial {batch_number} inexistente")
        source_id, expected_orders, first_expected, last_expected, orders_hash, rows_hash = source
        metadata = (source_id, cutoff, *signature, orders_hash, rows_hash)

        cur.execute("""
            SELECT source_batch_id::TEXT, as_of, generator_version,
                   generator_sha256, orders_sha256, orderrows_sha256
            FROM raw_finance_v2.payment_ingestion_batches
            WHERE source_batch_number = %s
        """, (batch_number,))
        existing = cur.fetchone()
        if existing is not None:
            if tuple(existing) != metadata:
                raise RuntimeError("Lote V2 existente com outro corte, origem ou gerador")
            if simulate_failure:
                raise RuntimeError("Teste de rollback exige lote ainda nao carregado")
            print("Lote V2 ja processado. Nenhum registro inserido.")
            return None

        # All V2 batches must share the same scenario and observation date.
        cur.execute("""
            SELECT DISTINCT as_of, generator_version, generator_sha256,
                            orders_sha256, orderrows_sha256
            FROM raw_finance_v2.payment_ingestion_batches
        """)
        expected_configuration = (cutoff, *signature, orders_hash, rows_hash)
        if any(tuple(row) != expected_configuration for row in cur.fetchall()):
            raise RuntimeError("Configuracao da carteira V2 divergente; nao misture cenarios")

        payment_batch_id = str(uuid4())
        orders_count = installments_count = movements_count = 0
        previous_key = first_key = None

        # Streaming server-side cursor; one repeatable-read Gold snapshot per batch.
        with source_conn.cursor(name="finance_v2_order_stream") as reader:
            reader.execute(SOURCE_SQL, (source_id,))
            while True:
                orders = reader.fetchmany(FETCH_SIZE)
                if not orders:
                    break
                if first_key is None:
                    first_key = orders[0][0]
                inst, movements, previous_key = generate_chunk(orders, cutoff, previous_key)
                installments_count += copy_rows(cur, "payment_installments", inst, payment_batch_id)
                movements_count += copy_rows(cur, "payments", movements, payment_batch_id)
                orders_count += len(orders)
                if orders_count % 100000 == 0:
                    print(f"  {orders_count:,}/{expected_orders:,} pedidos", flush=True)

        if (orders_count, first_key, previous_key) != (
            expected_orders, int(first_expected), int(last_expected)
        ):
            raise RuntimeError("Quantidade ou limites da Gold divergentes do lote Bronze")

        # Check NEW batch physically inserted; indexes limit rescans.
        cur.execute("""
            SELECT COUNT(*), COUNT(DISTINCT order_key)
            FROM raw_finance_v2.payment_installments WHERE _batch_id = %s::UUID
        """, (payment_batch_id,))
        if tuple(cur.fetchone()) != (installments_count, expected_orders):
            raise RuntimeError("Contagens fisicas de parcelas/pedidos divergentes")
        cur.execute("""
            SELECT COUNT(*) FROM raw_finance_v2.payments WHERE _batch_id = %s::UUID
        """, (payment_batch_id,))
        if cur.fetchone()[0] != movements_count:
            raise RuntimeError("Contagem fisica das movimentacoes divergente")

        elapsed = round(perf_counter() - started, 3)
        cur.execute("""
            INSERT INTO raw_finance_v2.payment_ingestion_batches (
                source_batch_number, source_batch_id, payment_batch_id,
                as_of, order_count, installment_count, payment_count,
                generator_version, generator_sha256, orders_sha256,
                orderrows_sha256, elapsed_seconds
            ) VALUES (
                %s, %s::UUID, %s::UUID, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """, (
            batch_number, source_id, payment_batch_id, cutoff,
            orders_count, installments_count, movements_count,
            *signature, orders_hash, rows_hash, elapsed,
        ))

        if simulate_failure:
            raise RuntimeError("FALHA SIMULADA ANTES DO COMMIT")

        return {
            "source_batch_number": batch_number,
            "source_batch_id": source_id,
            "payment_batch_id": payment_batch_id,
            "orders": orders_count,
            "installments": installments_count,
            "movements": movements_count,
            "elapsed_seconds_before_commit": elapsed,
        }


def main():
    import json
    import psycopg2
    from dotenv import load_dotenv
    from api.database import connect as read_connect

    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=int, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=DEFAULT_AS_OF)
    parser.add_argument("--simulate-failure", action="store_true")
    args = parser.parse_args()
    if args.batch <= 0:
        parser.error("--batch precisa ser positivo")

    load_dotenv(ROOT / ".env")
    with closing(read_connect()) as source_conn, closing(psycopg2.connect(
        host="127.0.0.1", port=5433, dbname=os.environ["POSTGRES_DB"],
        user=os.environ["INGESTION_USER"], password=os.environ["INGESTION_PASSWORD"],
        connect_timeout=5,
    )) as writer_conn:
        source_conn.set_session(isolation_level="REPEATABLE READ", readonly=True)
        started = perf_counter()
        try:
            result = load_batch(
                source_conn, writer_conn, args.batch, args.as_of, args.simulate_failure
            )
            writer_conn.commit()
        except BaseException:
            writer_conn.rollback()
            print("ROLLBACK: lote V2 revertido; dados V1 nao alterados.", flush=True)
            raise
        if result is not None:
            result["elapsed_seconds_including_commit"] = round(perf_counter() - started, 3)
            print(json.dumps(result, indent=2))
            print("Ingestao financeira V2 concluida com sucesso!")


if __name__ == "__main__":
    main()
