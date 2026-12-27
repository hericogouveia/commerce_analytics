WITH installments AS (

    SELECT *
    FROM {{ ref('int_payment_installments__reconciled') }}

),

orders AS (

    SELECT *
    FROM {{ ref('stg_contoso__orders') }}

),

calendar AS (

    SELECT
        date_key,
        calendar_date
    FROM {{ ref('dim_date') }}

),

exchange_rates AS (

    SELECT
        exchange_date,
        to_currency,
        exchange_rate,
        loaded_at

    FROM {{ ref('stg_contoso__currencyexchange') }}

    WHERE from_currency = 'USD'

),

base AS (

SELECT
    i.order_key,
    i.installment_number,

    o.customer_key,
    o.store_key,

    od.date_key AS order_date_key,
    dd.date_key AS due_date_key,
    ad.date_key AS as_of_date_key,

    fr.date_key AS first_receipt_date_key,
    lr.date_key AS last_receipt_date_key,
    lp.date_key AS last_payment_date_key,

    i.currency_code,

    i.expected_amount::NUMERIC(28,2)
        AS expected_amount_local,

    i.discount_amount::NUMERIC(28,2)
        AS discount_amount_local,

    i.payable_amount::NUMERIC(28,2)
        AS payable_amount_local,

    i.received_amount::NUMERIC(28,2)
        AS received_amount_local,

    i.refund_amount::NUMERIC(28,2)
        AS refund_amount_local,

    i.net_received_amount::NUMERIC(28,2)
        AS net_received_amount_local,

    i.balance_amount::NUMERIC(28,2)
        AS balance_amount_local,

    i.outstanding_amount::NUMERIC(28,2)
        AS outstanding_amount_local,

    i.overpayment_amount::NUMERIC(28,2)
        AS overpayment_amount_local,

    i.overdue_amount::NUMERIC(28,2)
        AS overdue_amount_local,

    i.payment_count,
    i.receipt_count,
    i.refund_count,

    i.settlement_status,
    i.due_status,
    i.days_overdue,
    i.is_overdue,

    CASE
        WHEN i.outstanding_amount = 0 THEN 'settled'
        WHEN i.due_status = 'not_due' THEN 'not_due'
        WHEN i.due_status = 'due_today' THEN 'due_today'
        WHEN i.days_overdue BETWEEN 1 AND 30 THEN '01-30'
        WHEN i.days_overdue BETWEEN 31 AND 60 THEN '31-60'
        WHEN i.days_overdue BETWEEN 61 AND 90 THEN '61-90'
        WHEN i.days_overdue > 90 THEN '91+'
        ELSE 'unknown'
    END AS aging_bucket,

    CASE
        WHEN i.outstanding_amount = 0 THEN 0
        WHEN i.due_status = 'not_due' THEN 1
        WHEN i.due_status = 'due_today' THEN 2
        WHEN i.days_overdue BETWEEN 1 AND 30 THEN 3
        WHEN i.days_overdue BETWEEN 31 AND 60 THEN 4
        WHEN i.days_overdue BETWEEN 61 AND 90 THEN 5
        WHEN i.days_overdue > 90 THEN 6
        ELSE -1
    END AS aging_bucket_order,

    i.source_batch_id AS order_batch_id,
    i.ingestion_batch_id AS payment_batch_id,

    GREATEST(
        i.loaded_at,
        o.loaded_at,
        fxo.loaded_at,
        fxa.loaded_at
    ) AS loaded_at,

    fxo.exchange_rate
        AS exchange_rate_usd_to_local_order,

    fxa.exchange_rate
        AS exchange_rate_usd_to_local_as_of

FROM installments i

LEFT JOIN orders o
    ON i.order_key = o.order_key

LEFT JOIN calendar od
    ON o.order_date = od.calendar_date

LEFT JOIN calendar dd
    ON i.due_date = dd.calendar_date

LEFT JOIN calendar ad
    ON i.as_of_date = ad.calendar_date

LEFT JOIN calendar fr
    ON i.first_receipt_date = fr.calendar_date

LEFT JOIN calendar lr
    ON i.last_receipt_date = lr.calendar_date

LEFT JOIN calendar lp
    ON i.last_payment_date = lp.calendar_date

LEFT JOIN exchange_rates fxo
    ON o.order_date = fxo.exchange_date
    AND i.currency_code = fxo.to_currency

LEFT JOIN exchange_rates fxa
    ON i.as_of_date = fxa.exchange_date
    AND i.currency_code = fxa.to_currency

)

SELECT
    *,

    {% for metric in [
        'expected',
        'discount',
        'payable',
        'received',
        'refund',
        'net_received',
        'balance',
        'outstanding',
        'overpayment',
        'overdue'
    ] %}

    (
        {{ metric }}_amount_local
        / NULLIF(exchange_rate_usd_to_local_order, 0)
    )::NUMERIC(38,16) AS {{ metric }}_amount_usd_order,

    {% endfor %}

    {% for metric in [
        'balance',
        'outstanding',
        'overpayment',
        'overdue'
    ] %}

    (
        {{ metric }}_amount_local
        / NULLIF(exchange_rate_usd_to_local_as_of, 0)
    )::NUMERIC(38,16) AS {{ metric }}_amount_usd_as_of

    {% if not loop.last %},{% endif %}

    {% endfor %}

FROM base