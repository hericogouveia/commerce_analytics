"""Read-only batch reconciliation, including detection of unregistered rows."""
import json

AUDIT_SQL = """
WITH inst AS (
    SELECT _batch_id, COUNT(*) AS installments,
           COUNT(DISTINCT order_key) AS orders
    FROM raw_finance_v2.payment_installments
    GROUP BY _batch_id
), pay AS (
    SELECT _batch_id, COUNT(*) AS movements,
           MAX(payment_date::DATE) AS last_payment_date
    FROM raw_finance_v2.payments
    GROUP BY _batch_id
), ids AS (
    SELECT payment_batch_id AS batch_id FROM raw_finance_v2.payment_ingestion_batches
    UNION SELECT _batch_id FROM inst
    UNION SELECT _batch_id FROM pay
)
SELECT b.source_batch_number AS batch,
       k.batch_id, b.as_of, b.generator_version,
       b.order_count AS expected_orders,
       COALESCE(i.orders, 0) AS actual_orders,
       b.installment_count AS expected_installments,
       COALESCE(i.installments, 0) AS actual_installments,
       b.payment_count AS expected_movements,
       COALESCE(p.movements, 0) AS actual_movements,
       COALESCE(
           b.payment_batch_id IS NOT NULL
           AND s.batch_id IS NOT NULL
           AND s.batch_id = b.source_batch_id
           AND s.order_count = b.order_count
           AND s.orders_sha256 = b.orders_sha256
           AND s.orderrows_sha256 = b.orderrows_sha256
           AND b.order_count = COALESCE(i.orders, 0)
           AND b.installment_count = COALESCE(i.installments, 0)
           AND b.payment_count = COALESCE(p.movements, 0)
           AND (p.last_payment_date IS NULL OR p.last_payment_date <= b.as_of),
           FALSE
       ) AS reconciled
FROM ids k
LEFT JOIN raw_finance_v2.payment_ingestion_batches b ON b.payment_batch_id = k.batch_id
LEFT JOIN raw.order_ingestion_batches s ON s.batch_number = b.source_batch_number
LEFT JOIN inst i ON i._batch_id = k.batch_id
LEFT JOIN pay p ON p._batch_id = k.batch_id
ORDER BY b.source_batch_number NULLS LAST
"""


def main():
    from api.database import query

    rows = query(AUDIT_SQL)
    summary = {
        "batches": len(rows),
        "orders": sum(r["actual_orders"] for r in rows),
        "installments": sum(r["actual_installments"] for r in rows),
        "movements": sum(r["actual_movements"] for r in rows),
        "all_reconciled": all(r["reconciled"] for r in rows),
    }
    print(json.dumps({"summary": summary, "batch_details": rows}, indent=2, default=str))
    if not summary["all_reconciled"]:
        raise SystemExit("Divergencias na carteira financeira V2")


if __name__ == "__main__":
    main()
