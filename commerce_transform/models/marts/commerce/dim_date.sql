SELECT
    date_key,
    calendar_date,
    year,
    year_quarter,
    year_quarter_number,
    quarter,
    year_month,
    year_month_short,
    year_month_number,
    month,
    month_short,
    month_number,
    day_of_week,
    day_of_week_short,
    day_of_week_number,
    working_day,
    working_day_number,
    ingestion_batch_id,
    loaded_at

FROM {{ ref('stg_contoso__date') }}