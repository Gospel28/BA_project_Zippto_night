SET TimeZone = 'Asia/Kolkata';

CREATE OR REPLACE TEMP VIEW order_economics AS
    
WITH order_base AS (

    SELECT
        o.order_id,
        o.customer_id,
        o.store_id,
        o.rider_id,
        o.city_standardised,
        o.created_at_ist,

        CAST(o.created_at_ist AS DATE) AS order_date,

        EXTRACT(
            HOUR FROM o.created_at_ist
        ) AS order_hour,

        CASE
            WHEN EXTRACT(HOUR FROM o.created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period,

        o.gmv,
        o.discount,
        o.delivery_fee,
        o.promo_code,
        o.delivered_minutes,
        o.promised_minutes,

        r.rider_cost_per_order AS rider_cost,

        7.0::DECIMAL(10,2) AS packaging_cost

    FROM core.delivered_orders o

    LEFT JOIN core.cost_rider_by_hour r
        ON EXTRACT(HOUR FROM o.created_at_ist) = r.hour

    WHERE o.created_at_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
),

financial_base AS (

    SELECT
        *,

        gmv - discount AS discounted_gmv,

        0.22 * (gmv - discount)
            AS merchandise_margin,

        0.22 * (gmv - discount) + delivery_fee
            AS net_revenue,

        rider_cost + packaging_cost
            AS variable_cost

    FROM order_base
)

SELECT
    *,
    net_revenue - variable_cost AS variable_contribution

FROM financial_base;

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

CREATE OR REPLACE TEMP VIEW final_order_economics AS
    
SELECT
    o.*,

    CASE
        WHEN o.period = 'Night'
        THEN s.orders
    END AS store_night_orders,

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost
        ELSE 0
    END AS allocation_numerator,

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost / NULLIF(s.orders, 0)
        ELSE 0
    END AS allocated_fixed_cost,

    o.variable_contribution -

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost / NULLIF(s.orders, 0)
        ELSE 0
    END AS final_contribution

FROM order_economics o

LEFT JOIN store_night_economics s
    ON o.store_id = s.store_id
    AND o.order_date = s.night_date
    AND o.period = 'Night';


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
