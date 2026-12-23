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
