SELECT
    from_currency AS currency_code
FROM {{ ref('stg_contoso__currencyexchange') }}

UNION

SELECT
    to_currency AS currency_code
FROM {{ ref('stg_contoso__currencyexchange') }}