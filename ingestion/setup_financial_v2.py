"""Create an isolated financial V2 schema; never modify raw or dev_gold."""
import os
from contextlib import closing
from pathlib import Path

SCHEMA = "raw_finance_v2"
DDL = """
CREATE SCHEMA IF NOT EXISTS raw_finance_v2;

CREATE TABLE IF NOT EXISTS raw_finance_v2.payment_ingestion_batches (
    source_batch_number INTEGER PRIMARY KEY CHECK (source_batch_number > 0),
    source_batch_id UUID NOT NULL UNIQUE,
    payment_batch_id UUID NOT NULL UNIQUE,
    as_of DATE NOT NULL,
    order_count INTEGER NOT NULL CHECK (order_count > 0),
    installment_count BIGINT NOT NULL CHECK (installment_count >= order_count),
    payment_count BIGINT NOT NULL CHECK (payment_count >= 0),
    generator_version TEXT NOT NULL,
    generator_sha256 TEXT NOT NULL,
    orders_sha256 TEXT NOT NULL,
    orderrows_sha256 TEXT NOT NULL,
    elapsed_seconds NUMERIC(12,3) NOT NULL CHECK (elapsed_seconds >= 0),
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw_finance_v2.payment_installments (
    order_key TEXT NOT NULL,
    installment_number TEXT NOT NULL,
    expected_amount TEXT NOT NULL,
    discount_amount TEXT NOT NULL,
    due_date TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw_finance_v2.payments (
    payment_id TEXT NOT NULL,
    order_key TEXT NOT NULL,
    installment_number TEXT NOT NULL,
    payment_type TEXT NOT NULL,
    payment_amount TEXT NOT NULL,
    payment_date TEXT NOT NULL,
    payment_method TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_finance_v2_installments_batch
    ON raw_finance_v2.payment_installments (_batch_id);
CREATE INDEX IF NOT EXISTS idx_finance_v2_payments_batch
    ON raw_finance_v2.payments (_batch_id);
"""


def main():
    import psycopg2
    from psycopg2 import sql
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    # Administrative account is used ONLY to create the dedicated schema
    # and grant the minimum table privileges used by the loader and audit.
    # Credentials are not printed.
    with closing(psycopg2.connect(
        host="127.0.0.1",
        port=5433,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )) as conn:
        with conn, conn.cursor() as cur:
            write_role = sql.Identifier(os.environ["INGESTION_USER"])
            read_role = sql.Identifier(os.environ["DBT_USER"])
            schema = sql.Identifier(SCHEMA)
            cur.execute(DDL)
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}, {}").format(
                schema, write_role, read_role
            ))
            tables = sql.SQL(", ").join(
                sql.Identifier(SCHEMA, name) for name in
                ("payment_ingestion_batches", "payment_installments", "payments")
            )
            cur.execute(sql.SQL("GRANT SELECT, INSERT ON TABLE {} TO {}").format(
                tables, write_role
            ))
            cur.execute(sql.SQL("GRANT SELECT ON TABLE {} TO {}").format(
                tables, read_role
            ))
    print(f"Schema {SCHEMA} preparado; tabelas V1 e Gold nao alteradas.")


if __name__ == "__main__":
    main()
