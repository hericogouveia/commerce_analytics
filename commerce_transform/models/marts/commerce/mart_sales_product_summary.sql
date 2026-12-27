WITH items AS (

    SELECT *
    FROM {{ ref('fct_order_items') }}

),

calendar AS (

    SELECT
        date_key,
        calendar_date

    FROM {{ ref('dim_date') }}

)

SELECT
    DATE_TRUNC(
        'month',
        d.calendar_date
    )::DATE AS order_month,

    i.product_key,
    i.store_key,
    i.currency_code,

    COUNT(*) AS item_count,

    SUM(i.quantity)::BIGINT AS total_quantity,

    {% for metric in [
        'gross_amount',
        'net_amount',
        'discount_amount',
        'cost_amount',
        'gross_margin'
    ] %}

    SUM(
        i.{{ metric }}_usd
    )::NUMERIC(38,8) AS {{ metric }}_usd,

    SUM(
        i.{{ metric }}_local
    )::NUMERIC(38,16) AS {{ metric }}_local,

    {% endfor %}

    MAX(i.loaded_at) AS loaded_at

FROM items i

LEFT JOIN calendar d
    ON i.order_date_key = d.date_key

GROUP BY 1, 2, 3, 4