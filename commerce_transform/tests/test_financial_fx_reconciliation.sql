WITH payments AS (

    SELECT
        order_key,
        installment_number,
        currency_code,
        payment_batch_id,

        SUM(receipt_amount_usd_order)
            AS received_amount_usd,

        SUM(refund_amount_usd_order)
            AS refund_amount_usd,

        SUM(payment_amount_usd_order)
            AS net_received_amount_usd

    FROM {{ ref('fct_payments') }}

    GROUP BY 1, 2, 3, 4

),

installments AS (

    SELECT *
    FROM {{ ref('fct_payment_installments') }}

)

SELECT
    COALESCE(i.order_key, p.order_key) AS order_key,
    COALESCE(i.installment_number, p.installment_number)
        AS installment_number,

    i.net_received_amount_usd_order,

    COALESCE(p.net_received_amount_usd, 0)
        AS payment_net_received_usd

FROM installments i

FULL OUTER JOIN payments p
    ON i.order_key = p.order_key
    AND i.installment_number = p.installment_number
    AND i.currency_code = p.currency_code
    AND i.payment_batch_id = p.payment_batch_id

WHERE
    i.order_key IS NULL

    OR ABS(
        i.received_amount_usd_order
        - COALESCE(p.received_amount_usd, 0)
    ) > 0.000001

    OR ABS(
        i.refund_amount_usd_order
        - COALESCE(p.refund_amount_usd, 0)
    ) > 0.000001

    OR ABS(
        i.net_received_amount_usd_order
        - COALESCE(p.net_received_amount_usd, 0)
    ) > 0.000001