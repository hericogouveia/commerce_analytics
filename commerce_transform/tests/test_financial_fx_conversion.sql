SELECT
    'payment' AS record_type,
    payment_id AS record_key

FROM {{ ref('fct_payments') }}

WHERE FALSE

{% for basis in ['order', 'payment'] %}

    {% for metric in ['payment', 'receipt', 'refund'] %}

    OR ABS(
        {{ metric }}_amount_usd_{{ basis }}
        - (
            {{ metric }}_amount_local
            / NULLIF(exchange_rate_usd_to_local_{{ basis }}, 0)
        )
    ) > 0.000001

    {% endfor %}

{% endfor %}

UNION ALL

SELECT
    'installment' AS record_type,
    order_key::TEXT || '-' || installment_number::TEXT

FROM {{ ref('fct_payment_installments') }}

WHERE FALSE

{% for metric in [
    'expected', 'discount', 'payable', 'received',
    'refund', 'net_received', 'balance',
    'outstanding', 'overpayment', 'overdue'
] %}

    OR ABS(
        {{ metric }}_amount_usd_order
        - (
            {{ metric }}_amount_local
            / NULLIF(exchange_rate_usd_to_local_order, 0)
        )
    ) > 0.000001

{% endfor %}

{% for metric in [
    'balance', 'outstanding', 'overpayment', 'overdue'
] %}

    OR ABS(
        {{ metric }}_amount_usd_as_of
        - (
            {{ metric }}_amount_local
            / NULLIF(exchange_rate_usd_to_local_as_of, 0)
        )
    ) > 0.000001

{% endfor %}