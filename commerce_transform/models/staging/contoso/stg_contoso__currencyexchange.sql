WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'currencyexchange') }}

)

SELECT
    NULLIF(TRIM(date), '')::DATE
        AS exchange_date,

    NULLIF(TRIM(fromcurrency), '')::TEXT
        AS from_currency,

    NULLIF(TRIM(tocurrency), '')::TEXT
        AS to_currency,

    NULLIF(TRIM(exchange), '')::NUMERIC
        AS exchange_rate,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data