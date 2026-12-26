WITH source_data AS (

    SELECT *
    FROM {{ source('commerce', 'payment_ingestion_batches') }}

)

SELECT
    source_batch_number,
    source_batch_id,
    payment_batch_id,
    as_of,
    order_count,
    installment_count,
    payment_count,
    loaded_at

FROM source_data