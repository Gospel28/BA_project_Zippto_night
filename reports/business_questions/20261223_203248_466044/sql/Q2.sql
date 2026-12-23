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

, refunds AS (
    SELECT
        original_order_id,
        -SUM(gmv) AS refunded_gmv
    FROM core.refund_events
    GROUP BY original_order_id
),

order_refunds AS (
    SELECT
        d.*,
        COALESCE(r.refunded_gmv, 0) AS refunded_gmv
    FROM delivered d
    LEFT JOIN refunds r
        ON d.order_id = r.original_order_id
)


, city_summary AS (
    SELECT
        city_standardised,
        COUNT(*) AS delivered_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refunded_gmv) AS refunded_gmv,
        SUM(gmv) - SUM(refunded_gmv) AS net_gmv
    FROM order_refunds
    GROUP BY city_standardised
)

SELECT
    RANK() OVER (
        ORDER BY net_gmv DESC
    ) AS city_rank,
    city_standardised,
    delivered_orders,
    gross_gmv,
    refunded_gmv,
    net_gmv
FROM city_summary
ORDER BY city_rank, city_standardised;
