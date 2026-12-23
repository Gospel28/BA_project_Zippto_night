CREATE OR REPLACE TEMP VIEW experiment_weekly_panel AS

WITH experiment_weeks AS (

    SELECT

        CAST(i AS INTEGER) AS week_number,

        DATE '2026-09-28'
            + CAST((i - 1) * 7 AS INTEGER)
            AS week_start,

        DATE '2026-09-28'
            + CAST(i * 7 - 1 AS INTEGER)
            AS week_end

    FROM range(1, 9) AS t(i)

),

customer_weeks AS (

    SELECT

        c.customer_id,

        c.experiment_group,

        c.city,

        w.week_number,

        w.week_start,

        w.week_end

    FROM experiment_customer_base c

    CROSS JOIN experiment_weeks w

),

weekly_orders AS (

    SELECT

        customer_id,

        CAST(
            FLOOR(
                date_diff(
                    'day',
                    DATE '2026-09-28',
                    order_date
                ) / 7
            ) + 1
            AS INTEGER
        ) AS week_number,

        COUNT(*) AS night_orders,

        SUM(gmv) AS night_gmv,

        SUM(delivery_fee) AS night_delivery_fee,

        SUM(net_revenue) AS night_net_revenue,

        SUM(rider_cost) AS night_rider_cost,

        SUM(packaging_cost) AS night_packaging_cost,

        SUM(variable_contribution)
            AS night_variable_contribution

    FROM order_economics

    WHERE order_date >= DATE '2026-09-28'

      AND order_date < DATE '2026-11-23'

      AND order_hour < 4

    GROUP BY customer_id, week_number

)

SELECT

    cw.*,

    COALESCE(o.night_orders, 0) AS night_orders,

    CAST(
        COALESCE(o.night_orders, 0) > 0
        AS INTEGER
    ) AS night_buyer,

    COALESCE(o.night_gmv, 0)
        AS night_gmv,

    COALESCE(o.night_delivery_fee, 0)
        AS night_delivery_fee,

    COALESCE(o.night_net_revenue, 0)
        AS night_net_revenue,

    COALESCE(o.night_rider_cost, 0)
        AS night_rider_cost,

    COALESCE(o.night_packaging_cost, 0)
        AS night_packaging_cost,

    COALESCE(o.night_variable_contribution, 0)
        AS night_variable_contribution

FROM customer_weeks cw

LEFT JOIN weekly_orders o

    ON cw.customer_id = o.customer_id

    AND cw.week_number = o.week_number
