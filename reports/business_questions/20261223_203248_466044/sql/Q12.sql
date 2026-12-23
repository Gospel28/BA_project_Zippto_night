SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


, assigned_users AS (
    SELECT
        customer_id,
        experiment_group,
        assigned_at
    FROM core.experiment_assignment
),

night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM delivered
    WHERE period = 'Night'
    GROUP BY customer_id
),

customer_summary AS (
    SELECT
        a.customer_id,
        a.experiment_group,
        COALESCE(n.night_order_count, 0)
            AS night_order_count

    FROM assigned_users a

    LEFT JOIN night_orders n
        ON a.customer_id = n.customer_id
),

group_summary AS (
    SELECT
        experiment_group,

        COUNT(*) AS assigned_users,

        COUNT(*) FILTER (
            WHERE night_order_count > 0
        ) AS purchasing_users,

        COUNT(*) FILTER (
            WHERE night_order_count = 0
        ) AS zero_order_users,

        SUM(night_order_count) AS total_night_orders,

        SUM(night_order_count)
            / NULLIF(COUNT(*), 0)
            AS night_orders_per_assigned_user

    FROM customer_summary

    GROUP BY experiment_group
),

control_baseline AS (
    SELECT
        night_orders_per_assigned_user
            AS control_mean
    FROM group_summary
    WHERE experiment_group = 'control'
)

SELECT
    g.experiment_group,
    g.assigned_users,
    g.purchasing_users,
    g.zero_order_users,
    g.total_night_orders,
    g.night_orders_per_assigned_user,

    CASE
        WHEN g.experiment_group = 'free_delivery'
        THEN 100.0 * (
            g.night_orders_per_assigned_user
            - c.control_mean
        ) / NULLIF(c.control_mean, 0)

        ELSE 0.0
    END AS lift_vs_control_pct

FROM group_summary g

CROSS JOIN control_baseline c

ORDER BY g.experiment_group;
