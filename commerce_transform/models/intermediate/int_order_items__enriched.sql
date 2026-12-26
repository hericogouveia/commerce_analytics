WITH orders AS (

    SELECT *
    FROM {{ ref('stg_contoso__orders') }}

),

orderrows AS (

    SELECT *
    FROM {{ ref('stg_contoso__orderrows') }}

),

exchange_rates AS (

    SELECT *
    FROM {{ ref('stg_contoso__currencyexchange') }}
    WHERE from_currency = 'USD'

),

enriched AS (

    SELECT
        r.order_key,
        r.line_number,
        r.product_key,

        o.customer_key,
        o.store_key,
        o.order_date,
        o.delivery_date,
        o.currency_code,

        r.quantity,

        r.unit_price AS unit_price_usd,
        r.net_price AS net_price_usd,
        r.unit_cost AS unit_cost_usd,

        r.quantity * r.unit_price
            AS gross_amount_usd,

        r.quantity * r.net_price
            AS net_amount_usd,

        r.quantity * (r.unit_price - r.net_price)
            AS discount_amount_usd,

        r.quantity * r.unit_cost
            AS cost_amount_usd,

        r.quantity * (r.net_price - r.unit_cost)
            AS gross_margin_usd,

        fx.exchange_rate
            AS exchange_rate_usd_to_local,

        r.ingestion_batch_id AS item_batch_id,
        o.ingestion_batch_id AS order_batch_id,
        fx.ingestion_batch_id AS exchange_batch_id,

        GREATEST(
            r.loaded_at,
            o.loaded_at,
            fx.loaded_at
        ) AS loaded_at

    FROM orderrows r

    LEFT JOIN orders o
        ON r.order_key = o.order_key

    LEFT JOIN exchange_rates fx
        ON o.order_date = fx.exchange_date
        AND o.currency_code = fx.to_currency

)

SELECT
    *,

    gross_amount_usd * exchange_rate_usd_to_local
        AS gross_amount_local,

    net_amount_usd * exchange_rate_usd_to_local
        AS net_amount_local,

    discount_amount_usd * exchange_rate_usd_to_local
        AS discount_amount_local,

    cost_amount_usd * exchange_rate_usd_to_local
        AS cost_amount_local,

    gross_margin_usd * exchange_rate_usd_to_local
        AS gross_margin_local

FROM enriched