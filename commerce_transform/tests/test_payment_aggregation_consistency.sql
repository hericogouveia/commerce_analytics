SELECT *

FROM {{ ref('int_payments__by_installment') }}

WHERE
    payment_count <> receipt_count + refund_count

    OR payment_count <= 0

    OR received_amount < 0

    OR refund_amount < 0

    OR net_received_amount <> received_amount - refund_amount