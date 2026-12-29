-- Reconcile the terminal snapshot against the existing audited V2 fact.
WITH expected AS (
    SELECT i.store_key, i.currency_code, COUNT(*) AS installments,
           COUNT(*) FILTER (WHERE i.is_overdue) AS overdue_installments,
           SUM(i.payable_amount_local) AS payable,
           SUM(i.net_received_amount_local) AS net_received,
           SUM(i.outstanding_amount_local) AS outstanding,
           SUM(i.overdue_amount_local) AS overdue
    FROM {{ ref('fct_payment_installments') }} i
    JOIN {{ ref('stg_commerce__payment_ingestion_batches') }} b
      ON i.payment_batch_id = b.payment_batch_id
    WHERE b.source_batch_number = 1
    GROUP BY 1, 2
),
actual AS (
    SELECT store_key, currency_code, SUM(installment_count) AS installments,
           SUM(overdue_installment_count) AS overdue_installments,
           SUM(payable_amount_local) AS payable,
           SUM(net_received_amount_local) AS net_received,
           SUM(outstanding_amount_local) AS outstanding,
           SUM(overdue_amount_local) AS overdue
    FROM {{ ref('int_receivables_monthly_by_batch') }}
    WHERE source_batch_number = 1 AND snapshot_date = cutoff_date
    GROUP BY 1, 2
)
SELECT COALESCE(e.store_key,a.store_key) AS store_key,
       COALESCE(e.currency_code,a.currency_code) AS currency_code
FROM expected e
FULL JOIN actual a USING (store_key, currency_code)
WHERE e.installments IS DISTINCT FROM a.installments
   OR e.overdue_installments IS DISTINCT FROM a.overdue_installments
   OR e.payable IS DISTINCT FROM a.payable
   OR e.net_received IS DISTINCT FROM a.net_received
   OR e.outstanding IS DISTINCT FROM a.outstanding
   OR e.overdue IS DISTINCT FROM a.overdue
