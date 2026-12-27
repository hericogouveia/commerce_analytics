WITH fact_rates AS (

    SELECT DISTINCT
        'payment_order' AS rate_role,
        currency_code,
        order_date_key AS date_key,
        exchange_rate_usd_to_local_order AS rate_used

    FROM {{ ref('fct_payments') }}

    UNION ALL

    SELECT DISTINCT
        'payment_transaction',
        currency_code,
        payment_date_key,
        exchange_rate_usd_to_local_payment

    FROM {{ ref('fct_payments') }}

    UNION ALL

    SELECT DISTINCT
        'installment_order',
        currency_code,
        order_date_key,
        exchange_rate_usd_to_local_order

    FROM {{ ref('fct_payment_installments') }}

    UNION ALL

    SELECT DISTINCT
        'installment_as_of',
        currency_code,
        as_of_date_key,
        exchange_rate_usd_to_local_as_of

    FROM {{ ref('fct_payment_installments') }}

),

source_rates AS (

    SELECT
        exchange_date,
        to_currency,

        COUNT(*) AS rate_count,
        MIN(exchange_rate) AS expected_rate

    FROM {{ ref('stg_contoso__currencyexchange') }}

    WHERE from_currency = 'USD'

    GROUP BY 1, 2

)

SELECT
    f.rate_role,
    f.currency_code,
    d.calendar_date,
    f.rate_used,
    fx.expected_rate

FROM fact_rates f

LEFT JOIN {{ ref('dim_date') }} d
    ON f.date_key = d.date_key

LEFT JOIN source_rates fx
    ON d.calendar_date = fx.exchange_date
    AND f.currency_code = fx.to_currency

WHERE
    fx.rate_count IS DISTINCT FROM 1

    OR f.rate_used IS DISTINCT FROM fx.expected_rate

    OR f.rate_used <= 0

    OR (
        f.currency_code = 'USD'
        AND f.rate_used <> 1
    )