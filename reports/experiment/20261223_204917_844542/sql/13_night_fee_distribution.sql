SELECT

    a.experiment_group,

    o.delivery_fee,

    CASE

        WHEN NULLIF(TRIM(o.promo_code), '') IS NULL
            THEN 'No promo code'

        ELSE 'Promo code present'

    END AS promotion_status,

    COUNT(*) AS delivered_orders,

    COUNT(DISTINCT o.customer_id)
        AS distinct_customers,

    SUM(o.delivery_fee)
        AS delivery_fee_collected,

    SUM(o.gmv) AS gross_gmv,

    SUM(o.discount) AS total_discount

FROM core.delivered_orders o

INNER JOIN experiment_customer_base a
    ON o.customer_id = a.customer_id

WHERE o.created_at_ist >= TIMESTAMPTZ
        '2026-09-28 00:00:00+05:30'

  AND o.created_at_ist < TIMESTAMPTZ
        '2026-11-23 00:00:00+05:30'

  AND EXTRACT(HOUR FROM o.created_at_ist) < 4

GROUP BY

    a.experiment_group,

    o.delivery_fee,

    promotion_status

ORDER BY

    a.experiment_group,

    o.delivery_fee,

    promotion_status
