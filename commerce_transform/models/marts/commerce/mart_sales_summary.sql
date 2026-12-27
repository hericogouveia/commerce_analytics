WITH orders AS (

    SELECT *
    FROM {{ ref('fct_orders') }}

)

SELECT
    order_date_key,
    store_key,
    currency_code,

    COUNT(*) AS order_count,

    SUM(item_count)::BIGINT
        AS item_count,

    SUM(total_quantity)::BIGINT
        AS total_quantity,

    {% for metric in [
        'gross_amount',
        'net_amount',
        'discount_amount',
        'cost_amount',
        'gross_margin'
    ] %}

    SUM(
        {{ metric }}_usd
    )::NUMERIC(38,8) AS {{ metric }}_usd,

    SUM(
        {{ metric }}_local
    )::NUMERIC(38,16) AS {{ metric }}_local,

    {% endfor %}

    MAX(loaded_at) AS loaded_at

FROM orders

GROUP BY 1, 2, 3