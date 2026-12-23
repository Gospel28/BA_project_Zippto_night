SELECT

    COUNT(*) AS store_nights,

    COUNT(DISTINCT store_id) AS stores,

    COUNT(DISTINCT night_date) AS nights,

    SUM(orders) AS night_orders,

    SUM(fixed_cost) AS total_fixed_cost,

    SUM(variable_contribution)
        AS variable_contribution,

    SUM(final_contribution)
        AS final_contribution,

    SUM(fixed_cost)
        / COUNT(*) AS fixed_cost_per_store_night

FROM store_night_economics

WHERE night_date >= DATE '2026-09-28'

  AND night_date < DATE '2026-11-23'
