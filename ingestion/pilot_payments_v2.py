"""Read-only pilot on an approximate block sample of the commercial Gold fact."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from time import perf_counter
import json

from ingestion.generate_payments_v2 import (
    VERSION, amount_band, customer_profile, generate_order, money
)

AS_OF = date(2025, 12, 31)

SOURCE_SQL = """
    SELECT
        o.order_key, o.customer_key, d.calendar_date AS order_date,
        o.currency_code, o.net_amount_local AS total_amount_local,
        o.net_amount_usd AS total_amount_usd
    FROM dev_gold.fct_orders AS o
    TABLESAMPLE SYSTEM (0.3) REPEATABLE (42)
    JOIN dev_gold.dim_date AS d ON d.date_key = o.order_date_key
    WHERE d.calendar_date <= %s
"""


def metrics(orders, cutoff=AS_OF):
    totals = Counter()
    profiles = defaultdict(Counter)
    bands = defaultdict(Counter)
    seen = set()
    for order in orders:
        if order["order_key"] in seen:
            raise AssertionError("Pedido duplicado na amostra")
        seen.add(order["order_key"])
        profile = customer_profile(order["customer_key"])
        band = amount_band(order["total_amount_usd"])
        i, p = generate_order(**order, as_of=cutoff)
        if not i or sum(x["expected_amount"] for x in i) != money(order["total_amount_local"]):
            raise AssertionError("Parcelas nao reconciliadas")

        groups = (totals, profiles[profile], bands[band])
        for g in groups:
            g["orders"] += 1
            g["installments"] += len(i)
            g["movements"] += len(p)

        if len({e["payment_id"] for e in p}) != len(p):
            raise AssertionError("Movimento duplicado")
        movements = defaultdict(list)
        for event in p:
            if event["payment_date"] > cutoff or event["payment_date"] < order["order_date"]:
                raise AssertionError("Movimento fora do intervalo permitido")
            movements[event["installment_number"]].append(event)

        for inst in i:
            deadline = inst["due_date"] + timedelta(days=30)
            # Ignore right-censored installments when measuring D+30.
            if deadline > cutoff:
                continue
            payable = inst["expected_amount"] - inst["discount_amount"]
            received_at_30 = sum(
                (e["payment_amount"] for e in movements[inst["installment_number"]]
                 if e["payment_date"] <= deadline), Decimal("0.00")
            )
            for g in groups:
                g["eligible_d30"] += 1
                if received_at_30 < payable:
                    g["open_d30"] += 1

    def stats(c):
        return {
            "orders": c["orders"],
            "installments": c["installments"],
            "movements": c["movements"],
            "avg_installments": round(c["installments"] / c["orders"], 3) if c["orders"] else None,
            "eligible_d30": c["eligible_d30"],
            "open_d30": c["open_d30"],
            "open_d30_pct": round(100 * c["open_d30"] / c["eligible_d30"], 2) if c["eligible_d30"] else None,
        }

    return {
        "version": VERSION,
        "as_of": cutoff.isoformat(),
        "overall": stats(totals),
        "by_latent_profile_diagnostic_only": {k: stats(v) for k, v in sorted(profiles.items())},
        "by_order_value_band": {k: stats(v) for k, v in sorted(bands.items())},
    }


def main():
    # Existing API connector already uses a read-only PostgreSQL session.
    from api.database import query

    start = perf_counter()
    orders = query(SOURCE_SQL, (AS_OF,))
    if not orders:
        raise RuntimeError("Amostra vazia; verifique a camada Gold comercial")
    result = metrics(orders)
    result["elapsed_seconds"] = round(perf_counter() - start, 2)
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
