WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'orders') }}

)

SELECT
    NULLIF(TRIM(orderkey), '')::BIGINT
        AS order_key,

    NULLIF(TRIM(customerkey), '')::BIGINT
        AS customer_key,

    NULLIF(TRIM(storekey), '')::BIGINT
        AS store_key,

    NULLIF(TRIM(orderdate), '')::DATE
        AS order_date,

    NULLIF(TRIM(deliverydate), '')::DATE
        AS delivery_date,

    NULLIF(TRIM(currencycode), '')::TEXT
        AS currency_code,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data