-- Independent check of the coverage and cardinality of the historical FX keys.
WITH required AS (
    SELECT DISTINCT snapshot_date, currency_code
    FROM {{ ref('int_receivables_monthly_by_batch') }}
),
matched AS (
    SELECT r.snapshot_date, r.currency_code,
        COUNT(fx.exchange_date) AS rate_count,
        COUNT(*) FILTER (WHERE fx.exchange_date IS NOT NULL AND
            (fx.exchange_rate IS NULL OR fx.exchange_rate <= 0)) AS invalid_rates
    FROM required r
    LEFT JOIN {{ ref('stg_contoso__currencyexchange') }} fx
        ON r.snapshot_date = fx.exchange_date
        AND r.currency_code = fx.to_currency
        AND fx.from_currency = 'USD'
    GROUP BY 1, 2
)
SELECT *
FROM matched
WHERE rate_count <> 1 OR invalid_rates <> 0
