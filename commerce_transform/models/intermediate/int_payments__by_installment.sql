WITH payments AS (

    SELECT *
    FROM {{ ref('stg_commerce__payments') }}

)

SELECT
    order_key,
    installment_number,

    COUNT(*) AS payment_count,

    COUNT(*) FILTER (
        WHERE payment_type = 'receipt'
    ) AS receipt_count,

    COUNT(*) FILTER (
        WHERE payment_type = 'refund'
    ) AS refund_count,

    SUM(
        CASE
            WHEN payment_type = 'receipt'
            THEN payment_amount
            ELSE 0
        END
    ) AS received_amount,

    SUM(
        CASE
            WHEN payment_type = 'refund'
            THEN -payment_amount
            ELSE 0
        END
    ) AS refund_amount,

    SUM(payment_amount)
        AS net_received_amount,

    MIN(payment_date) FILTER (
        WHERE payment_type = 'receipt'
    ) AS first_receipt_date,

    MAX(payment_date) FILTER (
        WHERE payment_type = 'receipt'
    ) AS last_receipt_date,

    MAX(payment_date)
        AS last_payment_date,

    MAX(loaded_at)
        AS loaded_at

FROM payments

GROUP BY
    order_key,
    installment_number