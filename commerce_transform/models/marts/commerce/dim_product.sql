SELECT
    product_key,
    product_code,
    product_name,
    manufacturer,
    brand,
    color,

    weight_unit,
    weight,

    cost AS catalog_cost,
    price AS catalog_price,

    category_key,
    category_name,
    subcategory_key,
    subcategory_name,

    ingestion_batch_id,
    loaded_at

FROM {{ ref('stg_contoso__product') }}