import argparse
import os

from pathlib import Path
from datetime import date
from uuid import uuid4
from contextlib import closing

import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

from generate_payments import generate_order


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")


def connect():

    return psycopg2.connect(
        host="127.0.0.1",
        port=5433,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["INGESTION_USER"],
        password=os.environ["INGESTION_PASSWORD"]
    )

INSTALLMENT_COLUMNS = (
    "order_key",
    "installment_number",
    "expected_amount",
    "discount_amount",
    "due_date",
    "currency_code"
)

PAYMENT_COLUMNS = (
    "payment_id",
    "order_key",
    "installment_number",
    "payment_type",
    "payment_amount",
    "payment_date",
    "payment_method",
    "currency_code"
)


def insert_rows(
    cur,
    table,
    columns,
    rows,
    batch_id
):

    if not rows:
        return

    column_list = ", ".join(
        (*columns, "_batch_id")
    )

    values = [
        tuple(
            str(row[column])
            for column in columns
        ) + (batch_id,)
        for row in rows
    ]

    execute_values(
        cur,
        f"""
        INSERT INTO raw.{table}
            ({column_list})
        VALUES %s
        """,
        values,
        page_size=1000
    )

SOURCE_QUERY = """
WITH order_totals AS (

    SELECT
        orderkey,
        SUM(
            quantity::INTEGER *
            netprice::NUMERIC
        ) AS net_amount_usd

    FROM raw.orderrows

    WHERE _batch_id = %s

    GROUP BY orderkey

)

SELECT
    o.orderkey::BIGINT,
    o.orderdate::DATE,
    o.currencycode,
    ROUND(
        t.net_amount_usd *
        e.exchange::NUMERIC,
        2
    ) AS total_amount,
    e.exchange::NUMERIC AS exchange_rate

FROM raw.orders o

LEFT JOIN order_totals t
    ON o.orderkey = t.orderkey

LEFT JOIN raw.currencyexchange e
    ON o.orderdate = e.date
    AND o.currencycode = e.tocurrency
    AND e.fromcurrency = 'USD'

WHERE o._batch_id = %s

ORDER BY o.orderkey::BIGINT
"""

def load_batch(conn, batch_number, as_of):

    with conn.cursor() as cur:

        # Serializa as execucoes do gerador financeiro.
        cur.execute("""
            LOCK TABLE raw.payment_ingestion_batches
            IN EXCLUSIVE MODE
        """)

        cur.execute("""
            SELECT batch_id, order_count
            FROM raw.order_ingestion_batches
            WHERE batch_number = %s
        """, (batch_number,))

        source = cur.fetchone()

        if source is None:
            raise RuntimeError(
                "Lote de pedidos inexistente"
            )

        source_batch_id = str(source[0])
        expected_orders = source[1]

        cur.execute("""
            SELECT source_batch_id, as_of
            FROM raw.payment_ingestion_batches
            WHERE source_batch_number = %s
        """, (batch_number,))

        existing = cur.fetchone()

        if existing is not None:

            if (
                str(existing[0]) != source_batch_id
                or existing[1] != as_of
            ):
                raise RuntimeError(
                    "Lote ja processado com "
                    "parametros diferentes"
                )

            print("Lote financeiro ja processado.")
            print("Nenhum registro inserido.")
            return

        # Protege contra dados carregados fora do controle.
        cur.execute("""
            SELECT EXISTS (
                SELECT 1
                FROM raw.payment_installments p
                JOIN raw.orders o
                    ON p.order_key = o.orderkey
                WHERE o._batch_id = %s
            )
            OR EXISTS (
                SELECT 1
                FROM raw.payments p
                JOIN raw.orders o
                    ON p.order_key = o.orderkey
                WHERE o._batch_id = %s
            )
        """, (source_batch_id, source_batch_id))

        if cur.fetchone()[0]:
            raise RuntimeError(
                "Existem dados financeiros sem "
                "registro de controle para o lote"
            )

        payment_batch_id = str(uuid4())

        order_count = 0
        installment_count = 0
        payment_count = 0
        last_order_key = None

        with conn.cursor(
            name="orders_to_pay"
        ) as reader:

            reader.execute(
                SOURCE_QUERY,
                (
                    source_batch_id,
                    source_batch_id
                )
            )

            while True:

                orders = reader.fetchmany(1000)

                if not orders:
                    break

                installments = []
                payments = []

                for order in orders:

                    (
                        order_key,
                        order_date,
                        currency,
                        total_amount,
                        exchange_rate
                    ) = order

                    if (
                        total_amount is None
                        or total_amount <= 0
                        or exchange_rate is None
                        or exchange_rate <= 0
                    ):
                        raise RuntimeError(
                            f"Valor ou taxa invalida: "
                            f"{order_key}"
                        )

                    if order_date > as_of:
                        raise RuntimeError(
                            "Data de referencia anterior "
                            f"ao pedido {order_key}"
                        )

                    if (
                        last_order_key is not None
                        and order_key <= last_order_key
                    ):
                        raise RuntimeError(
                            "Pedido duplicado na origem"
                        )

                    last_order_key = order_key

                    i, p = generate_order(
                        order_key,
                        order_date,
                        currency,
                        total_amount,
                        as_of
                    )

                    if sum(
                        row["expected_amount"]
                        for row in i
                    ) != total_amount:

                        raise RuntimeError(
                            f"Valor nao reconciliado: "
                            f"{order_key}"
                        )

                    installments.extend(i)
                    payments.extend(p)

                    order_count += 1

                insert_rows(
                    cur,
                    "payment_installments",
                    INSTALLMENT_COLUMNS,
                    installments,
                    payment_batch_id
                )

                insert_rows(
                    cur,
                    "payments",
                    PAYMENT_COLUMNS,
                    payments,
                    payment_batch_id
                )

                installment_count += len(installments)
                payment_count += len(payments)

        if order_count != expected_orders:

            raise RuntimeError(
                "Quantidade de pedidos "
                "divergente do lote original"
            )

        cur.execute("""
            INSERT INTO raw.payment_ingestion_batches (
                source_batch_number,
                source_batch_id,
                payment_batch_id,
                as_of,
                order_count,
                installment_count,
                payment_count
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            batch_number,
            source_batch_id,
            payment_batch_id,
            as_of,
            order_count,
            installment_count,
            payment_count
        ))

        return {
            "batch_id": payment_batch_id,
            "orders": order_count,
            "installments": installment_count,
            "payments": payment_count
        }


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--batch",
        type=int,
        required=True
    )

    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        required=True
    )

    parser.add_argument(
        "--simulate-failure",
        action="store_true",
        help="Simula falha antes do commit"
    )

    args = parser.parse_args()

    with closing(connect()) as conn:

        conn.autocommit = False

        try:

            result = load_batch(
                conn,
                args.batch,
                args.as_of
            )

            if args.simulate_failure and result is not None:

                print("Simulando falha antes do COMMIT...")

                raise RuntimeError(
                    "Falha proposital para testar atomicidade"
                )

            conn.commit()

        except Exception:

            conn.rollback()

            print(
                "Falha na ingestao. "
                "Transacao revertida."
            )

            raise

        if result is not None:

            print("Ingestao concluida com sucesso!")
            print("Batch ID:", result["batch_id"])
            print("Pedidos:", result["orders"])
            print("Parcelas:", result["installments"])
            print("Movimentacoes:", result["payments"])