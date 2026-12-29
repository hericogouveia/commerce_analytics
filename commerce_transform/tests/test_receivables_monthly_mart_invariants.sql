SELECT snapshot_date, cutoff_date, store_key, currency_code, settlement_status, aging_bucket
FROM {{ ref('mart_receivables_monthly_snapshot') }}
WHERE snapshot_date > cutoff_date
    OR snapshot_date <> (DATE_TRUNC('month', snapshot_date) + INTERVAL '1 month' - INTERVAL '1 day')::DATE
    OR cutoff_date <> (DATE_TRUNC('month', cutoff_date) + INTERVAL '1 month' - INTERVAL '1 day')::DATE
    OR exchange_rate_usd_to_local_as_of <= 0
    OR installment_count <= 0
    OR outstanding_installment_count < 0
    OR overdue_installment_count < 0
    OR overdue_installment_count > outstanding_installment_count
    OR outstanding_installment_count > installment_count
    OR outstanding_amount_local < 0
    OR overdue_amount_local < 0
    OR overpayment_amount_local < 0
    OR overdue_amount_local > outstanding_amount_local
    OR payable_amount_local <> expected_amount_local - discount_amount_local
    OR balance_amount_local <> payable_amount_local - net_received_amount_local
    OR balance_amount_local <> outstanding_amount_local - overpayment_amount_local
    OR ABS(outstanding_amount_usd_as_of * exchange_rate_usd_to_local_as_of - outstanding_amount_local) > 0.01
    OR ABS(overdue_amount_usd_as_of * exchange_rate_usd_to_local_as_of - overdue_amount_local) > 0.01
    OR ABS(overpayment_amount_usd_as_of * exchange_rate_usd_to_local_as_of - overpayment_amount_local) > 0.01
    OR ABS(balance_amount_usd_as_of - outstanding_amount_usd_as_of + overpayment_amount_usd_as_of) > 0.01
    OR ABS(expected_amount_usd_order - discount_amount_usd_order - payable_amount_usd_order) > 0.01
