SELECT

    COUNT(*) AS eligible_store_nights,

    COUNT(DISTINCT store_id) AS enabled_stores,

    COUNT(DISTINCT night_date) AS operating_nights,

    COUNT(*) FILTER (
        WHERE orders = 0
    ) AS zero_order_store_nights,

    SUM(orders) AS night_orders,

    SUM(fixed_cost) AS total_fixed_cost,

    SUM(fixed_cost) / NULLIF(SUM(orders), 0)
        AS fixed_cost_per_night_order

FROM store_night_economics;
