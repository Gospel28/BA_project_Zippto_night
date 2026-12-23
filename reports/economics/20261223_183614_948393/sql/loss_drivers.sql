SELECT

    period,

    COUNT(*) AS orders,

    AVG(gmv) AS aov,

    AVG(gmv) * 0.22
        AS gross_merchandise_margin_per_order,

    AVG(discount) * 0.22
        AS discount_margin_impact,

    AVG(delivery_fee)
        AS delivery_fee_per_order,

    AVG(net_revenue)
        AS revenue_per_order,

    AVG(rider_cost)
        AS rider_cost_per_order,

    AVG(packaging_cost)
        AS packaging_per_order,

    AVG(variable_contribution)
        AS variable_cm_per_order,

    AVG(allocated_fixed_cost)
        AS fixed_cost_per_order,

    AVG(final_contribution)
        AS final_cm_per_order

FROM final_order_economics

GROUP BY period

ORDER BY period;
