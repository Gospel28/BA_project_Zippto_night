SELECT

    experiment_group,

    COUNT(*) AS assignment_rows,

    COUNT(DISTINCT customer_id) AS unique_customers,

    COUNT(*) - COUNT(DISTINCT customer_id)
        AS duplicate_or_null_assignments,

    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS missing_customer_ids,

    COUNT(*) FILTER (
        WHERE assigned_at IS NULL
    ) AS missing_assignment_times,

    MIN(assigned_at) AS first_assignment,

    MAX(assigned_at) AS last_assignment,

    COUNT(DISTINCT assigned_at)
        AS distinct_assignment_times

FROM core.experiment_assignment

GROUP BY experiment_group

ORDER BY experiment_group
