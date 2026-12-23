CREATE OR REPLACE TEMP VIEW store_operational_finance AS
    
WITH operations AS (

    SELECT

        store_id,
        order_date,

        COUNT(DISTINCT rider_id) AS active_riders,

        AVG(delivered_minutes) AS average_delivery_time,

        QUANTILE_CONT(delivered_minutes, 0.95)
            AS p95_delivery_time,

        100.0 * AVG(
            CASE
                WHEN delivered_minutes <= 15 THEN 1
                ELSE 0
            END
        ) AS within_15_minutes_pct,

        COUNT(*) FILTER (
            WHERE order_hour < 2
        ) AS early_night_orders,

        COUNT(*) FILTER (
            WHERE order_hour >= 2
        ) AS late_night_orders,

        COUNT(*) FILTER (
            WHERE discount > 0
        ) AS discounted_orders,

        COUNT(*) FILTER (
            WHERE delivery_fee = 0
        ) AS free_delivery_orders

    FROM order_economics

    WHERE period = 'Night'

    GROUP BY store_id, order_date
)

SELECT

    s.*,

    COALESCE(o.active_riders, 0) AS active_riders,

    s.orders / NULLIF(o.active_riders, 0)
        AS orders_per_active_rider,

    o.average_delivery_time,
    o.p95_delivery_time,
    o.within_15_minutes_pct,

    COALESCE(o.early_night_orders, 0)
        AS early_night_orders,

    COALESCE(o.late_night_orders, 0)
        AS late_night_orders,

    s.gmv / NULLIF(s.orders, 0) AS aov,

    s.discount / NULLIF(s.orders, 0)
        AS discount_per_order,

    s.delivery_fee / NULLIF(s.orders, 0)
        AS fee_per_order,

    100.0 * o.discounted_orders / NULLIF(s.orders, 0)
        AS discount_usage_pct,

    100.0 * o.free_delivery_orders / NULLIF(s.orders, 0)
        AS free_delivery_pct

FROM store_night_economics s

LEFT JOIN operations o
    ON s.store_id = o.store_id
    AND s.night_date = o.order_date;
