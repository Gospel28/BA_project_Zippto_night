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


, customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT CAST(created_at_ist AS DATE))
            AS distinct_nights
    FROM delivered
    WHERE period = 'Night'
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS night_customers,

    SUM(night_orders) AS total_night_orders,

    COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) AS repeat_customers,

    COUNT(*) FILTER (
        WHERE night_orders = 1
    ) AS single_order_customers,

    COUNT(*) FILTER (
        WHERE distinct_nights >= 2
    ) AS multiple_night_customers,

    100.0 * COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) / NULLIF(COUNT(*), 0) AS night_repeat_rate_pct

FROM customer_orders;
