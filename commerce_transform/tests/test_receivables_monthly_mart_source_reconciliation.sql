WITH expected AS (

    SELECT
        snapshot_date, cutoff_date, store_key, currency_code, settlement_status, aging_bucket, aging_bucket_order,
        SUM(installment_count) AS installment_count,
        SUM(outstanding_installment_count) AS outstanding_installment_count,
        SUM(overdue_installment_count) AS overdue_installment_count,
        SUM(expected_amount_local) AS expected_amount_local,
        SUM(discount_amount_local) AS discount_amount_local,
        SUM(payable_amount_local) AS payable_amount_local,
        SUM(net_received_amount_local) AS net_received_amount_local,
        SUM(outstanding_amount_local) AS outstanding_amount_local,
        SUM(overdue_amount_local) AS overdue_amount_local,
        SUM(overpayment_amount_local) AS overpayment_amount_local,
        SUM(expected_amount_usd_order) AS expected_amount_usd_order,
        SUM(discount_amount_usd_order) AS discount_amount_usd_order,
        SUM(payable_amount_usd_order) AS payable_amount_usd_order,
        SUM(net_received_amount_usd_order) AS net_received_amount_usd_order
    FROM {{ ref('int_receivables_monthly_by_batch') }}
    GROUP BY 1, 2, 3, 4, 5, 6, 7

),

actual AS (

    SELECT *
    FROM {{ ref('mart_receivables_monthly_snapshot') }}
    

)

SELECT COALESCE(e.snapshot_date, a.snapshot_date) AS snapshot_date, COALESCE(e.cutoff_date, a.cutoff_date) AS cutoff_date, COALESCE(e.store_key, a.store_key) AS store_key, COALESCE(e.currency_code, a.currency_code) AS currency_code, COALESCE(e.settlement_status, a.settlement_status) AS settlement_status, COALESCE(e.aging_bucket, a.aging_bucket) AS aging_bucket, COALESCE(e.aging_bucket_order, a.aging_bucket_order) AS aging_bucket_order

FROM expected e
FULL OUTER JOIN actual a USING (snapshot_date, cutoff_date, store_key, currency_code, settlement_status, aging_bucket, aging_bucket_order)

WHERE e.installment_count IS NULL
    OR a.installment_count IS NULL
    OR e.installment_count IS DISTINCT FROM a.installment_count
    OR e.outstanding_installment_count IS DISTINCT FROM a.outstanding_installment_count
    OR e.overdue_installment_count IS DISTINCT FROM a.overdue_installment_count
    OR e.expected_amount_local IS DISTINCT FROM a.expected_amount_local
    OR e.discount_amount_local IS DISTINCT FROM a.discount_amount_local
    OR e.payable_amount_local IS DISTINCT FROM a.payable_amount_local
    OR e.net_received_amount_local IS DISTINCT FROM a.net_received_amount_local
    OR e.outstanding_amount_local IS DISTINCT FROM a.outstanding_amount_local
    OR e.overdue_amount_local IS DISTINCT FROM a.overdue_amount_local
    OR e.overpayment_amount_local IS DISTINCT FROM a.overpayment_amount_local
    OR e.expected_amount_usd_order IS NULL OR a.expected_amount_usd_order IS NULL
    OR ABS(e.expected_amount_usd_order - a.expected_amount_usd_order) > 0.01
    OR e.discount_amount_usd_order IS NULL OR a.discount_amount_usd_order IS NULL
    OR ABS(e.discount_amount_usd_order - a.discount_amount_usd_order) > 0.01
    OR e.payable_amount_usd_order IS NULL OR a.payable_amount_usd_order IS NULL
    OR ABS(e.payable_amount_usd_order - a.payable_amount_usd_order) > 0.01
    OR e.net_received_amount_usd_order IS NULL OR a.net_received_amount_usd_order IS NULL
    OR ABS(e.net_received_amount_usd_order - a.net_received_amount_usd_order) > 0.01
