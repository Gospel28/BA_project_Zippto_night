CREATE OR REPLACE TEMP VIEW experiment_customer_finance AS

WITH customer_finance AS (

    SELECT

        customer_id,

        COUNT(*) AS financial_order_count,

        
            SUM(merchandise_margin) FILTER (
                WHERE order_hour < 4
            ) AS night_merchandise_margin
            ,

            SUM(net_revenue) FILTER (
                WHERE order_hour < 4
            ) AS night_net_revenue
            ,

            SUM(rider_cost) FILTER (
                WHERE order_hour < 4
            ) AS night_rider_cost
            ,

            SUM(packaging_cost) FILTER (
                WHERE order_hour < 4
            ) AS night_packaging_cost
            ,

            SUM(variable_cost) FILTER (
                WHERE order_hour < 4
            ) AS night_variable_cost
            ,

            SUM(variable_contribution) FILTER (
                WHERE order_hour < 4
            ) AS night_variable_contribution
            ,

            SUM(merchandise_margin) FILTER (
                WHERE order_hour >= 4
            ) AS day_merchandise_margin
            ,

            SUM(net_revenue) FILTER (
                WHERE order_hour >= 4
            ) AS day_net_revenue
            ,

            SUM(rider_cost) FILTER (
                WHERE order_hour >= 4
            ) AS day_rider_cost
            ,

            SUM(packaging_cost) FILTER (
                WHERE order_hour >= 4
            ) AS day_packaging_cost
            ,

            SUM(variable_cost) FILTER (
                WHERE order_hour >= 4
            ) AS day_variable_cost
            ,

            SUM(variable_contribution) FILTER (
                WHERE order_hour >= 4
            ) AS day_variable_contribution
            ,

            SUM(merchandise_margin) FILTER (
                WHERE TRUE
            ) AS total_merchandise_margin
            ,

            SUM(net_revenue) FILTER (
                WHERE TRUE
            ) AS total_net_revenue
            ,

            SUM(rider_cost) FILTER (
                WHERE TRUE
            ) AS total_rider_cost
            ,

            SUM(packaging_cost) FILTER (
                WHERE TRUE
            ) AS total_packaging_cost
            ,

            SUM(variable_cost) FILTER (
                WHERE TRUE
            ) AS total_variable_cost
            ,

            SUM(variable_contribution) FILTER (
                WHERE TRUE
            ) AS total_variable_contribution
            

    FROM order_economics

    WHERE order_date >= DATE '2026-09-28'

      AND order_date < DATE '2026-11-23'

    GROUP BY customer_id

)

SELECT

    b.*,

    COALESCE(
        f.financial_order_count, 0
    ) AS financial_order_count,

    COALESCE(f.night_merchandise_margin, 0) AS night_merchandise_margin,
COALESCE(f.night_net_revenue, 0) AS night_net_revenue,
COALESCE(f.night_rider_cost, 0) AS night_rider_cost,
COALESCE(f.night_packaging_cost, 0) AS night_packaging_cost,
COALESCE(f.night_variable_cost, 0) AS night_variable_cost,
COALESCE(f.night_variable_contribution, 0) AS night_variable_contribution,
COALESCE(f.day_merchandise_margin, 0) AS day_merchandise_margin,
COALESCE(f.day_net_revenue, 0) AS day_net_revenue,
COALESCE(f.day_rider_cost, 0) AS day_rider_cost,
COALESCE(f.day_packaging_cost, 0) AS day_packaging_cost,
COALESCE(f.day_variable_cost, 0) AS day_variable_cost,
COALESCE(f.day_variable_contribution, 0) AS day_variable_contribution,
COALESCE(f.total_merchandise_margin, 0) AS total_merchandise_margin,
COALESCE(f.total_net_revenue, 0) AS total_net_revenue,
COALESCE(f.total_rider_cost, 0) AS total_rider_cost,
COALESCE(f.total_packaging_cost, 0) AS total_packaging_cost,
COALESCE(f.total_variable_cost, 0) AS total_variable_cost,
COALESCE(f.total_variable_contribution, 0) AS total_variable_contribution

FROM experiment_customer_base b

LEFT JOIN customer_finance f

    ON b.customer_id = f.customer_id
