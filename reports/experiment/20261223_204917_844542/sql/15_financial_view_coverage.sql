SELECT

    CASE

        WHEN order_hour < 4 THEN 'night'

        ELSE 'day'

    END AS analysis_period,

    COUNT(*) AS financial_rows,

    COUNT(DISTINCT order_id) AS unique_orders,

    COUNT(DISTINCT customer_id) AS unique_customers,

    SUM(gmv) AS gmv,

    SUM(discount) AS discount,

    SUM(delivery_fee) AS delivery_fee,

    SUM(merchandise_margin) AS merchandise_margin,

    SUM(net_revenue) AS net_revenue,

    SUM(rider_cost) AS rider_cost,

    SUM(packaging_cost) AS packaging_cost,

    SUM(variable_cost) AS variable_cost,

    SUM(variable_contribution) AS variable_contribution,

    COUNT(*) FILTER (
        WHERE variable_contribution IS NULL
           OR net_revenue IS NULL
           OR rider_cost IS NULL
           OR packaging_cost IS NULL
    ) AS missing_financial_values

FROM order_economics

WHERE order_date >= DATE '2026-09-28'

  AND order_date < DATE '2026-11-23'

GROUP BY 1

ORDER BY 1
