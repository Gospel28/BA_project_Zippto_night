WITH orders AS (

    SELECT

        customer_id,

        CAST(created_at_ist AS DATE) AS order_date,

        EXTRACT(HOUR FROM created_at_ist) AS order_hour

    FROM core.delivered_orders

)

SELECT

    CASE

        WHEN order_date < DATE '2026-09-28'
            THEN 'pre_launch'

        WHEN order_date < DATE '2026-11-23'
            THEN 'experiment'

        ELSE 'outside_experiment'

    END AS analysis_period,

    MIN(order_date) AS first_date,

    MAX(order_date) AS last_date,

    COUNT(DISTINCT order_date) AS observed_days,

    COUNT(*) AS delivered_orders,

    COUNT(DISTINCT customer_id) AS purchasing_customers,

    COUNT(*) FILTER (
        WHERE order_hour < 4
    ) AS night_orders,

    COUNT(*) FILTER (
        WHERE order_hour >= 4
    ) AS daytime_orders

FROM orders

GROUP BY analysis_period

ORDER BY first_date
