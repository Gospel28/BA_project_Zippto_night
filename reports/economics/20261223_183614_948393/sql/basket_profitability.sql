SELECT
        
        period,
        CASE
            WHEN gmv < 200 THEN '01 Below 200'
            WHEN gmv < 400 THEN '02 200-399'
            WHEN gmv < 600 THEN '03 400-599'
            WHEN gmv < 800 THEN '04 600-799'
            WHEN gmv < 1000 THEN '05 800-999'
            ELSE '06 1000 and above'
        END AS basket_band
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
