WITH payments AS (

    SELECT *
    FROM {{ ref('stg_commerce__payments') }}

),

orders AS (

    SELECT *
    FROM {{ ref('stg_contoso__orders') }}

),

batches AS (

    SELECT *
    FROM {{ ref('stg_commerce__payment_ingestion_batches') }}

),

calendar AS (

    SELECT
        date_key,
        calendar_date
    FROM {{ ref('dim_date') }}

)

SELECT
    p.payment_id,
    p.order_key,
    p.installment_number,

    o.customer_key,
    o.store_key,

    od.date_key AS order_date_key,
    pd.date_key AS payment_date_key,
    ad.date_key AS as_of_date_key,

    p.currency_code,
    p.payment_type,
    p.payment_method,

    p.payment_amount::NUMERIC(28,2)
        AS payment_amount_local,

    (
        CASE
            WHEN p.payment_type = 'receipt'
            THEN p.payment_amount
            ELSE 0
        END
    )::NUMERIC(28,2) AS receipt_amount_local,

    (
        CASE
            WHEN p.payment_type = 'refund'
            THEN -p.payment_amount
            ELSE 0
        END
    )::NUMERIC(28,2) AS refund_amount_local,

    o.ingestion_batch_id AS order_batch_id,
    p.ingestion_batch_id AS payment_batch_id,

    GREATEST(
        p.loaded_at,
        o.loaded_at,
        b.loaded_at
    ) AS loaded_at

FROM payments p

LEFT JOIN orders o
    ON p.order_key = o.order_key

LEFT JOIN batches b
    ON p.ingestion_batch_id = b.payment_batch_id

LEFT JOIN calendar od
    ON o.order_date = od.calendar_date

LEFT JOIN calendar pd
    ON p.payment_date = pd.calendar_date

LEFT JOIN calendar ad
    ON b.as_of = ad.calendar_date