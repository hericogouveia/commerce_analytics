WITH installments AS (

    SELECT *
    FROM {{ ref('stg_commerce__payment_installments') }}

),

payments AS (

    SELECT *
    FROM {{ ref('int_payments__by_installment') }}

),

batches AS (

    SELECT *
    FROM {{ ref('stg_commerce__payment_ingestion_batches') }}

),

reconciled AS (

    SELECT
        i.order_key,
        i.installment_number,
        i.currency_code,
        i.due_date,

        b.as_of AS as_of_date,

        i.expected_amount,
        i.discount_amount,

        i.expected_amount - i.discount_amount
            AS payable_amount,

        COALESCE(p.payment_count, 0)
            AS payment_count,

        COALESCE(p.receipt_count, 0)
            AS receipt_count,

        COALESCE(p.refund_count, 0)
            AS refund_count,

        COALESCE(p.received_amount, 0)
            AS received_amount,

        COALESCE(p.refund_amount, 0)
            AS refund_amount,

        COALESCE(p.net_received_amount, 0)
            AS net_received_amount,

        p.first_receipt_date,
        p.last_receipt_date,
        p.last_payment_date,

        b.source_batch_id,
        b.source_batch_number,

        i.ingestion_batch_id,

        GREATEST(
            i.loaded_at,
            p.loaded_at,
            b.loaded_at
        ) AS loaded_at

    FROM installments i

    LEFT JOIN payments p
        ON i.order_key = p.order_key
        AND i.installment_number = p.installment_number

    LEFT JOIN batches b
        ON i.ingestion_batch_id = b.payment_batch_id

),

balances AS (

    SELECT
        *,

        payable_amount - net_received_amount
            AS balance_amount

    FROM reconciled

)

SELECT
    *,

    GREATEST(balance_amount, 0)
        AS outstanding_amount,

    GREATEST(-balance_amount, 0)
        AS overpayment_amount,

    CASE
        WHEN balance_amount < 0 THEN 'overpaid'
        WHEN balance_amount = 0 THEN 'paid'
        WHEN net_received_amount > 0 THEN 'partially_paid'
        ELSE 'unpaid'
    END AS settlement_status,

    CASE
        WHEN as_of_date IS NULL THEN 'unknown'
        WHEN balance_amount <= 0 THEN 'settled'
        WHEN due_date < as_of_date THEN 'overdue'
        WHEN due_date = as_of_date THEN 'due_today'
        ELSE 'not_due'
    END AS due_status,

    CASE
        WHEN balance_amount > 0
            AND due_date < as_of_date
        THEN balance_amount
        ELSE 0
    END AS overdue_amount,

    CASE
        WHEN balance_amount > 0
            AND due_date < as_of_date
        THEN as_of_date - due_date
        ELSE 0
    END AS days_overdue,

    (
        balance_amount > 0
        AND due_date < as_of_date
    ) AS is_overdue

FROM balances