WITH batches AS (

    SELECT *
    FROM {{ ref('stg_commerce__payment_ingestion_batches') }}

),

installments AS (

    SELECT
        payment_batch_id,
        COUNT(DISTINCT order_key) AS order_count,
        COUNT(*) AS installment_count

    FROM {{ ref('fct_payment_installments') }}

    GROUP BY payment_batch_id

),

payments AS (

    SELECT
        payment_batch_id,
        COUNT(*) AS payment_count

    FROM {{ ref('fct_payments') }}

    GROUP BY payment_batch_id

),

batch_keys AS (

    SELECT payment_batch_id FROM batches

    UNION

    SELECT payment_batch_id FROM installments

    UNION

    SELECT payment_batch_id FROM payments

)

SELECT
    k.payment_batch_id,

    b.order_count AS expected_orders,
    i.order_count AS actual_orders,

    b.installment_count AS expected_installments,
    i.installment_count AS actual_installments,

    b.payment_count AS expected_payments,
    COALESCE(p.payment_count, 0) AS actual_payments

FROM batch_keys k

LEFT JOIN batches b
    ON k.payment_batch_id = b.payment_batch_id

LEFT JOIN installments i
    ON k.payment_batch_id = i.payment_batch_id

LEFT JOIN payments p
    ON k.payment_batch_id = p.payment_batch_id

WHERE
    b.payment_batch_id IS NULL

    OR b.order_count IS DISTINCT FROM
        COALESCE(i.order_count, 0)

    OR b.installment_count IS DISTINCT FROM
        COALESCE(i.installment_count, 0)

    OR b.payment_count IS DISTINCT FROM
        COALESCE(p.payment_count, 0)