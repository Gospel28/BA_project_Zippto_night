WITH period_financials AS (

    SELECT
        'Day' AS period,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution)
            AS variable_contribution,

        0::DECIMAL(18,2) AS fixed_cost

    FROM order_economics

    WHERE period = 'Day'

    UNION ALL

    SELECT
        'Night' AS period,

        SUM(orders) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution)
            AS variable_contribution,

        SUM(fixed_cost) AS fixed_cost

    FROM store_night_economics
)

SELECT
    *,

    variable_contribution - fixed_cost
        AS final_contribution,

    variable_contribution / NULLIF(orders, 0)
        AS variable_cm_per_order,

    fixed_cost / NULLIF(orders, 0)
        AS fixed_cost_per_order,

    (variable_contribution - fixed_cost)
        / NULLIF(orders, 0)
        AS contribution_margin_per_order

FROM period_financials

ORDER BY period;
