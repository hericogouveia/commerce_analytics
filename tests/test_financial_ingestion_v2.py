import csv
import unittest
from datetime import date
from decimal import Decimal

from ingestion.load_payments_v2 import (
    COPY_COMMANDS, copy_rows, generate_chunk, load_batch, generator_sha,
)
from ingestion.generate_payments_v2 import VERSION

CUTOFF = date(2025, 12, 31)
SOURCE_ID = "11111111-1111-1111-1111-111111111111"
HASH_A = "a" * 64
HASH_B = "b" * 64


def order(k):
    return (k, k % 4, date(2024, 5, 1), "USD", Decimal("1200.00"), Decimal("1200.00"))


class Cursor:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SourceControl(Cursor):
    def execute(self, sql, params):
        assert params == (1,)

    def fetchone(self):
        return (SOURCE_ID, 3, 1, 3, HASH_A, HASH_B)


class SourceReader(Cursor):
    def __init__(self):
        self.chunks = [[order(1), order(2)], [order(3)], []]

    def execute(self, sql, params):
        assert params == (SOURCE_ID,)

    def fetchmany(self, size):
        assert size > 0
        return self.chunks.pop(0)


class SourceConnection:
    def cursor(self, name=None):
        return SourceReader() if name else SourceControl()


class Writer(Cursor):
    def __init__(self):
        self.inserted = {"payment_installments": [], "payments": []}
        self.existing = None
        self.config = []
        self.answer = None
        self.calls = []

    def execute(self, sql, params=None):
        normalized = " ".join(sql.split())
        self.calls.append((normalized, params))
        if "pg_advisory_xact_lock" in normalized:
            self.answer = None
        elif "WHERE source_batch_number = %s" in normalized:
            self.answer = self.existing
        elif normalized.startswith("SELECT DISTINCT as_of"):
            self.answer = self.config
        elif "COUNT(DISTINCT order_key)" in normalized:
            records = self.inserted["payment_installments"]
            self.answer = (len(records), len({x[0] for x in records}))
        elif "SELECT COUNT(*) FROM raw_finance_v2.payments" in normalized:
            self.answer = (len(self.inserted["payments"]),)
        elif normalized.startswith("INSERT INTO raw_finance_v2.payment_ingestion_batches"):
            self.existing = (params[1], params[3], *params[7:11])
            self.config = [(params[3], *params[7:11])]
        else:
            raise AssertionError("Unexpected SQL: " + normalized)

    def fetchone(self):
        return self.answer

    def fetchall(self):
        return self.answer

    def copy_expert(self, command, file):
        table = next(k for k, v in COPY_COMMANDS.items() if command == v)
        self.inserted[table].extend(list(csv.reader(file)))


class WriterConnection:
    def __init__(self):
        self.writer = Writer()

    def cursor(self):
        return self.writer


class FinancialIngestionTests(unittest.TestCase):
    def test_generate_chunk_continuation(self):
        i, p, previous = generate_chunk([order(1), order(2)], CUTOFF, None)
        self.assertEqual(previous, 2)
        self.assertEqual(sum(row["expected_amount"] for row in i), Decimal("2400.00"))
        self.assertTrue(p)
        with self.assertRaises(ValueError):
            generate_chunk([order(2)], CUTOFF, previous)
        with self.assertRaises(ValueError):
            generate_chunk([order(3)], date(2024, 4, 1), previous)

    def test_copy_column_order_and_exact_values(self):
        cur = Writer()
        i, p, _ = generate_chunk([order(1)], CUTOFF, None)
        self.assertEqual(copy_rows(cur, "payment_installments", i, "id"), len(i))
        self.assertEqual(copy_rows(cur, "payments", p, "id"), len(p))
        self.assertEqual(cur.inserted["payment_installments"][0][0], "1")
        self.assertEqual(cur.inserted["payment_installments"][0][-1], "id")
        self.assertEqual(
            sum(Decimal(r[2]) for r in cur.inserted["payment_installments"]),
            Decimal("1200.00"),
        )
        self.assertEqual(copy_rows(cur, "payments", [], "id"), 0)

    def test_batch_reconciles_and_then_skips(self):
        writer = WriterConnection()
        result = load_batch(SourceConnection(), writer, 1, CUTOFF)
        self.assertEqual(result["orders"], 3)
        self.assertEqual(result["installments"], len(writer.writer.inserted["payment_installments"]))
        self.assertEqual(result["movements"], len(writer.writer.inserted["payments"]))
        self.assertEqual(
            writer.writer.existing,
            (SOURCE_ID, CUTOFF, VERSION, generator_sha(), HASH_A, HASH_B),
        )
        self.assertIsNone(load_batch(SourceConnection(), writer, 1, CUTOFF))
        self.assertEqual(len(writer.writer.inserted["payment_installments"]), result["installments"])

    def test_parameter_mismatch_rejected(self):
        writer = WriterConnection()
        writer.writer.existing = (SOURCE_ID, CUTOFF, "old-version", generator_sha(), HASH_A, HASH_B)
        with self.assertRaisesRegex(RuntimeError, "Lote V2 existente"):
            load_batch(SourceConnection(), writer, 1, CUTOFF)
        self.assertEqual(writer.writer.inserted["payment_installments"], [])

    def test_simulated_failure_happens_before_commit(self):
        writer = WriterConnection()
        with self.assertRaisesRegex(RuntimeError, "FALHA SIMULADA ANTES DO COMMIT"):
            load_batch(SourceConnection(), writer, 1, CUTOFF, simulate_failure=True)
        # Mock proves the error occurs AFTER inserts and metadata but does not
        # emulate the real database rollback, which is tested on PostgreSQL.
        self.assertTrue(writer.writer.inserted["payment_installments"])
        self.assertIsNotNone(writer.writer.existing)


if __name__ == "__main__":
    unittest.main()
