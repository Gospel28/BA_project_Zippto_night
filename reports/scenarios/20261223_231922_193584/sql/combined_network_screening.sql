
WITH scenarios AS (
    SELECT *
    FROM read_parquet('{grid_path}')
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY
                city,
                forecast_case,
                fee,
                price_response,
                discount,
                basket_change,
                rider_cost,
                extra_cost,
                service_retention,
                "window",
                retention,
                avoidable
            ORDER BY
                net_contribution DESC,
                stores DESC
        ) AS city_rank
    FROM scenarios
    WHERE beyond_peak = FALSE
),

selected AS (
    SELECT *
    FROM ranked
    WHERE city_rank = 1
)

SELECT
    forecast_case,
    fee,
    price_response,
    discount,
    basket_change,
    rider_cost,
    extra_cost,
    service_retention,
    "window",
    retention,
    avoidable,

    MAX(CASE WHEN city = 'Bengaluru'
        THEN stores END) AS Bengaluru,

    MAX(CASE WHEN city = 'Gurugram'
        THEN stores END) AS Gurugram,

    MAX(CASE WHEN city = 'Hyderabad'
        THEN stores END) AS Hyderabad,

    MAX(CASE WHEN city = 'Mumbai'
        THEN stores END) AS Mumbai,

    SUM(stores) AS operating_stores,
    SUM(orders) AS orders,
    SUM(variable_contribution) AS variable_contribution,
    SUM(fixed_cost) AS fixed_cost,
    SUM(net_contribution) AS net_contribution,
    SUM(incremental_contribution) AS incremental_contribution,
    SUM(CAST(above_p95 AS INTEGER)) AS cities_above_p95,
    MAX(estimated_peak / historical_peak) AS maximum_peak_ratio,
    MIN(net_contribution) AS weakest_city_contribution

FROM selected

GROUP BY ALL

HAVING COUNT(DISTINCT city) = 4
