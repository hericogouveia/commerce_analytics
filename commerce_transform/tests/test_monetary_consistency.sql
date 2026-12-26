SELECT
    order_key,
    line_number,
    currency_code,
    exchange_rate_usd_to_local,
    gross_amount_usd,
    discount_amount_usd,
    net_amount_usd,
    cost_amount_usd,
    gross_margin_usd,
    net_amount_local

FROM {{ ref('int_order_items__enriched') }}

WHERE
    exchange_rate_usd_to_local <= 0

    OR (
        currency_code = 'USD'
        AND exchange_rate_usd_to_local IS DISTINCT FROM 1
    )

    OR gross_amount_usd - discount_amount_usd
        IS DISTINCT FROM net_amount_usd

    OR net_amount_usd - cost_amount_usd
        IS DISTINCT FROM gross_margin_usd

    OR net_amount_usd * exchange_rate_usd_to_local
        IS DISTINCT FROM net_amount_local

    OR cost_amount_usd * exchange_rate_usd_to_local
        IS DISTINCT FROM cost_amount_local

    OR gross_margin_usd * exchange_rate_usd_to_local
        IS DISTINCT FROM gross_margin_local