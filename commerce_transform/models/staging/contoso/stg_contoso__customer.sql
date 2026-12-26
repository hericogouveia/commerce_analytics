WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'customer') }}

)

SELECT
    NULLIF(TRIM(customerkey), '')::BIGINT
        AS customer_key,

    NULLIF(TRIM(geoareakey), '')::BIGINT
        AS geo_area_key,

    NULLIF(TRIM(startdt), '')::DATE
        AS source_start_date,

    NULLIF(TRIM(enddt), '')::DATE
        AS source_end_date,

    NULLIF(TRIM(continent), '')::TEXT
        AS continent,

    NULLIF(TRIM(gender), '')::TEXT
        AS gender,

    NULLIF(TRIM(city), '')::TEXT
        AS city,

    NULLIF(TRIM(state), '')::TEXT
        AS state,

    NULLIF(TRIM(statefull), '')::TEXT
        AS state_full,

    NULLIF(TRIM(country), '')::TEXT
        AS country_code,

    NULLIF(TRIM(countryfull), '')::TEXT
        AS country_name,

    NULLIF(TRIM(age), '')::INTEGER
        AS source_age,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data