SELECT

    experiment_group,

    COUNT(*) AS assigned_customers,

    SUM(pre_buyer) AS pre_buyers,

    SUM(night_buyer) AS night_buyers,

    COUNT(*) FILTER (
        WHERE night_orders = 0
    ) AS zero_night_order_customers,

    COUNT(*) FILTER (
        WHERE total_orders = 0
    ) AS zero_post_order_customers,

    SUM(night_orders) AS night_orders,

    SUM(day_orders) AS day_orders,

    SUM(total_orders) AS total_orders,

    AVG(night_orders)
        AS night_orders_per_assigned_customer,

    SUM(night_gmv) AS night_gmv,

    SUM(day_gmv) AS day_gmv,

    SUM(total_gmv) AS total_gmv

FROM experiment_customer_base

GROUP BY experiment_group

ORDER BY experiment_group
