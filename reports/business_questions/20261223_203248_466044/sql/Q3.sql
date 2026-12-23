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
    COUNT(*) AS total_orders,

    COUNT(*) FILTER (
        WHERE period = 'Night'
    ) AS night_orders,

    COUNT(*) FILTER (
        WHERE period = 'Day'
    ) AS day_orders,

    100.0 * COUNT(*) FILTER (
        WHERE period = 'Night'
    ) / NULLIF(COUNT(*), 0) AS night_share_pct

FROM delivered;
