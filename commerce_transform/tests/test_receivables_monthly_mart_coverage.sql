-- The current V2 simulation has one cutoff. Validate all completed
-- month-ends between the first available financial snapshot and the cutoff.
WITH summary AS (
    SELECT COUNT(DISTINCT cutoff_date) AS cutoffs,
        MIN(snapshot_date) AS first_snapshot,
        MAX(snapshot_date) AS last_snapshot,
        MAX(cutoff_date) AS cutoff_date,
        COUNT(DISTINCT snapshot_date) AS snapshots
    FROM {{ ref('mart_receivables_monthly_snapshot') }}
),
expected AS (
    SELECT COUNT(*) AS expected_snapshots
    FROM {{ ref('dim_date') }} d
    CROSS JOIN summary s
    WHERE d.calendar_date BETWEEN s.first_snapshot AND s.cutoff_date
      AND d.calendar_date = (DATE_TRUNC('month', d.calendar_date) + INTERVAL '1 month' - INTERVAL '1 day')::DATE
)
SELECT *
FROM summary CROSS JOIN expected
WHERE cutoffs <> 1
    OR first_snapshot IS NULL
    OR last_snapshot IS DISTINCT FROM cutoff_date
    OR snapshots <> expected_snapshots
