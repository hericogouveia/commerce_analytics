WITH installments AS (

    SELECT *
    FROM {{ ref('fct_payment_installments') }}

)

SELECT
    as_of_date_key,
    store_key,
    currency_code,
    settlement_status,
    aging_bucket,
    aging_bucket_order,

    COUNT(*) AS installment_count,

    COUNT(*) FILTER (
        WHERE outstanding_amount_local > 0
    ) AS outstanding_installment_count,

    COUNT(*) FILTER (
        WHERE is_overdue
    ) AS overdue_installment_count,

    {% for metric in [
        'expected',
        'discount',
        'payable',
        'net_received',
        'outstanding',
        'overdue',
        'overpayment'
    ] %}

    SUM(
        {{ metric }}_amount_local
    )::NUMERIC(38,2) AS {{ metric }}_amount_local,

    {% endfor %}

    {% for metric in [
        'expected',
        'discount',
        'payable',
        'net_received'
    ] %}

    SUM(
        {{ metric }}_amount_usd_order
    )::NUMERIC(38,16) AS {{ metric }}_amount_usd_order,

    {% endfor %}

    {% for metric in [
        'outstanding',
        'overdue',
        'overpayment'
    ] %}

    SUM(
        {{ metric }}_amount_usd_as_of
    )::NUMERIC(38,16) AS {{ metric }}_amount_usd_as_of,

    {% endfor %}

    MAX(loaded_at) AS loaded_at

FROM installments

GROUP BY 1, 2, 3, 4, 5, 6