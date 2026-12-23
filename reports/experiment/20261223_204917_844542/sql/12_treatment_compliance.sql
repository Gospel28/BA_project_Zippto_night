SELECT

    experiment_group,

    COUNT(*) AS assigned_customers,

    SUM(night_buyer) AS night_buyers,

    COUNT(*) FILTER (
        WHERE night_orders = 0
    ) AS unobserved_fee_customers,

    SUM(night_orders) AS night_orders,

    SUM(zero_fee_night_orders)
        AS zero_fee_orders,

    SUM(positive_fee_night_orders)
        AS positive_fee_orders,

    SUM(missing_fee_night_orders)
        AS missing_fee_orders,

    SUM(night_delivery_fee)
        AS total_delivery_fee,

    SUM(night_delivery_fee)
        / NULLIF(SUM(night_orders), 0)
        AS average_delivery_fee,

    100.0 * SUM(zero_fee_night_orders)
        / NULLIF(SUM(night_orders), 0)
        AS zero_fee_order_pct,

    100.0 * SUM(positive_fee_night_orders)
        / NULLIF(SUM(night_orders), 0)
        AS positive_fee_order_pct,

    COUNT(*) FILTER (

        WHERE night_orders > 0
          AND zero_fee_night_orders = night_orders

    ) AS exclusively_zero_fee_buyers,

    COUNT(*) FILTER (

        WHERE night_orders > 0
          AND positive_fee_night_orders = night_orders

    ) AS exclusively_paid_buyers,

    COUNT(*) FILTER (

        WHERE zero_fee_night_orders > 0
          AND positive_fee_night_orders > 0

    ) AS mixed_fee_buyers,

    COUNT(*) FILTER (

        WHERE positive_fee_night_orders > 0

    ) AS buyers_with_any_positive_fee

FROM experiment_customer_base

GROUP BY experiment_group

ORDER BY experiment_group
