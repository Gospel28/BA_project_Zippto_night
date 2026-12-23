SELECT

    COUNT(*) AS assignment_rows,

    COUNT(DISTINCT a.customer_id)
        AS distinct_assigned_customers,

    COUNT(DISTINCT a.experiment_group)
        AS experimental_groups,

    COUNT(*) FILTER (
        WHERE c.customer_id IS NULL
    ) AS missing_customer_records,

    COUNT(*) FILTER (
        WHERE c.city_standardised IS NULL
    ) AS missing_customer_city,

    COUNT(*) FILTER (
        WHERE a.experiment_group IS NULL
    ) AS missing_group,

    COUNT(*) FILTER (
        WHERE a.assigned_at IS NULL
    ) AS missing_assigned_at

FROM core.experiment_assignment a

LEFT JOIN core.customers c
    ON a.customer_id = c.customer_id
