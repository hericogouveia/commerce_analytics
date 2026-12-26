SELECT
    store_key,
    store_code,
    geo_area_key,
    country_code,
    country_name,
    state,
    open_date,
    close_date,
    store_description,
    square_meters,
    store_status,
    ingestion_batch_id,
    loaded_at

FROM {{ ref('stg_contoso__store') }}