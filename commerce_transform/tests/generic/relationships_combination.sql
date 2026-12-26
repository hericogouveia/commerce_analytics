{% test relationships_combination(
    model,
    to,
    from_columns,
    to_columns
) %}

    {% if (from_columns | length) == 0
        or (from_columns | length) != (to_columns | length) %}

        {{ exceptions.raise_compiler_error(
            "As listas de colunas devem possuir o mesmo tamanho e nao podem estar vazias."
        ) }}

    {% endif %}

    SELECT
        child.*

    FROM {{ model }} child

    WHERE

        {% for column in from_columns %}

            child.{{ adapter.quote(column) }} IS NOT NULL
            AND

        {% endfor %}

        NOT EXISTS (

            SELECT 1
            FROM {{ to }} parent

            WHERE

                {% for column in from_columns %}

                    child.{{ adapter.quote(column) }}
                    =
                    parent.{{ adapter.quote(
                        to_columns[loop.index0]
                    ) }}

                    {% if not loop.last %}
                        AND
                    {% endif %}

                {% endfor %}

        )

{% endtest %}