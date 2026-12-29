{{ config(materialized='table') }}

-- Grain: month-end, simulation cutoff, store, source currency,
-- settlement status and aging. Batches are consolidated before FX joins.
WITH monthly AS (

    SELECT
        snapshot_date, cutoff_date, store_key, currency_code, settlement_status, aging_bucket, aging_bucket_order,

        SUM(installment_count)::BIGINT AS installment_count,
        SUM(outstanding_installment_count)::BIGINT AS outstanding_installment_count,
        SUM(overdue_installment_count)::BIGINT AS overdue_installment_count,
        SUM(expected_amount_local)::NUMERIC(38,2) AS expected_amount_local,
        SUM(discount_amount_local)::NUMERIC(38,2) AS discount_amount_local,
        SUM(payable_amount_local)::NUMERIC(38,2) AS payable_amount_local,
        SUM(net_received_amount_local)::NUMERIC(38,2) AS net_received_amount_local,
        SUM(outstanding_amount_local)::NUMERIC(38,2) AS outstanding_amount_local,
        SUM(overdue_amount_local)::NUMERIC(38,2) AS overdue_amount_local,
        SUM(overpayment_amount_local)::NUMERIC(38,2) AS overpayment_amount_local,
        SUM(expected_amount_usd_order)::NUMERIC(38,16) AS expected_amount_usd_order,
        SUM(discount_amount_usd_order)::NUMERIC(38,16) AS discount_amount_usd_order,
        SUM(payable_amount_usd_order)::NUMERIC(38,16) AS payable_amount_usd_order,
        SUM(net_received_amount_usd_order)::NUMERIC(38,16) AS net_received_amount_usd_order

    FROM {{ ref('int_receivables_monthly_by_batch') }}

    GROUP BY 1, 2, 3, 4, 5, 6, 7

),

calendar AS (

    SELECT date_key, calendar_date
    FROM {{ ref('dim_date') }}

),

exchange_rates AS (

    SELECT exchange_date, to_currency, exchange_rate
    FROM {{ ref('stg_contoso__currencyexchange') }}
    WHERE from_currency = 'USD'

)

SELECT
    m.*,
    d.date_key AS snapshot_date_key,

    fx.exchange_rate AS exchange_rate_usd_to_local_as_of,

    (m.outstanding_amount_local - m.overpayment_amount_local)::NUMERIC(38,2)
        AS balance_amount_local,

    (m.outstanding_amount_local::NUMERIC(38,16)
        / NULLIF(fx.exchange_rate, 0))::NUMERIC(38,16)
        AS outstanding_amount_usd_as_of,
    (m.overdue_amount_local::NUMERIC(38,16)
        / NULLIF(fx.exchange_rate, 0))::NUMERIC(38,16)
        AS overdue_amount_usd_as_of,
    (m.overpayment_amount_local::NUMERIC(38,16)
        / NULLIF(fx.exchange_rate, 0))::NUMERIC(38,16)
        AS overpayment_amount_usd_as_of,

    ((m.outstanding_amount_local - m.overpayment_amount_local)::NUMERIC(38,16)
        / NULLIF(fx.exchange_rate, 0))::NUMERIC(38,16)
        AS balance_amount_usd_as_of

FROM monthly m

LEFT JOIN calendar d
    ON m.snapshot_date = d.calendar_date

LEFT JOIN exchange_rates fx
    ON m.snapshot_date = fx.exchange_date
    AND m.currency_code = fx.to_currency

-- LEFT JOINs deliberately expose missing calendar/FX keys to dbt tests.
-- No rates are imputed. All ratios are calculated by consumers after aggregation.
