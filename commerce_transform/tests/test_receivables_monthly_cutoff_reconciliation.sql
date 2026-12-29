{% set max_batch = var('receivables_validation_max_batch', 2147483647) %}

WITH expected AS (

    SELECT
        b.source_batch_number,
        f.store_key,
        f.currency_code,

        COUNT(*) AS installments,

        COUNT(*) FILTER (
            WHERE f.is_overdue
        ) AS overdue_installments,

        SUM(f.payable_amount_local) AS payable,
        SUM(f.net_received_amount_local) AS received,
        SUM(f.outstanding_amount_local) AS outstanding,
        SUM(f.overdue_amount_local) AS overdue,
        SUM(f.overpayment_amount_local) AS overpayment

    FROM {{ ref('fct_payment_installments') }} f

    INNER JOIN {{ ref('stg_commerce__payment_ingestion_batches') }} b
        ON f.payment_batch_id = b.payment_batch_id

    WHERE b.source_batch_number <= {{ max_batch | int }}

    GROUP BY 1, 2, 3

),

actual AS (

    SELECT
        source_batch_number,
        store_key,
        currency_code,

        SUM(installment_count) AS installments,
        SUM(overdue_installment_count) AS overdue_installments,
        SUM(payable_amount_local) AS payable,
        SUM(net_received_amount_local) AS received,
        SUM(outstanding_amount_local) AS outstanding,
        SUM(overdue_amount_local) AS overdue,
        SUM(overpayment_amount_local) AS overpayment

    FROM {{ ref('int_receivables_monthly_by_batch') }}

    WHERE snapshot_date = cutoff_date
        AND source_batch_number <= {{ max_batch | int }}

    GROUP BY 1, 2, 3

)

SELECT
    COALESCE(e.source_batch_number, a.source_batch_number)
        AS source_batch_number,

    COALESCE(e.store_key, a.store_key) AS store_key,
    COALESCE(e.currency_code, a.currency_code)
        AS currency_code

FROM expected e

FULL OUTER JOIN actual a
    USING (source_batch_number, store_key, currency_code)

WHERE e.installments IS DISTINCT FROM a.installments
    OR e.overdue_installments IS DISTINCT FROM a.overdue_installments
    OR e.payable IS DISTINCT FROM a.payable
    OR e.received IS DISTINCT FROM a.received
    OR e.outstanding IS DISTINCT FROM a.outstanding
    OR e.overdue IS DISTINCT FROM a.overdue
    OR e.overpayment IS DISTINCT FROM a.overpayment