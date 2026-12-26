SELECT
    customer_key,
    geo_area_key,
    source_start_date,
    source_end_date,
    continent,
    gender,
    city,
    state,
    state_full,
    country_code,
    country_name,
    source_age,
    ingestion_batch_id,
    loaded_at

FROM {{ ref('stg_contoso__customer') }}