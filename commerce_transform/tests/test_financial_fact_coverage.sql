WITH staging_keys AS (

    SELECT
        'payment' AS record_type,
        payment_id AS record_key

    FROM {{ ref('stg_commerce__payments') }}

    UNION ALL

    SELECT
        'installment',
        order_key::TEXT || '-' || installment_number::TEXT

    FROM {{ ref('stg_commerce__payment_installments') }}

),

gold_keys AS (

    SELECT
        'payment' AS record_type,
        payment_id AS record_key

    FROM {{ ref('fct_payments') }}

    UNION ALL

    SELECT
        'installment',
        order_key::TEXT || '-' || installment_number::TEXT

    FROM {{ ref('fct_payment_installments') }}

)

SELECT
    COALESCE(s.record_type, g.record_type)
        AS record_type,

    COALESCE(s.record_key, g.record_key)
        AS record_key

FROM staging_keys s

FULL OUTER JOIN gold_keys g
    ON s.record_type = g.record_type
    AND s.record_key = g.record_key

WHERE
    s.record_key IS NULL
    OR g.record_key IS NULL