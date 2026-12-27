SELECT
    p.payment_id,
    p.order_key,
    p.installment_number,
    p.payment_type,
    p.payment_amount,
    p.payment_date

FROM {{ ref('stg_commerce__payments') }} p

LEFT JOIN {{ ref('stg_commerce__payment_installments') }} i
    ON p.order_key = i.order_key
    AND p.installment_number = i.installment_number

LEFT JOIN {{ ref('stg_commerce__payment_ingestion_batches') }} b
    ON p.ingestion_batch_id = b.payment_batch_id

WHERE
    i.order_key IS NULL

    OR b.payment_batch_id IS NULL

    OR p.currency_code IS DISTINCT FROM i.currency_code

    OR p.ingestion_batch_id IS DISTINCT FROM i.ingestion_batch_id

    OR (p.payment_type = 'receipt' AND p.payment_amount <= 0)

    OR (p.payment_type = 'refund' AND p.payment_amount >= 0)

    OR p.payment_date > b.as_of