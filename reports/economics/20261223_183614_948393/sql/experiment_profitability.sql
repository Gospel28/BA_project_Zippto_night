SELECT

    e.experiment_group,

    o.period,

    COUNT(DISTINCT o.customer_id)
        AS purchasing_customers,

    COUNT(*) AS orders,

    SUM(o.gmv) AS gmv,

    AVG(o.gmv) AS aov,

    AVG(o.discount) AS discount_per_order,

    AVG(o.delivery_fee) AS fee_per_order,

    AVG(o.net_revenue) AS revenue_per_order,

    AVG(o.variable_contribution)
        AS variable_cm_per_order,

    SUM(o.allocated_fixed_cost)
        AS allocated_fixed_cost,

    SUM(o.final_contribution)
        AS final_contribution,

    AVG(o.final_contribution)
        AS contribution_per_order

FROM final_order_economics o

LEFT JOIN core.experiment_assignment e
    ON o.customer_id = e.customer_id

GROUP BY e.experiment_group, o.period

ORDER BY e.experiment_group, o.period;
