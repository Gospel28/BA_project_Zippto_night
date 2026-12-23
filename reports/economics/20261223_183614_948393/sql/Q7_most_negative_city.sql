WITH city_results AS (

    
SELECT

    city_standardised,

    COUNT(DISTINCT store_id) AS stores,

    COUNT(*) AS store_nights,

    SUM(orders) AS orders,

    SUM(gmv) AS gmv,

    SUM(discount) AS discount,

    SUM(delivery_fee) AS delivery_fee,

    SUM(net_revenue) AS net_revenue,

    SUM(rider_cost) AS rider_cost,

    SUM(packaging_cost) AS packaging_cost,

    SUM(variable_contribution)
        AS variable_contribution,

    SUM(fixed_cost) AS fixed_cost,

    SUM(final_contribution)
        AS final_contribution,

    SUM(orders) / COUNT(*)
        AS orders_per_store_night,

    SUM(variable_contribution)
        / NULLIF(SUM(orders), 0)
        AS variable_cm_per_order,

    SUM(fixed_cost)
        / NULLIF(SUM(orders), 0)
        AS fixed_cost_per_order,

    SUM(final_contribution)
        / NULLIF(SUM(orders), 0)
        AS contribution_margin_per_order

FROM store_night_economics

GROUP BY city_standardised

ORDER BY contribution_margin_per_order ASC


)

SELECT
    city_standardised,
    orders,
    final_contribution,
    contribution_margin_per_order

FROM city_results

WHERE contribution_margin_per_order < 0

QUALIFY DENSE_RANK() OVER (
    ORDER BY contribution_margin_per_order
) = 1;
