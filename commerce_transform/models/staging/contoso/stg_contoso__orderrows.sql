WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'orderrows') }}

)

SELECT
    NULLIF(TRIM(orderkey), '')::BIGINT
        AS order_key,

    NULLIF(TRIM(linenumber), '')::INTEGER
        AS line_number,

    NULLIF(TRIM(productkey), '')::BIGINT
        AS product_key,

    NULLIF(TRIM(quantity), '')::INTEGER
        AS quantity,

    NULLIF(TRIM(unitprice), '')::NUMERIC
        AS unit_price,

    NULLIF(TRIM(netprice), '')::NUMERIC
        AS net_price,

    NULLIF(TRIM(unitcost), '')::NUMERIC
        AS unit_cost,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data