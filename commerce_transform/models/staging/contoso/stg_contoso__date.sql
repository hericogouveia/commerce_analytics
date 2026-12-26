WITH source_data AS (

    SELECT *
    FROM {{ source('contoso', 'date') }}

)

SELECT
    NULLIF(TRIM(date), '')::DATE
        AS calendar_date,

    NULLIF(TRIM(datekey), '')::BIGINT
        AS date_key,

    NULLIF(TRIM(year), '')::INTEGER
        AS year,

    NULLIF(TRIM(yearquarter), '')::TEXT
        AS year_quarter,

    NULLIF(TRIM(yearquarternumber), '')::INTEGER
        AS year_quarter_number,

    NULLIF(TRIM(quarter), '')::TEXT
        AS quarter,

    NULLIF(TRIM(yearmonth), '')::TEXT
        AS year_month,

    NULLIF(TRIM(yearmonthshort), '')::TEXT
        AS year_month_short,

    NULLIF(TRIM(yearmonthnumber), '')::INTEGER
        AS year_month_number,

    NULLIF(TRIM(month), '')::TEXT
        AS month,

    NULLIF(TRIM(monthshort), '')::TEXT
        AS month_short,

    NULLIF(TRIM(monthnumber), '')::INTEGER
        AS month_number,

    NULLIF(TRIM(dayofweek), '')::TEXT
        AS day_of_week,

    NULLIF(TRIM(dayofweekshort), '')::TEXT
        AS day_of_week_short,

    NULLIF(TRIM(dayofweeknumber), '')::INTEGER
        AS day_of_week_number,

    NULLIF(TRIM(workingday), '')::BOOLEAN
        AS working_day,

    NULLIF(TRIM(workingdaynumber), '')::INTEGER
        AS working_day_number,

    _batch_id AS ingestion_batch_id,
    _loaded_at AS loaded_at

FROM source_data