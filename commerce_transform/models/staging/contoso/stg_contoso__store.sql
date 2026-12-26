WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'store') }}

)

SELECT
    NULLIF(TRIM(storekey), '')::BIGINT
        AS store_key,

    NULLIF(TRIM(storecode), '')::TEXT
        AS store_code,

    NULLIF(TRIM(geoareakey), '')::BIGINT
        AS geo_area_key,

    NULLIF(TRIM(countrycode), '')::TEXT
        AS country_code,

    NULLIF(TRIM(countryname), '')::TEXT
        AS country_name,

    NULLIF(TRIM(state), '')::TEXT
        AS state,

    NULLIF(TRIM(opendate), '')::DATE
        AS open_date,

    NULLIF(TRIM(closedate), '')::DATE
        AS close_date,

    NULLIF(TRIM(description), '')::TEXT
        AS store_description,

    NULLIF(TRIM(squaremeters), '')::NUMERIC
        AS square_meters,

    NULLIF(TRIM(status), '')::TEXT
        AS store_status,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data