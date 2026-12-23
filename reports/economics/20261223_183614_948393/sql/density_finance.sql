SELECT

    CASE
        WHEN orders = 0 THEN '00 Zero'
        WHEN orders <= 10 THEN '01 1-10'
        WHEN orders <= 20 THEN '02 11-20'
        WHEN orders <= 30 THEN '03 21-30'
        WHEN orders <= 40 THEN '04 31-40'
        WHEN orders <= 50 THEN '05 41-50'
        WHEN orders <= 60 THEN '06 51-60'
        ELSE '07 Above 60'
    END AS density_band,

    COUNT(*) AS store_nights,

    SUM(orders) AS total_orders,

    AVG(orders) AS avg_orders,

    SUM(gmv) / NULLIF(SUM(orders), 0) AS aov,

    AVG(active_riders) AS avg_active_riders,

    AVG(average_delivery_time) AS avg_delivery_minutes,

    AVG(within_15_minutes_pct) AS avg_service_pct,

    SUM(variable_contribution)
        / NULLIF(SUM(orders), 0)
        AS variable_cm_per_order,

    SUM(fixed_cost)
        / NULLIF(SUM(orders), 0)
        AS fixed_cost_per_order,

    SUM(final_contribution)
        / NULLIF(SUM(orders), 0)
        AS contribution_per_order,

    AVG(final_contribution)
        AS contribution_per_store_night,

    100.0 * COUNT(*) FILTER (
        WHERE final_contribution > 0
    ) / COUNT(*) AS profitable_nights_pct

FROM store_operational_finance

GROUP BY density_band

ORDER BY density_band;
