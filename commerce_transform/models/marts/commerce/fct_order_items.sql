WITH items AS (

    SELECT *
    FROM {{ ref('int_order_items__enriched') }}

),

calendar AS (

    SELECT
        date_key,
        calendar_date
    FROM {{ ref('dim_date') }}

)

SELECT
    i.order_key,
    i.line_number,

    i.product_key,
    i.customer_key,
    i.store_key,

    od.date_key AS order_date_key,
    dd.date_key AS delivery_date_key,

    i.currency_code,
    i.quantity,

    i.unit_price_usd::NUMERIC(22,8) AS unit_price_usd,
    i.net_price_usd::NUMERIC(22,8) AS net_price_usd,
    i.unit_cost_usd::NUMERIC(22,8) AS unit_cost_usd,

    i.gross_amount_usd::NUMERIC(22,8) AS gross_amount_usd,
    i.net_amount_usd::NUMERIC(22,8) AS net_amount_usd,
    i.discount_amount_usd::NUMERIC(22,8) AS discount_amount_usd,
    i.cost_amount_usd::NUMERIC(22,8) AS cost_amount_usd,
    i.gross_margin_usd::NUMERIC(22,8) AS gross_margin_usd,

    i.exchange_rate_usd_to_local::NUMERIC(18,8)
        AS exchange_rate_usd_to_local,

    i.gross_amount_local::NUMERIC(32,16) AS gross_amount_local,
    i.net_amount_local::NUMERIC(32,16) AS net_amount_local,
    i.discount_amount_local::NUMERIC(32,16) AS discount_amount_local,
    i.cost_amount_local::NUMERIC(32,16) AS cost_amount_local,
    i.gross_margin_local::NUMERIC(32,16) AS gross_margin_local,

    i.item_batch_id,
    i.order_batch_id,
    i.exchange_batch_id,
    i.loaded_at

FROM items i

LEFT JOIN calendar od
    ON i.order_date = od.calendar_date

LEFT JOIN calendar dd
    ON i.delivery_date = dd.calendar_date