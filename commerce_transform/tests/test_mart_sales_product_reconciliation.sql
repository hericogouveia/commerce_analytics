WITH expected AS (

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

        SUM(i.{{ metric }}_usd)
            AS {{ metric }}_usd,

        SUM(i.{{ metric }}_local)
            AS {{ metric }}_local

        {% if not loop.last %},{% endif %}

        {% endfor %}

    FROM {{ ref('fct_order_items') }} i

    LEFT JOIN {{ ref('dim_date') }} d
        ON i.order_date_key = d.date_key

    GROUP BY 1, 2, 3, 4

),

actual AS (

    SELECT
        order_month,
        product_key,
        store_key,
        currency_code,
        item_count,
        total_quantity,

        {% for metric in [
            'gross_amount',
            'net_amount',
            'discount_amount',
            'cost_amount',
            'gross_margin'
        ] %}

        {{ metric }}_usd,
        {{ metric }}_local

        {% if not loop.last %},{% endif %}

        {% endfor %}

    FROM {{ ref('mart_sales_product_summary') }}

),

missing_or_divergent AS (

    SELECT * FROM expected

    EXCEPT

    SELECT * FROM actual

),

unexpected_or_divergent AS (

    SELECT * FROM actual

    EXCEPT

    SELECT * FROM expected

)

SELECT
    'missing_or_divergent' AS failure_type,
    *

FROM missing_or_divergent

UNION ALL

SELECT
    'unexpected_or_divergent' AS failure_type,
    *

FROM unexpected_or_divergent