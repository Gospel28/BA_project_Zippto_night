
WITH calendar AS (
    SELECT CAST(d AS DATE) AS demand_date
    FROM generate_series(
        DATE '2026-09-28',
        DATE '2026-11-22',
        INTERVAL 1 DAY
    ) AS t(d)
),

night_data AS (
    SELECT
        CAST(created_at_ist AS DATE) AS demand_date,
        city_standardised AS city,
        COUNT(*) AS night_orders

    FROM core.delivered_orders

        WHERE CAST(created_at_ist AS DATE)
          BETWEEN DATE '2026-09-28'
          AND DATE '2026-11-22'
      AND EXTRACT(HOUR FROM created_at_ist) < 4

    GROUP BY 1, 2
),

cities AS (
    SELECT DISTINCT city
    FROM night_data
)

SELECT
    c.demand_date,
    s.city,
    COALESCE(n.night_orders, 0) AS night_orders

FROM calendar c

CROSS JOIN cities s

LEFT JOIN night_data n
    ON c.demand_date = n.demand_date
    AND s.city = n.city

ORDER BY c.demand_date, s.city
