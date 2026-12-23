WITH source_data AS (

    SELECT
        COUNT(*) AS orders,

        COUNT(*) FILTER (
            WHERE EXTRACT(HOUR FROM o.created_at_ist) < 4
        ) AS night_orders,

        SUM(o.gmv) AS gmv,

        SUM(o.discount) AS discount,

        SUM(o.delivery_fee) AS delivery_fee,

        SUM(r.rider_cost_per_order) AS rider_cost,

        COUNT(*) * 7.0 AS packaging_cost,

        0.22 * (SUM(o.gmv) - SUM(o.discount))
            + SUM(o.delivery_fee) AS revenue

    FROM core.delivered_orders o

    LEFT JOIN core.cost_rider_by_hour r
        ON EXTRACT(HOUR FROM o.created_at_ist) = r.hour

    WHERE o.created_at_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
),

model AS (

    SELECT
        COUNT(*) AS orders,
        COUNT(DISTINCT order_id) AS unique_orders,

        COUNT(*) FILTER (
            WHERE rider_cost IS NULL
        ) AS missing_rider_cost,

        COUNT(*) FILTER (
            WHERE period = 'Night'
            AND allocated_fixed_cost IS NULL
        ) AS unmatched_night_orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(net_revenue) AS revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution) AS variable_cm,

        SUM(variable_contribution) FILTER (
            WHERE period = 'Day'
        ) AS day_cm

    FROM final_order_economics
),

grid AS (

    SELECT
        COUNT(*) AS store_nights,

        COUNT(DISTINCT (
            store_id,
            CAST(night_date AS DATE)
        )) AS unique_store_nights,

        COUNT(*) * 2300.0 AS fixed_cost

    FROM core.store_night_grid

    WHERE CAST(night_date AS DATE) >= DATE '2026-09-28'
),

night_model AS (

    SELECT
        COUNT(*) AS store_nights,
        SUM(orders) AS orders,
        SUM(fixed_cost) AS fixed_cost,
        SUM(final_contribution) AS final_cm

    FROM store_night_economics
)

SELECT

    m.orders - s.orders AS order_difference,

    m.orders - m.unique_orders AS duplicate_orders,

    m.missing_rider_cost,

    m.unmatched_night_orders,

    n.orders - s.night_orders AS night_order_difference,

    m.gmv - s.gmv AS gmv_difference,

    m.discount - s.discount AS discount_difference,

    m.delivery_fee - s.delivery_fee AS fee_difference,

    m.revenue - s.revenue AS revenue_difference,

    m.rider_cost - s.rider_cost AS rider_difference,

    m.packaging_cost - s.packaging_cost
        AS packaging_difference,

    m.variable_cm -
        (s.revenue - s.rider_cost - s.packaging_cost)
        AS variable_cm_difference,

    n.store_nights - g.store_nights
        AS grid_difference,

    g.store_nights - g.unique_store_nights
        AS duplicate_store_nights,

    n.fixed_cost - g.fixed_cost
        AS fixed_cost_difference,

    (m.day_cm + n.final_cm) -
        (
            s.revenue
            - s.rider_cost
            - s.packaging_cost
            - g.fixed_cost
        ) AS final_cm_difference

FROM source_data s
CROSS JOIN model m
CROSS JOIN grid g
CROSS JOIN night_model n;
