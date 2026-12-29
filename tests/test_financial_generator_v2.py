import unittest
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from ingestion.generate_payments_v2 import (
    VERSION, customer_profile, generate_order, money, split_cents,
)


class FinancialGeneratorV2Tests(unittest.TestCase):
    def sample_order(self, order_key=101, customer_key=44, cutoff=date(2025, 12, 31),
                     local="2345.67", usd="1263.58", ordered=date(2024, 10, 1)):
        return generate_order(
            order_key, customer_key, ordered, "EUR", Decimal(local), Decimal(usd), cutoff
        )

    def test_version_and_customer_stability(self):
        self.assertEqual(VERSION, "finance-v2.0")
        self.assertEqual(customer_profile(44), customer_profile(44))
        self.assertEqual(
            {customer_profile(i) for i in range(1, 1001)},
            {"regular", "variable", "stressed"},
        )

    def test_deterministic_order(self):
        self.assertEqual(self.sample_order(), self.sample_order())

    def test_split_reconciles(self):
        self.assertEqual(split_cents(10000, 3), [3333, 3333, 3334])
        for amount in (1, 2, 10, 99, 10000):
            for count in range(1, min(amount, 12) + 1):
                parts = split_cents(amount, count)
                self.assertEqual(sum(parts), amount)
                self.assertTrue(all(value > 0 for value in parts))

    def test_future_order_not_visible(self):
        self.assertEqual(
            self.sample_order(cutoff=date(2024, 9, 30)), ([], [])
        )

    def test_invalid_amounts_rejected(self):
        for local, usd in (("0", "1"), ("1", "0"), ("-1", "1"), ("1", "NaN")):
            with self.subTest(local=local, usd=usd):
                with self.assertRaises(ValueError):
                    self.sample_order(local=local, usd=usd)

    def test_cutoff_is_temporally_consistent(self):
        early = date(2025, 1, 31)
        late = date(2026, 12, 31)
        for k in range(1, 301):
            early_i, early_p = self.sample_order(order_key=k, customer_key=k % 41, cutoff=early)
            late_i, late_p = self.sample_order(order_key=k, customer_key=k % 41, cutoff=late)
            self.assertEqual(early_i, late_i)
            self.assertEqual(early_p, [p for p in late_p if p["payment_date"] <= early])

    def test_financial_invariants(self):
        cutoff = date(2025, 12, 31)
        ordered = date(2024, 10, 1)
        observed_types = set()
        ids_global = set()
        for k in range(1, 1501):
            local = ("0.01", "0.02", "0.82", "414", "1263.58", "5750.24", "114153.80")[k % 7]
            installments, payments = self.sample_order(
                order_key=k, customer_key=k % 300, cutoff=cutoff, local=local, usd=local,
                ordered=ordered
            )
            self.assertEqual(sum(i["expected_amount"] for i in installments), money(local))
            self.assertIn(len(installments), range(1, 13))
            by_number = {i["installment_number"]: i for i in installments}
            self.assertEqual(len(by_number), len(installments))
            balances = defaultdict(lambda: Decimal("0"))
            for i in installments:
                self.assertGreater(i["expected_amount"], 0)
                self.assertGreaterEqual(i["discount_amount"], 0)
                self.assertLess(i["discount_amount"], i["expected_amount"])
                self.assertEqual(i["due_date"], ordered + timedelta(days=30 * (i["installment_number"] - 1)))
                self.assertEqual(i["currency_code"], "EUR")
            for p in payments:
                self.assertNotIn(p["payment_id"], ids_global)
                ids_global.add(p["payment_id"])
                self.assertIn(p["installment_number"], by_number)
                self.assertEqual(p["currency_code"], "EUR")
                self.assertGreaterEqual(p["payment_date"], ordered)
                self.assertLessEqual(p["payment_date"], cutoff)
                observed_types.add(p["payment_type"])
                if p["payment_type"] == "receipt":
                    self.assertGreater(p["payment_amount"], 0)
                else:
                    self.assertEqual(p["payment_type"], "refund")
                    self.assertLess(p["payment_amount"], 0)
                number = p["installment_number"]
                balances[number] += p["payment_amount"]
                self.assertGreaterEqual(balances[number], 0)
                self.assertLessEqual(
                    balances[number],
                    by_number[number]["expected_amount"] - by_number[number]["discount_amount"],
                )
        self.assertEqual(observed_types, {"receipt", "refund"})


if __name__ == "__main__":
    unittest.main()
