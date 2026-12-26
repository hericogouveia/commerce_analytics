WITH source_data AS (

    SELECT *
    FROM {{ source('commerce', 'payments') }}

)

SELECT
    NULLIF(TRIM(payment_id), '')::TEXT
        AS payment_id,

    NULLIF(TRIM(order_key), '')::BIGINT
        AS order_key,

    NULLIF(TRIM(installment_number), '')::INTEGER
        AS installment_number,

    NULLIF(TRIM(payment_type), '')::TEXT
        AS payment_type,

    NULLIF(TRIM(payment_amount), '')::NUMERIC(28,2)
        AS payment_amount,

    NULLIF(TRIM(payment_date), '')::DATE
        AS payment_date,

    NULLIF(TRIM(payment_method), '')::TEXT
        AS payment_method,

    NULLIF(TRIM(currency_code), '')::TEXT
        AS currency_code,

    _batch_id AS ingestion_batch_id,

    _loaded_at AS loaded_at

FROM source_data