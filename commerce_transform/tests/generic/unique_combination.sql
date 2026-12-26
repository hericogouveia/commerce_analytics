{% test unique_combination(model, column_names) %}

    {% set quoted_columns = [] %}

    {% for column in column_names %}
        {% do quoted_columns.append(adapter.quote(column)) %}
    {% endfor %}

    SELECT
        {{ quoted_columns | join(', ') }},
        COUNT(*) AS quantidade

    FROM {{ model }}

    GROUP BY
        {{ quoted_columns | join(', ') }}

    HAVING COUNT(*) > 1

{% endtest %}