WITH orders AS (

    SELECT *
    FROM {{ ref('stg_contoso__orders') }}

),

calendar AS (

    SELECT
        date_key,
        calendar_date
    FROM {{ ref('dim_date') }}

),

order_totals AS (

    SELECT
        order_key,

        COUNT(*) AS item_count,
        SUM(quantity) AS total_quantity,

        SUM(gross_amount_usd) AS gross_amount_usd,
        SUM(net_amount_usd) AS net_amount_usd,
        SUM(discount_amount_usd) AS discount_amount_usd,
        SUM(cost_amount_usd) AS cost_amount_usd,
        SUM(gross_margin_usd) AS gross_margin_usd,

        SUM(gross_amount_local) AS gross_amount_local,
        SUM(net_amount_local) AS net_amount_local,
        SUM(discount_amount_local) AS discount_amount_local,
        SUM(cost_amount_local) AS cost_amount_local,
        SUM(gross_margin_local) AS gross_margin_local,

        MAX(loaded_at) AS items_loaded_at

    FROM {{ ref('fct_order_items') }}

    GROUP BY order_key

)

SELECT
    o.order_key,
    o.customer_key,
    o.store_key,

    od.date_key AS order_date_key,
    dd.date_key AS delivery_date_key,

    o.currency_code,

    o.delivery_date - o.order_date AS delivery_days,

    t.item_count,
    t.total_quantity,

    t.gross_amount_usd::NUMERIC(28,8) AS gross_amount_usd,
    t.net_amount_usd::NUMERIC(28,8) AS net_amount_usd,
    t.discount_amount_usd::NUMERIC(28,8) AS discount_amount_usd,
    t.cost_amount_usd::NUMERIC(28,8) AS cost_amount_usd,
    t.gross_margin_usd::NUMERIC(28,8) AS gross_margin_usd,

    t.gross_amount_local::NUMERIC(38,16) AS gross_amount_local,
    t.net_amount_local::NUMERIC(38,16) AS net_amount_local,
    t.discount_amount_local::NUMERIC(38,16) AS discount_amount_local,
    t.cost_amount_local::NUMERIC(38,16) AS cost_amount_local,
    t.gross_margin_local::NUMERIC(38,16) AS gross_margin_local,

    o.ingestion_batch_id AS order_batch_id,

    GREATEST(
        o.loaded_at,
        t.items_loaded_at
    ) AS loaded_at

FROM orders o

LEFT JOIN order_totals t
    ON o.order_key = t.order_key

LEFT JOIN calendar od
    ON o.order_date = od.calendar_date

LEFT JOIN calendar dd
    ON o.delivery_date = dd.calendar_date