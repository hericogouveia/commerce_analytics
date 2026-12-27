{% test aggregate_reconciliation(
    model,
    source_model,
    dimensions,
    measures
) %}

WITH expected AS (

    SELECT
        {{ dimensions | join(', ') }},

        {% for name, expression in measures.items() %}

            {{ expression }} AS {{ name }}

            {% if not loop.last %},{% endif %}

        {% endfor %}

    FROM {{ source_model }}

    GROUP BY {{ dimensions | join(', ') }}

),

actual AS (

    SELECT
        {{ dimensions | join(', ') }},

        {{ measures.keys() | join(', ') }}

    FROM {{ model }}

),

missing_or_divergent AS (

    SELECT * FROM expected

    EXCEPT

    SELECT * FROM actual

),

unexpected_or_divergent AS (

    SELECT * FROM actual

    EXCEPT

    SELECT * FROM expected

)

SELECT
    'missing_or_divergent' AS failure_type,
    *

FROM missing_or_divergent

UNION ALL

SELECT
    'unexpected_or_divergent' AS failure_type,
    *

FROM unexpected_or_divergent

{% endtest %}