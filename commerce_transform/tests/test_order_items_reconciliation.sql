WITH missing_items AS (

    SELECT order_key, line_number
    FROM {{ ref('stg_contoso__orderrows') }}

    EXCEPT

    SELECT order_key, line_number
    FROM {{ ref('int_order_items__enriched') }}

),

unexpected_items AS (

    SELECT order_key, line_number
    FROM {{ ref('int_order_items__enriched') }}

    EXCEPT

    SELECT order_key, line_number
    FROM {{ ref('stg_contoso__orderrows') }}

)

SELECT
    'missing_item' AS failure_type,
    order_key,
    line_number
FROM missing_items

UNION ALL

SELECT
    'unexpected_item' AS failure_type,
    order_key,
    line_number
FROM unexpected_items