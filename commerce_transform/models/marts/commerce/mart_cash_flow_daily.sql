WITH payments AS (

    SELECT *
    FROM {{ ref('fct_payments') }}

)

SELECT
    payment_date_key,
    as_of_date_key,
    store_key,
    currency_code,
    payment_method,

    COUNT(*) AS movement_count,

    COUNT(*) FILTER (
        WHERE payment_type = 'receipt'
    ) AS receipt_count,

    COUNT(*) FILTER (
        WHERE payment_type = 'refund'
    ) AS refund_count,

    {% for basis in ['local', 'usd_order', 'usd_payment'] %}

    SUM(
        receipt_amount_{{ basis }}
    )::NUMERIC(
        38, {{ 2 if basis == 'local' else 16 }}
    ) AS received_amount_{{ basis }},

    SUM(
        refund_amount_{{ basis }}
    )::NUMERIC(
        38, {{ 2 if basis == 'local' else 16 }}
    ) AS refund_amount_{{ basis }},

    SUM(
        payment_amount_{{ basis }}
    )::NUMERIC(
        38, {{ 2 if basis == 'local' else 16 }}
    ) AS net_received_amount_{{ basis }},

    {% endfor %}

    SUM(
        payment_amount_usd_payment
        - payment_amount_usd_order
    )::NUMERIC(38,16) AS fx_difference_usd,

    MAX(loaded_at) AS loaded_at

FROM payments

GROUP BY 1, 2, 3, 4, 5