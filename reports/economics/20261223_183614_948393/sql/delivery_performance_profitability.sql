SELECT
        
        period,

        CASE
            WHEN delivered_minutes <= 10 THEN '01 Within 10'
            WHEN delivered_minutes <= 15 THEN '02 11-15'
            WHEN delivered_minutes <= 20 THEN '03 16-20'
            ELSE '04 Above 20'
        END AS delivery_band
    ,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        AVG(gmv) AS aov,

        SUM(discount) AS discount,
        AVG(discount) AS discount_per_order,

        SUM(delivery_fee) AS delivery_fee,
        AVG(delivery_fee) AS fee_per_order,

        SUM(merchandise_margin) AS merchandise_margin,

        SUM(net_revenue) AS net_revenue,
        AVG(net_revenue) AS revenue_per_order,

        SUM(rider_cost) AS rider_cost,
        AVG(rider_cost) AS rider_cost_per_order,

        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution) AS variable_contribution,

        AVG(variable_contribution) AS variable_cm_per_order,

        SUM(allocated_fixed_cost) AS allocated_fixed_cost,

        SUM(final_contribution) AS final_contribution,

        AVG(final_contribution) AS contribution_per_order,

        AVG(delivered_minutes) AS avg_delivery_minutes,

        100.0 * AVG(
            CASE
                WHEN delivered_minutes <= 15 THEN 1
                ELSE 0
            END
        ) AS within_15_minutes_pct

    FROM final_order_economics

    WHERE TRUE

    GROUP BY ALL;
