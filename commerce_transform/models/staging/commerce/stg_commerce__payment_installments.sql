WITH source_data AS (

    SELECT *
    FROM {{ source('commerce', 'payment_installments') }}

)

SELECT
    NULLIF(TRIM(order_key), '')::BIGINT
        AS order_key,

    NULLIF(TRIM(installment_number), '')::INTEGER
        AS installment_number,

    NULLIF(TRIM(expected_amount), '')::NUMERIC(28,2)
        AS expected_amount,

    NULLIF(TRIM(discount_amount), '')::NUMERIC(28,2)
        AS discount_amount,

    NULLIF(TRIM(due_date), '')::DATE
        AS due_date,

    NULLIF(TRIM(currency_code), '')::TEXT
        AS currency_code,

    _batch_id::UUID
        AS ingestion_batch_id,

    _loaded_at::TIMESTAMPTZ
        AS loaded_at

FROM source_data