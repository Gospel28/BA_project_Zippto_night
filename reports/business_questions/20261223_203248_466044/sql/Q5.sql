SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


SELECT
    period,
    COUNT(*) AS orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) AS on_time_orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes > promised_minutes
    ) AS late_orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes IS NULL
           OR promised_minutes IS NULL
    ) AS missing_delivery_metrics,

    100.0 * COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) / NULLIF(COUNT(*), 0) AS on_time_pct

FROM delivered

GROUP BY period
ORDER BY period;
