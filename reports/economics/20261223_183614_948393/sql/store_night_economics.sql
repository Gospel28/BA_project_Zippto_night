CREATE OR REPLACE TEMP VIEW store_night_economics AS
    
WITH night_orders AS (

    SELECT
        store_id,
        order_date,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(merchandise_margin) AS merchandise_margin,
        SUM(net_revenue) AS net_revenue,

        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(variable_cost) AS variable_cost,

        SUM(variable_contribution)
            AS variable_contribution

    FROM order_economics

    WHERE period = 'Night'

    GROUP BY store_id, order_date
),

store_grid AS (

    SELECT
        g.store_id,

        CAST(g.night_date AS DATE) AS night_date,

        s.city_standardised,

        COALESCE(n.orders, 0) AS orders,
        COALESCE(n.gmv, 0) AS gmv,
        COALESCE(n.discount, 0) AS discount,
        COALESCE(n.delivery_fee, 0) AS delivery_fee,

        COALESCE(n.merchandise_margin, 0)
            AS merchandise_margin,

        COALESCE(n.net_revenue, 0) AS net_revenue,

        COALESCE(n.rider_cost, 0) AS rider_cost,
        COALESCE(n.packaging_cost, 0) AS packaging_cost,
        COALESCE(n.variable_cost, 0) AS variable_cost,

        COALESCE(n.variable_contribution, 0)
            AS variable_contribution,

        2300.0::DECIMAL(12,2) AS fixed_cost

    FROM core.store_night_grid g

    JOIN core.stores s
        ON g.store_id = s.store_id

    LEFT JOIN night_orders n
        ON g.store_id = n.store_id
        AND CAST(g.night_date AS DATE) = n.order_date

    WHERE CAST(g.night_date AS DATE) >= DATE '2026-09-28'
)

SELECT
    *,

    variable_contribution - fixed_cost
        AS final_contribution,

    fixed_cost / NULLIF(orders, 0)
        AS fixed_cost_per_order,

    (variable_contribution - fixed_cost)
        / NULLIF(orders, 0)
        AS contribution_per_order,

    variable_contribution / NULLIF(fixed_cost, 0)
        AS fixed_cost_coverage

FROM store_grid;
