WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'product') }}

)

SELECT
    NULLIF(TRIM(productkey), '')::BIGINT
        AS product_key,

    NULLIF(TRIM(productcode), '')
        AS product_code,

    NULLIF(TRIM(productname), '')
        AS product_name,

    NULLIF(TRIM(manufacturer), '')
        AS manufacturer,

    NULLIF(TRIM(brand), '')
        AS brand,

    NULLIF(TRIM(color), '')
        AS color,

    NULLIF(TRIM(weightunit), '')
        AS weight_unit,

    NULLIF(TRIM(weight), '')::NUMERIC
        AS weight,

    NULLIF(TRIM(cost), '')::NUMERIC
        AS cost,

    NULLIF(TRIM(price), '')::NUMERIC
        AS price,

    NULLIF(TRIM(categorykey), '')::BIGINT
        AS category_key,

    NULLIF(TRIM(categoryname), '')
        AS category_name,

    NULLIF(TRIM(subcategorykey), '')::BIGINT
        AS subcategory_key,

    NULLIF(TRIM(subcategoryname), '')
        AS subcategory_name,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data