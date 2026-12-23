
WITH calendar AS (
    SELECT CAST(d AS DATE) AS demand_date
    FROM generate_series(
        DATE '2026-09-28',
        DATE '2026-11-22',
        INTERVAL 1 DAY
    ) AS t(d)
),

daily_orders AS (
    SELECT
        CAST(created_at_ist AS DATE) AS demand_date,

        COUNT(*) AS all_day_orders,

        COUNT(*) FILTER (
            WHERE EXTRACT(HOUR FROM created_at_ist) < 4
        ) AS night_orders

    FROM core.delivered_orders

    WHERE CAST(created_at_ist AS DATE)
      BETWEEN DATE '2026-09-28'
      AND DATE '2026-11-22'

    GROUP BY 1
)

SELECT
    c.demand_date,
    COALESCE(d.night_orders, 0) AS night_orders,
    COALESCE(d.all_day_orders, 0) AS all_day_orders

FROM calendar c

LEFT JOIN daily_orders d
    ON c.demand_date = d.demand_date

ORDER BY c.demand_date
