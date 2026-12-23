CREATE OR REPLACE TEMP VIEW experiment_customer_base AS

WITH assignments AS (

    SELECT

        a.customer_id,

        a.experiment_group AS original_group,

        REGEXP_REPLACE(
            LOWER(TRIM(a.experiment_group)),
            '[^a-z0-9]+',
            '_',
            'g'
        ) AS experiment_group,

        a.assigned_at,

        c.city_standardised AS city,

        c.signup_date

    FROM core.experiment_assignment a

    LEFT JOIN core.customers c
        ON a.customer_id = c.customer_id

),

orders AS (

    SELECT

        customer_id,

        order_id,

        CAST(created_at_ist AS DATE) AS order_date,

        EXTRACT(HOUR FROM created_at_ist) AS order_hour,

        gmv,

        discount,

        delivery_fee

    FROM core.delivered_orders

    WHERE created_at_ist < TIMESTAMPTZ
        '2026-11-23 00:00:00+05:30'

),

order_flags AS (

    SELECT

        *,

        order_date < DATE '2026-09-28'
            AS is_pre,

        order_date >= DATE '2026-09-28'
            AS is_post,

        order_hour < 4 AS is_night

    FROM orders

),

customer_orders AS (

    SELECT

        customer_id,

        -- Pre-launch purchasing behaviour

        COUNT(*) FILTER (
            WHERE is_pre
        ) AS pre_orders,

        SUM(gmv) FILTER (
            WHERE is_pre
        ) AS pre_gmv,

        SUM(gmv - discount + delivery_fee) FILTER (
            WHERE is_pre
        ) AS pre_checkout_value,

        COUNT(*) FILTER (
            WHERE is_pre AND NOT is_night
        ) AS pre_day_orders,

        SUM(gmv) FILTER (
            WHERE is_pre AND NOT is_night
        ) AS pre_day_gmv,

        -- Post-launch night purchasing

        COUNT(*) FILTER (
            WHERE is_post AND is_night
        ) AS night_orders,

        SUM(gmv) FILTER (
            WHERE is_post AND is_night
        ) AS night_gmv,

        SUM(discount) FILTER (
            WHERE is_post AND is_night
        ) AS night_discount,

        SUM(delivery_fee) FILTER (
            WHERE is_post AND is_night
        ) AS night_delivery_fee,

        COUNT(*) FILTER (
            WHERE is_post
              AND is_night
              AND delivery_fee = 0
        ) AS zero_fee_night_orders,

        COUNT(*) FILTER (
            WHERE is_post
              AND is_night
              AND delivery_fee > 0
        ) AS positive_fee_night_orders,

        COUNT(*) FILTER (
            WHERE is_post
              AND is_night
              AND delivery_fee IS NULL
        ) AS missing_fee_night_orders,

        -- Post-launch daytime purchasing

        COUNT(*) FILTER (
            WHERE is_post AND NOT is_night
        ) AS day_orders,

        SUM(gmv) FILTER (
            WHERE is_post AND NOT is_night
        ) AS day_gmv,

        SUM(discount) FILTER (
            WHERE is_post AND NOT is_night
        ) AS day_discount,

        SUM(delivery_fee) FILTER (
            WHERE is_post AND NOT is_night
        ) AS day_delivery_fee,

        -- Overall post-launch purchasing

        COUNT(*) FILTER (
            WHERE is_post
        ) AS total_orders,

        SUM(gmv) FILTER (
            WHERE is_post
        ) AS total_gmv

    FROM order_flags

    GROUP BY customer_id

),

customer_metrics AS (

    SELECT

        a.*,

        COALESCE(o.pre_orders, 0) AS pre_orders,

        COALESCE(o.pre_gmv, 0) AS pre_gmv,

        COALESCE(o.pre_checkout_value, 0)
            AS pre_checkout_value,

        COALESCE(o.pre_day_orders, 0) AS pre_day_orders,

        COALESCE(o.pre_day_gmv, 0) AS pre_day_gmv,

        COALESCE(o.night_orders, 0) AS night_orders,

        COALESCE(o.night_gmv, 0) AS night_gmv,

        COALESCE(o.night_discount, 0) AS night_discount,

        COALESCE(o.night_delivery_fee, 0)
            AS night_delivery_fee,

        COALESCE(o.zero_fee_night_orders, 0)
            AS zero_fee_night_orders,

        COALESCE(o.positive_fee_night_orders, 0)
            AS positive_fee_night_orders,

        COALESCE(o.missing_fee_night_orders, 0)
            AS missing_fee_night_orders,

        COALESCE(o.day_orders, 0) AS day_orders,

        COALESCE(o.day_gmv, 0) AS day_gmv,

        COALESCE(o.day_discount, 0) AS day_discount,

        COALESCE(o.day_delivery_fee, 0)
            AS day_delivery_fee,

        COALESCE(o.total_orders, 0) AS total_orders,

        COALESCE(o.total_gmv, 0) AS total_gmv

    FROM assignments a

    LEFT JOIN customer_orders o
        ON a.customer_id = o.customer_id

)

SELECT

    *,

    CAST(pre_orders > 0 AS INTEGER)
        AS pre_buyer,

    CAST(night_orders > 0 AS INTEGER)
        AS night_buyer,

    CAST(night_orders >= 2 AS INTEGER)
        AS night_repeat_buyer,

    CAST(day_orders > 0 AS INTEGER)
        AS day_buyer,

    CAST(total_orders > 0 AS INTEGER)
        AS post_buyer

FROM customer_metrics
