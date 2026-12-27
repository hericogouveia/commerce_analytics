WITH payments AS (

    SELECT
        order_key,
        installment_number,
        currency_code,
        payment_batch_id,

        COUNT(*) AS payment_count,

        COUNT(*) FILTER (
            WHERE payment_type = 'receipt'
        ) AS receipt_count,

        COUNT(*) FILTER (
            WHERE payment_type = 'refund'
        ) AS refund_count,

        SUM(receipt_amount_local)
            AS received_amount_local,

        SUM(refund_amount_local)
            AS refund_amount_local,

        SUM(payment_amount_local)
            AS net_received_amount_local

    FROM {{ ref('fct_payments') }}

    GROUP BY 1, 2, 3, 4

),

installments AS (

    SELECT *
    FROM {{ ref('fct_payment_installments') }}

)

SELECT
    COALESCE(i.order_key, p.order_key)
        AS order_key,

    COALESCE(i.installment_number, p.installment_number)
        AS installment_number,

    i.net_received_amount_local
        AS installment_net_received,

    p.net_received_amount_local
        AS payment_net_received

FROM installments i

FULL OUTER JOIN payments p
    ON i.order_key = p.order_key
    AND i.installment_number = p.installment_number
    AND i.currency_code = p.currency_code
    AND i.payment_batch_id = p.payment_batch_id

WHERE
    i.order_key IS NULL

    OR i.payment_count IS DISTINCT FROM
        COALESCE(p.payment_count, 0)

    OR i.receipt_count IS DISTINCT FROM
        COALESCE(p.receipt_count, 0)

    OR i.refund_count IS DISTINCT FROM
        COALESCE(p.refund_count, 0)

    OR i.received_amount_local IS DISTINCT FROM
        COALESCE(p.received_amount_local, 0)

    OR i.refund_amount_local IS DISTINCT FROM
        COALESCE(p.refund_amount_local, 0)

    OR i.net_received_amount_local IS DISTINCT FROM
        COALESCE(p.net_received_amount_local, 0)