SELECT *

FROM {{ ref('int_payment_installments__reconciled') }}

WHERE
    expected_amount <= 0

    OR discount_amount < 0

    OR discount_amount > expected_amount

    OR payable_amount <> expected_amount - discount_amount

    OR net_received_amount <> received_amount - refund_amount

    OR balance_amount <> payable_amount - net_received_amount

    OR outstanding_amount <> GREATEST(balance_amount, 0)

    OR overpayment_amount <> GREATEST(-balance_amount, 0)

    OR overdue_amount <> CASE
        WHEN outstanding_amount > 0
            AND due_date < as_of_date
        THEN outstanding_amount
        ELSE 0
    END

    OR days_overdue <> CASE
        WHEN outstanding_amount > 0
            AND due_date < as_of_date
        THEN as_of_date - due_date
        ELSE 0
    END

    OR is_overdue IS DISTINCT FROM (
        outstanding_amount > 0
        AND due_date < as_of_date
    )