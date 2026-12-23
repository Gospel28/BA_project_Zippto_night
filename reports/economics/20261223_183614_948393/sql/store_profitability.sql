SELECT

    city_standardised,
    store_id,

    COUNT(*) AS eligible_nights,

    COUNT(*) FILTER (
        WHERE orders = 0
    ) AS zero_order_nights,

    COUNT(*) FILTER (
        WHERE final_contribution > 0
    ) AS profitable_nights,

    COUNT(*) FILTER (
        WHERE final_contribution < 0
    ) AS loss_making_nights,

    SUM(orders) AS orders,

    AVG(orders) AS orders_per_night,

    MIN(orders) AS minimum_orders,

    MEDIAN(orders) AS median_orders,

    MAX(orders) AS observed_max_orders,

    QUANTILE_CONT(orders, 0.95) AS p95_orders,

    SUM(gmv) AS gmv,

    SUM(gmv) / NULLIF(SUM(orders), 0) AS aov,

    SUM(discount) AS discount,

    SUM(delivery_fee) AS delivery_fee,

    SUM(net_revenue) AS net_revenue,

    SUM(rider_cost) AS rider_cost,

    SUM(packaging_cost) AS packaging_cost,

    SUM(variable_contribution) AS variable_contribution,

    SUM(fixed_cost) AS fixed_cost,

    SUM(final_contribution) AS final_contribution,

    SUM(variable_contribution)
        / NULLIF(SUM(orders), 0)
        AS variable_cm_per_order,

    SUM(fixed_cost)
        / NULLIF(SUM(orders), 0)
        AS fixed_cost_per_order,

    SUM(final_contribution)
        / NULLIF(SUM(orders), 0)
        AS contribution_per_order,

    SUM(final_contribution) / COUNT(*)
        AS contribution_per_night,

    100.0 * SUM(variable_contribution)
        / NULLIF(SUM(fixed_cost), 0)
        AS fixed_cost_coverage_pct,

    100.0 * COUNT(*) FILTER (
        WHERE final_contribution > 0
    ) / COUNT(*) AS profitable_nights_pct

FROM store_night_economics

GROUP BY city_standardised, store_id

ORDER BY final_contribution;
