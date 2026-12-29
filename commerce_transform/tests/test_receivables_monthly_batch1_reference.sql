-- Independent, deliberately small reference: re-evaluate each installment
-- at three month-ends. Never use this cross join on the full portfolio.
{% set counts = [
    'installment_count', 'outstanding_installment_count', 'overdue_installment_count'
] %}
{% set local_metrics = [
    'expected_amount_local', 'discount_amount_local', 'payable_amount_local',
    'net_received_amount_local', 'outstanding_amount_local',
    'overdue_amount_local', 'overpayment_amount_local'
] %}
{% set usd_metrics = [
    'expected_amount_usd_order', 'discount_amount_usd_order',
    'payable_amount_usd_order', 'net_received_amount_usd_order'
] %}

WITH dates AS (
    SELECT snapshot_date
    FROM (VALUES (DATE '2016-05-31'), (DATE '2016-09-30'),
                 (DATE '2025-12-31')) v(snapshot_date)
),
batch AS (
    SELECT payment_batch_id
    FROM {{ ref('stg_commerce__payment_ingestion_batches') }}
    WHERE source_batch_number = 1
),
installments AS (
    SELECT
        i.*, d.snapshot_date,
        due.calendar_date AS due_date,
        d.snapshot_date - due.calendar_date AS days_past_due
    FROM {{ ref('fct_payment_installments') }} i
    JOIN batch b ON i.payment_batch_id = b.payment_batch_id
    JOIN {{ ref('dim_date') }} od ON i.order_date_key = od.date_key
    JOIN {{ ref('dim_date') }} due ON i.due_date_key = due.date_key
    CROSS JOIN dates d
    WHERE od.calendar_date <= d.snapshot_date
),
cash AS (
    SELECT p.payment_batch_id, p.order_key, p.installment_number,
        d.snapshot_date, SUM(p.payment_amount_local) AS net_local
    FROM {{ ref('fct_payments') }} p
    JOIN batch b ON p.payment_batch_id = b.payment_batch_id
    JOIN {{ ref('dim_date') }} pd ON p.payment_date_key = pd.date_key
    CROSS JOIN dates d
    WHERE pd.calendar_date <= d.snapshot_date
    GROUP BY 1, 2, 3, 4
),
balances AS (
    SELECT i.*, COALESCE(c.net_local, 0) AS historical_net,
        i.payable_amount_local - COALESCE(c.net_local, 0) AS historical_balance
    FROM installments i
    LEFT JOIN cash c ON i.payment_batch_id = c.payment_batch_id
        AND i.order_key = c.order_key
        AND i.installment_number = c.installment_number
        AND i.snapshot_date = c.snapshot_date
),
classified AS (
    SELECT *,
        CASE WHEN historical_balance < 0 THEN 'overpaid'
             WHEN historical_balance = 0 THEN 'paid'
             WHEN historical_net > 0 THEN 'partially_paid'
             ELSE 'unpaid' END AS historical_status,
        CASE WHEN historical_balance <= 0 THEN 'settled'
             WHEN days_past_due < 0 THEN 'not_due'
             WHEN days_past_due = 0 THEN 'due_today'
             WHEN days_past_due <= 30 THEN '01-30'
             WHEN days_past_due <= 60 THEN '31-60'
             WHEN days_past_due <= 90 THEN '61-90'
             ELSE '91+' END AS historical_aging
    FROM balances
),
expected AS (
    SELECT snapshot_date, store_key, currency_code,
        historical_status AS settlement_status,
        historical_aging AS aging_bucket,
        COUNT(*) AS installment_count,
        COUNT(*) FILTER (WHERE historical_balance > 0) AS outstanding_installment_count,
        COUNT(*) FILTER (WHERE historical_balance > 0 AND days_past_due > 0) AS overdue_installment_count,
        SUM(expected_amount_local) AS expected_amount_local,
        SUM(discount_amount_local) AS discount_amount_local,
        SUM(payable_amount_local) AS payable_amount_local,
        SUM(historical_net) AS net_received_amount_local,
        SUM(GREATEST(historical_balance, 0)) AS outstanding_amount_local,
        SUM(CASE WHEN days_past_due > 0 THEN GREATEST(historical_balance, 0) ELSE 0 END) AS overdue_amount_local,
        SUM(GREATEST(-historical_balance, 0)) AS overpayment_amount_local,
        SUM((expected_amount_local / NULLIF(exchange_rate_usd_to_local_order, 0))::NUMERIC(38,16)) AS expected_amount_usd_order,
        SUM((discount_amount_local / NULLIF(exchange_rate_usd_to_local_order, 0))::NUMERIC(38,16)) AS discount_amount_usd_order,
        SUM((payable_amount_local / NULLIF(exchange_rate_usd_to_local_order, 0))::NUMERIC(38,16)) AS payable_amount_usd_order,
        SUM((historical_net / NULLIF(exchange_rate_usd_to_local_order, 0))::NUMERIC(38,16)) AS net_received_amount_usd_order
    FROM classified
    GROUP BY 1, 2, 3, 4, 5
),
actual AS (
    SELECT s.*
    FROM {{ ref('int_receivables_monthly_by_batch') }} s
    JOIN dates d ON s.snapshot_date = d.snapshot_date
    WHERE s.source_batch_number = 1
),
differences AS (
    SELECT COALESCE(e.snapshot_date,a.snapshot_date) AS snapshot_date,
        COALESCE(e.store_key,a.store_key) AS store_key,
        COALESCE(e.currency_code,a.currency_code) AS currency_code,
        COALESCE(e.settlement_status,a.settlement_status) AS settlement_status,
        COALESCE(e.aging_bucket,a.aging_bucket) AS aging_bucket,
        'reference_mismatch' AS failure
    FROM expected e
    FULL JOIN actual a USING (snapshot_date, store_key, currency_code, settlement_status, aging_bucket)
    WHERE e.snapshot_date IS NULL OR a.snapshot_date IS NULL
    {% for metric in counts + local_metrics %}
       OR e.{{ metric }} IS DISTINCT FROM a.{{ metric }}
    {% endfor %}
    {% for metric in usd_metrics %}
       OR e.{{ metric }} IS NULL OR a.{{ metric }} IS NULL
       OR ABS(e.{{ metric }} - a.{{ metric }}) > 0.000001
    {% endfor %}
)
SELECT * FROM differences
UNION ALL
SELECT d.snapshot_date, NULL, NULL, NULL, NULL, 'missing_reference_date'
FROM dates d
WHERE NOT EXISTS (SELECT 1 FROM expected e WHERE e.snapshot_date=d.snapshot_date)
