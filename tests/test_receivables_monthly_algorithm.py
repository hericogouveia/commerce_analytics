"""Unit test of the month-end interval logic, without a database.

The dbt reference tests separately validate the actual SQL against the facts.
"""
from calendar import monthrange
from datetime import date, timedelta
from random import Random
import unittest


def month_start(d):
    return d.replace(day=1)


def month_end(d):
    return d.replace(day=monthrange(d.year, d.month)[1])


def next_month(d):
    return month_end(d) + timedelta(days=1)


def months(start, end):
    m = month_start(start)
    while m <= end:
        yield m
        m = next_month(m)


def direct(order, due, payable, payments, cutoff):
    result = {}
    for month in months(order, cutoff):
        close = month_end(month)
        net = sum(amount for when, amount in payments if when <= close)
        balance = payable - net
        days = (close - due).days
        if balance <= 0:
            bucket = 0
        elif days < 0:
            bucket = 1
        elif days == 0:
            bucket = 2
        elif days <= 30:
            bucket = 3
        elif days <= 60:
            bucket = 4
        elif days <= 90:
            bucket = 5
        else:
            bucket = 6
        result[month] = (net, balance, bucket)
    return result


def intervals(order, due, payable, payments, cutoff):
    birth = month_start(order)
    stop = next_month(cutoff)
    events = {birth: 0}
    for when, amount in payments:
        if when <= cutoff:
            m = month_start(when)
            events[m] = events.get(m, 0) + amount
    starts = sorted(events)
    net = 0
    result = {}
    for idx, start in enumerate(starts):
        end = starts[idx + 1] if idx + 1 < len(starts) else stop
        net += events[start]
        balance = payable - net
        boundaries = [
            month_start(due + timedelta(days=n))
            for n in (0, 1, 31, 61, 91)
        ]
        if balance <= 0:
            ranges = [(0, start, end)]
        else:
            edges = [start, *boundaries, end]
            ranges = [(n + 1, edges[n], edges[n + 1]) for n in range(6)]
        for bucket, a, b in ranges:
            for m in months(max(a, start), min(b, end) - timedelta(days=1)):
                if m in result:
                    raise AssertionError(f"Overlapping segments: {m}")
                result[m] = (net, balance, bucket)
    return result


class ReceivablesIntervalTests(unittest.TestCase):
    def test_randomized_month_end_equivalence(self):
        rng = Random(42)
        cutoff = date(2025, 12, 31)
        for _ in range(2500):
            order = date(2016, 5, 18) + timedelta(days=rng.randrange(3400))
            due = order + timedelta(days=rng.randrange(365))
            payable = rng.randrange(1, 100000)
            events = [
                (order + timedelta(days=rng.randrange(450)),
                 rng.randrange(-payable // 2, payable + 1))
                for _ in range(rng.randrange(8))
            ]
            self.assertEqual(
                direct(order, due, payable, events, cutoff),
                intervals(order, due, payable, events, cutoff),
            )

    def test_refund_reopens_settled_installment(self):
        order = date(2024, 1, 1)
        due = date(2024, 1, 31)
        cutoff = date(2024, 6, 30)
        events = [(date(2024, 1, 31), 100), (date(2024, 4, 1), -20)]
        result = intervals(order, due, 100, events, cutoff)
        self.assertEqual(result[date(2024, 1, 1)], (100, 0, 0))
        self.assertEqual(result[date(2024, 4, 1)], (80, 20, 4 + 1))
        self.assertEqual(result, direct(order, due, 100, events, cutoff))

    def test_cutoff_excludes_future_cash(self):
        order = date(2024, 1, 1)
        due = date(2024, 1, 31)
        cutoff = date(2024, 1, 31)
        events = [(date(2024, 2, 1), 100)]
        result = intervals(order, due, 100, events, cutoff)
        self.assertEqual(result[date(2024, 1, 1)], (0, 100, 2))


if __name__ == "__main__":
    unittest.main()
