SELECT *
FROM {{ ref('int_receivables_monthly_by_batch') }}
WHERE installment_count <= 0
   OR outstanding_installment_count < 0
   OR overdue_installment_count < 0
   OR outstanding_installment_count > installment_count
   OR overdue_installment_count > outstanding_installment_count
   OR outstanding_amount_local < 0
   OR overdue_amount_local < 0
   OR overpayment_amount_local < 0
   OR overdue_amount_local > outstanding_amount_local
   OR expected_amount_local - discount_amount_local <> payable_amount_local
   OR payable_amount_local - net_received_amount_local
        <> outstanding_amount_local - overpayment_amount_local
   OR snapshot_date > cutoff_date
   OR snapshot_date <> (
       DATE_TRUNC('month', snapshot_date) + INTERVAL '1 month' - INTERVAL '1 day'
   )::DATE
   OR cutoff_date <> (
       DATE_TRUNC('month', cutoff_date) + INTERVAL '1 month' - INTERVAL '1 day'
   )::DATE
   OR aging_bucket_order IS DISTINCT FROM
      CASE aging_bucket
          WHEN 'settled' THEN 0 WHEN 'not_due' THEN 1
          WHEN 'due_today' THEN 2 WHEN '01-30' THEN 3
          WHEN '31-60' THEN 4 WHEN '61-90' THEN 5 WHEN '91+' THEN 6
      END
   OR (aging_bucket = 'settled' AND
       (outstanding_amount_local <> 0 OR outstanding_installment_count <> 0))
   OR (aging_bucket <> 'settled' AND outstanding_installment_count <> installment_count)
   OR (aging_bucket_order < 3 AND
       (overdue_amount_local <> 0 OR overdue_installment_count <> 0))
   OR (aging_bucket_order >= 3 AND
       (overdue_amount_local <> outstanding_amount_local
        OR overdue_installment_count <> outstanding_installment_count))
