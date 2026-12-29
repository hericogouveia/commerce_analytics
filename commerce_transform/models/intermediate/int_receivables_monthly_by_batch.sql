{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='fail'
) }}

{% set requested_batch = var('receivables_snapshot_batch', none) %}
{% if requested_batch is not none and (requested_batch | int) < 1 %}
    {{ exceptions.raise_compiler_error("receivables_snapshot_batch deve ser um numero positivo") }}
{% endif %}
{% if flags.FULL_REFRESH and requested_batch is not none %}
    {{ exceptions.raise_compiler_error("Nao utilize full-refresh com um unico lote de snapshots") }}
{% endif %}

{# Each interval contributes only at its beginning and end; never month x installment. #}
{% set dimensions = [
    'payment_batch_id', 'source_batch_number', 'cutoff_date', 'store_key',
    'currency_code', 'settlement_status', 'aging_bucket', 'aging_bucket_order'
] %}
{% set metrics = [
    'installment_count', 'outstanding_installment_count', 'overdue_installment_count',
    'expected_amount_local', 'discount_amount_local', 'payable_amount_local',
    'net_received_amount_local', 'outstanding_amount_local',
    'overdue_amount_local', 'overpayment_amount_local',
    'expected_amount_usd_order', 'discount_amount_usd_order',
    'payable_amount_usd_order', 'net_received_amount_usd_order'
] %}

WITH selected_batches AS (

    SELECT
        b.source_batch_number,
        b.payment_batch_id,
        b.as_of AS cutoff_date,
        (DATE_TRUNC('month', b.as_of) + INTERVAL '1 month')::DATE
            AS cutoff_end_exclusive

    FROM {{ ref('stg_commerce__payment_ingestion_batches') }} b

    -- This snapshot is explicitly defined for completed calendar months.
    WHERE b.as_of = (
        DATE_TRUNC('month', b.as_of) + INTERVAL '1 month' - INTERVAL '1 day'
    )::DATE

    {% if requested_batch is not none %}
    AND b.source_batch_number = {{ requested_batch | int }}
    {% endif %}

    {% if is_incremental() %}
    -- A successful append is atomic. An immutable, completed batch is skipped.
    AND NOT EXISTS (
        SELECT 1
        FROM {{ this }} previous
        WHERE previous.payment_batch_id = b.payment_batch_id
    )
    {% endif %}

),

calendar AS (

    SELECT date_key, calendar_date
    FROM {{ ref('dim_date') }}

),

installments AS (

    SELECT
        i.order_key,
        i.installment_number,
        i.payment_batch_id,
        b.source_batch_number,
        b.cutoff_date,
        b.cutoff_end_exclusive,
        i.store_key,
        i.currency_code,
        DATE_TRUNC('month', od.calendar_date)::DATE AS order_month,
        dd.calendar_date AS due_date,
        i.expected_amount_local,
        i.discount_amount_local,
        i.payable_amount_local,
        i.exchange_rate_usd_to_local_order AS order_fx

    FROM {{ ref('fct_payment_installments') }} i
    INNER JOIN selected_batches b
        ON i.payment_batch_id = b.payment_batch_id
    INNER JOIN calendar od
        ON i.order_date_key = od.date_key
    INNER JOIN calendar dd
        ON i.due_date_key = dd.date_key

    WHERE od.calendar_date <= b.cutoff_date

),

event_rows AS (

    -- The installment exists from the order date, even if not yet due.
    SELECT
        payment_batch_id,
        order_key,
        installment_number,
        order_month AS event_month,
        0::NUMERIC AS payment_delta
    FROM installments

    UNION ALL

    -- Net cash movements: receipts positive, refunds negative.
    SELECT
        p.payment_batch_id,
        p.order_key,
        p.installment_number,
        DATE_TRUNC('month', d.calendar_date)::DATE AS event_month,
        p.payment_amount_local AS payment_delta

    FROM {{ ref('fct_payments') }} p
    INNER JOIN selected_batches b
        ON p.payment_batch_id = b.payment_batch_id
    INNER JOIN calendar d
        ON p.payment_date_key = d.date_key

    WHERE d.calendar_date <= b.cutoff_date

),

monthly_events AS (

    SELECT
        payment_batch_id,
        order_key,
        installment_number,
        event_month,
        SUM(payment_delta) AS payment_delta

    FROM event_rows
    GROUP BY 1, 2, 3, 4

),

event_intervals AS (

    SELECT
        payment_batch_id,
        order_key,
        installment_number,
        event_month AS start_month,

        LEAD(event_month) OVER (
            PARTITION BY payment_batch_id, order_key, installment_number
            ORDER BY event_month
        ) AS next_month,

        SUM(payment_delta) OVER (
            PARTITION BY payment_batch_id, order_key, installment_number
            ORDER BY event_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS net_received_local

    FROM monthly_events

),

balances AS (

    SELECT
        i.*,
        e.start_month,
        LEAST(
            COALESCE(e.next_month, i.cutoff_end_exclusive),
            i.cutoff_end_exclusive
        ) AS stop_month,
        e.net_received_local,
        i.payable_amount_local - e.net_received_local AS balance_local

    FROM event_intervals e
    INNER JOIN installments i
        ON i.payment_batch_id = e.payment_batch_id
        AND i.order_key = e.order_key
        AND i.installment_number = e.installment_number

    WHERE e.start_month >= i.order_month
      AND e.start_month < i.cutoff_end_exclusive

),

segments AS (

    SELECT
        s.payment_batch_id,
        s.source_batch_number,
        s.cutoff_date,
        s.store_key,
        s.currency_code,

        CASE
            WHEN s.balance_local < 0 THEN 'overpaid'
            WHEN s.balance_local = 0 THEN 'paid'
            WHEN s.net_received_local > 0 THEN 'partially_paid'
            ELSE 'unpaid'
        END AS settlement_status,

        a.aging_bucket,
        a.aging_bucket_order,

        GREATEST(s.start_month, a.valid_from) AS segment_start,
        LEAST(s.stop_month, a.valid_until) AS segment_stop,

        1::BIGINT AS installment_count,
        (s.balance_local > 0)::INTEGER AS outstanding_installment_count,
        (s.balance_local > 0 AND a.aging_bucket_order >= 3)::INTEGER
            AS overdue_installment_count,

        s.expected_amount_local,
        s.discount_amount_local,
        s.payable_amount_local,
        s.net_received_local AS net_received_amount_local,
        GREATEST(s.balance_local, 0) AS outstanding_amount_local,
        GREATEST(-s.balance_local, 0) AS overpayment_amount_local,
        CASE WHEN a.aging_bucket_order >= 3
            THEN GREATEST(s.balance_local, 0)
            ELSE 0
        END AS overdue_amount_local,

        (s.expected_amount_local / NULLIF(s.order_fx, 0))::NUMERIC(38,16)
            AS expected_amount_usd_order,
        (s.discount_amount_local / NULLIF(s.order_fx, 0))::NUMERIC(38,16)
            AS discount_amount_usd_order,
        (s.payable_amount_local / NULLIF(s.order_fx, 0))::NUMERIC(38,16)
            AS payable_amount_usd_order,
        (s.net_received_local / NULLIF(s.order_fx, 0))::NUMERIC(38,16)
            AS net_received_amount_usd_order

    FROM balances s

    -- Bucket thresholds are mapped to the first month whose month-end
    -- reaches that threshold. Empty month intervals are discarded.
    CROSS JOIN LATERAL (
        VALUES
            ('settled', 0, s.start_month, s.stop_month),
            ('not_due', 1, s.start_month,
                DATE_TRUNC('month', s.due_date)::DATE),
            ('due_today', 2, DATE_TRUNC('month', s.due_date)::DATE,
                DATE_TRUNC('month', s.due_date + 1)::DATE),
            ('01-30', 3, DATE_TRUNC('month', s.due_date + 1)::DATE,
                DATE_TRUNC('month', s.due_date + 31)::DATE),
            ('31-60', 4, DATE_TRUNC('month', s.due_date + 31)::DATE,
                DATE_TRUNC('month', s.due_date + 61)::DATE),
            ('61-90', 5, DATE_TRUNC('month', s.due_date + 61)::DATE,
                DATE_TRUNC('month', s.due_date + 91)::DATE),
            ('91+', 6, DATE_TRUNC('month', s.due_date + 91)::DATE,
                s.stop_month)
    ) a(aging_bucket, aging_bucket_order, valid_from, valid_until)

    WHERE (
        (s.balance_local <= 0 AND a.aging_bucket_order = 0)
        OR (s.balance_local > 0 AND a.aging_bucket_order > 0)
    )
    AND GREATEST(s.start_month, a.valid_from)
        < LEAST(s.stop_month, a.valid_until)

),

deltas AS (

    SELECT
        {% for dim in dimensions %}
        s.{{ dim }},
        {% endfor %}
        edge.delta_month,
        {% for metric in metrics %}
        SUM(s.{{ metric }} * edge.sign) AS {{ metric }}{% if not loop.last %},{% endif %}
        {% endfor %}

    FROM segments s

    CROSS JOIN LATERAL (
        VALUES (s.segment_start, 1), (s.segment_stop, -1)
    ) edge(delta_month, sign)

    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9

),

population AS (

    SELECT
        {{ dimensions | join(', ') }},
        MIN(delta_month) AS first_month
    FROM deltas
    GROUP BY {{ dimensions | join(', ') }}

),

months AS (

    SELECT
        calendar_date AS snapshot_date,
        DATE_TRUNC('month', calendar_date)::DATE AS snapshot_month

    FROM calendar

    WHERE calendar_date = (
        DATE_TRUNC('month', calendar_date)
        + INTERVAL '1 month' - INTERVAL '1 day'
    )::DATE

),

month_grid AS (

    -- Only aggregated keys are crossed with months, not the installments.
    SELECT
        {% for dim in dimensions %}
        p.{{ dim }},
        {% endfor %}
        m.snapshot_date,
        m.snapshot_month

    FROM population p
    INNER JOIN months m
        ON m.snapshot_month >= p.first_month
        AND m.snapshot_date <= p.cutoff_date

),

running AS (

    SELECT
        {% for dim in dimensions %}
        g.{{ dim }},
        {% endfor %}
        g.snapshot_date,

        {% for metric in metrics %}
        SUM(COALESCE(d.{{ metric }}, 0)) OVER cumulative AS {{ metric }}{% if not loop.last %},{% endif %}
        {% endfor %}

    FROM month_grid g
    LEFT JOIN deltas d
        ON d.delta_month = g.snapshot_month
        {% for dim in dimensions %}
        AND d.{{ dim }} = g.{{ dim }}
        {% endfor %}

    WINDOW cumulative AS (
        PARTITION BY
        {% for dim in dimensions %}
            g.{{ dim }}{% if not loop.last %},{% endif %}
        {% endfor %}
        ORDER BY g.snapshot_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )

)

SELECT
    {{ dimensions | join(', ') }},
    snapshot_date,

    {% for metric in metrics %}
    {{ metric }}::{% if metric.endswith('_count') %}BIGINT{% elif metric.endswith('_local') %}NUMERIC(38,2){% else %}NUMERIC(38,16){% endif %} AS {{ metric }}{% if not loop.last %},{% endif %}
    {% endfor %}

FROM running
WHERE installment_count > 0
