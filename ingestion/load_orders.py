import argparse
import csv
import hashlib
import os

from pathlib import Path
from contextlib import closing
from tempfile import TemporaryFile
from uuid import uuid4
from dotenv import load_dotenv

import psycopg2
from psycopg2 import sql


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

COLUMNS = {
    "orders": (
        "orderkey customerkey storekey "
        "orderdate deliverydate currencycode"
    ).split(),

    "orderrows": (
        "orderkey linenumber productkey "
        "quantity unitprice netprice unitcost"
    ).split()
}


def find_file(table):
    arquivos = list(
        (ROOT / "data" / "contoso").rglob(f"{table}.csv")
    )

    if len(arquivos) != 1:
        raise RuntimeError(f"Arquivo invalido: {table}")

    return arquivos[0]


def file_hash(path):
    with path.open("rb") as arquivo:
        return hashlib.file_digest(
            arquivo, "sha256"
        ).hexdigest()


def file_state(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns


def copy_slice(cur, table, path, after, limit=None, upper=None):

    columns = sql.SQL(", ").join(
        sql.Identifier(c) for c in COLUMNS[table]
    )

    destino = sql.Identifier("raw", table)
    temporaria = sql.Identifier(f"tmp_{table}")

    cur.execute(
        sql.SQL("""
            CREATE TEMP TABLE {}
            ON COMMIT DROP AS
            SELECT {} FROM {}
            WITH NO DATA
        """).format(temporaria, columns, destino)
    )

    total = 0
    first = last = previous = None

    with TemporaryFile(
        mode="w+", encoding="utf-8", newline=""
    ) as buffer:

        writer = csv.writer(buffer)

        with path.open(
            encoding="utf-8-sig", newline=""
        ) as arquivo:

            reader = csv.reader(arquivo)
            header = [c.lower() for c in next(reader)]

            if header != COLUMNS[table]:
                raise RuntimeError("Cabecalho invalido.")

            for row in reader:

                if len(row) != len(COLUMNS[table]):
                    raise RuntimeError("Registro invalido.")

                key = int(row[0])

                if previous is not None:

                    if key < previous:
                        raise RuntimeError("Arquivo fora de ordem.")

                    if table == "orders" and key == previous:
                        raise RuntimeError("Pedido duplicado.")

                previous = key

                if key <= after:
                    continue

                if upper is not None and key > upper:
                    break

                if limit is not None and total >= limit:
                    break

                writer.writerow(row)

                if first is None:
                    first = key

                last = key
                total += 1

        buffer.seek(0)

        comando = sql.SQL("""
            COPY {} ({})
            FROM STDIN WITH (FORMAT CSV)
        """).format(temporaria, columns)

        cur.copy_expert(comando.as_string(cur), buffer)

    return total, first, last


def validate_batch(cur):

    cur.execute("""
        SELECT
            EXISTS (
                SELECT 1
                FROM tmp_orderrows r
                WHERE NOT EXISTS (
                    SELECT 1 FROM tmp_orders o
                    WHERE o.orderkey = r.orderkey
                )
            ),
            EXISTS (
                SELECT 1
                FROM tmp_orders o
                WHERE NOT EXISTS (
                    SELECT 1 FROM tmp_orderrows r
                    WHERE r.orderkey = o.orderkey
                )
            ),
            EXISTS (
                SELECT 1
                FROM tmp_orderrows
                GROUP BY orderkey, linenumber
                HAVING COUNT(*) > 1
            ),
            EXISTS (
                SELECT 1
                FROM tmp_orderrows
                WHERE NULLIF(TRIM(linenumber), '') IS NULL
            )
    """)

    falhas = cur.fetchone()

    if any(falhas):
        raise RuntimeError(
            f"Falha de integridade: {falhas}"
        )


def insert_raw(cur, table, batch_id, expected):

    columns = sql.SQL(", ").join(
        sql.Identifier(c) for c in COLUMNS[table]
    )

    cur.execute(
        sql.SQL("""
            INSERT INTO {} ({}, _batch_id)
            SELECT {}, %s::uuid
            FROM {}
        """).format(
            sql.Identifier("raw", table),
            columns,
            columns,
            sql.Identifier(f"tmp_{table}")
        ),
        (batch_id,)
    )

    if cur.rowcount != expected:
        raise RuntimeError("Contagem divergente.")


def load_orders(batch_number, limit):

    if batch_number <= 0 or limit <= 0:
        raise ValueError("Parametros devem ser positivos.")

    orders_path = find_file("orders")
    rows_path = find_file("orderrows")

    original_states = (
        file_state(orders_path),
        file_state(rows_path)
    )

    orders_hash = file_hash(orders_path)
    rows_hash = file_hash(rows_path)

    batch_id = str(uuid4())

    with closing(psycopg2.connect(
        host="127.0.0.1",
        port=5433,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["INGESTION_USER"],
        password=os.environ["INGESTION_PASSWORD"]
    )) as conn:

        with conn, conn.cursor() as cur:

            # Impede cargas concorrentes
            cur.execute("""
                LOCK TABLE
                    raw.order_ingestion_batches,
                    raw.orders,
                    raw.orderrows
                IN SHARE ROW EXCLUSIVE MODE
            """)

            # Verifica reprocessamento
            cur.execute("""
                SELECT requested_orders,
                       orders_sha256,
                       orderrows_sha256
                FROM raw.order_ingestion_batches
                WHERE batch_number = %s
            """, (batch_number,))

            existing = cur.fetchone()

            if existing:

                if existing != (
                    limit, orders_hash, rows_hash
                ):
                    raise RuntimeError(
                        "Lote existente com parametros diferentes."
                    )

                print("Lote ja processado. Nenhuma alteracao.")
                return

            # Recupera checkpoint
            cur.execute("""
                SELECT
                    batch_number,
                    last_order_key,
                    orders_sha256,
                    orderrows_sha256
                FROM raw.order_ingestion_batches
                ORDER BY batch_number DESC
                LIMIT 1
            """)

            previous = cur.fetchone()

            if previous:

                last_batch, after, old_orders, old_rows = previous

                if (old_orders, old_rows) != (
                    orders_hash, rows_hash
                ):
                    raise RuntimeError("Origem modificada.")

                if batch_number != last_batch + 1:
                    raise RuntimeError("Lote fora da sequencia.")

            else:

                if batch_number != 1:
                    raise RuntimeError("Inicie pelo lote 1.")

                after = 0

                cur.execute("""
                    SELECT
                        EXISTS (SELECT 1 FROM raw.orders)
                        OR EXISTS (SELECT 1 FROM raw.orderrows)
                """)

                if cur.fetchone()[0]:
                    raise RuntimeError(
                        "Dados existentes sem controle de lote."
                    )

            # Seleciona os pedidos
            order_count, first, last = copy_slice(
                cur, "orders", orders_path,
                after=after, limit=limit
            )

            if order_count == 0:
                print("Nao ha novos pedidos.")
                return

            # Seleciona os itens associados
            item_count, _, _ = copy_slice(
                cur, "orderrows", rows_path,
                after=after, upper=last
            )

            cur.execute("ANALYZE tmp_orders")
            cur.execute("ANALYZE tmp_orderrows")

            validate_batch(cur)

            # Grava pedidos e itens
            insert_raw(
                cur, "orders", batch_id, order_count
            )

            insert_raw(
                cur, "orderrows", batch_id, item_count
            )

            if original_states != (
                file_state(orders_path),
                file_state(rows_path)
            ):
                raise RuntimeError("Arquivos alterados durante a carga.")

            # Registra checkpoint
            cur.execute("""
                INSERT INTO raw.order_ingestion_batches (
                    batch_number,
                    batch_id,
                    start_after_order_key,
                    first_order_key,
                    last_order_key,
                    requested_orders,
                    order_count,
                    item_count,
                    orders_sha256,
                    orderrows_sha256
                )
                VALUES (
                    %s, %s::uuid, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
            """, (
                batch_number,
                batch_id,
                after,
                first,
                last,
                limit,
                order_count,
                item_count,
                orders_hash,
                rows_hash
            ))

    print("Ingestao concluida com sucesso!")
    print(f"Lote: {batch_number}")
    print(f"Batch ID: {batch_id}")
    print(f"Pedidos: {order_count}")
    print(f"Itens: {item_count}")
    print(f"Primeira chave: {first}")
    print(f"Checkpoint: {last}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--batch", type=int, required=True)
    parser.add_argument("--limit", type=int, required=True)

    args = parser.parse_args()

    load_orders(args.batch, args.limit)