WITH commercial AS (

    SELECT
        o.order_key,
        o.currency_code,
        o.ingestion_batch_id AS source_batch_id,

        ROUND(SUM(e.net_amount_local), 2)
            AS order_net_amount

    FROM {{ ref('stg_contoso__orders') }} o

    INNER JOIN {{ ref('stg_commerce__payment_ingestion_batches') }} b
        ON o.ingestion_batch_id = b.source_batch_id

    LEFT JOIN {{ ref('int_order_items__enriched') }} e
        ON o.order_key = e.order_key

    GROUP BY 1, 2, 3

),

financial AS (

    SELECT
        order_key,
        currency_code,
        source_batch_id,

        SUM(expected_amount)
            AS installment_total

    FROM {{ ref('int_payment_installments__reconciled') }}

    GROUP BY 1, 2, 3

)

SELECT
    COALESCE(c.order_key, f.order_key)
        AS order_key,

    c.order_net_amount,
    f.installment_total

FROM commercial c

FULL OUTER JOIN financial f
    ON c.order_key = f.order_key
    AND c.currency_code = f.currency_code
    AND c.source_batch_id = f.source_batch_id

WHERE
    c.order_key IS NULL

    OR f.order_key IS NULL

    OR c.order_net_amount IS NULL

    OR c.order_net_amount IS DISTINCT FROM f.installment_total