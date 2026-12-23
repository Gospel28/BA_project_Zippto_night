WITH results AS (

    
WITH refunds AS (

    SELECT

        order_id_delivery AS order_id,

        SUM(refund_amount) AS refund_amount,

        COUNT(*) AS refund_events

    FROM core.refund_reconciliation

    GROUP BY order_id_delivery
),

financial_base AS (

    SELECT

        o.period,

        o.city_standardised,

        COUNT(*) AS orders,

        COUNT(r.order_id) AS refunded_orders,

        SUM(o.gmv) AS gmv,

        SUM(COALESCE(r.refund_amount, 0))
            AS refund_amount,

        SUM(o.variable_contribution)
            AS variable_contribution

    FROM order_economics o

    LEFT JOIN refunds r
        ON o.order_id = r.order_id

    GROUP BY o.period, o.city_standardised
),

fixed AS (

    SELECT
        city_standardised,
        SUM(fixed_cost) AS fixed_cost

    FROM store_night_economics

    GROUP BY city_standardised
),

combined AS (

    SELECT
        b.*,

        CASE
            WHEN b.period = 'Night'
            THEN COALESCE(f.fixed_cost, 0)
            ELSE 0
        END AS fixed_cost

    FROM financial_base b

    LEFT JOIN fixed f
        ON b.city_standardised = f.city_standardised
)

SELECT

    *,

    100.0 * refunded_orders / NULLIF(orders, 0)
        AS refund_incidence_pct,

    100.0 * refund_amount / NULLIF(gmv, 0)
        AS refund_value_pct,

    variable_contribution - fixed_cost
        AS official_contribution,

    variable_contribution - fixed_cost
        - 0.22 * refund_amount
        AS margin_reversal_cm,

    variable_contribution - fixed_cost
        - refund_amount
        AS full_refund_burden_cm,

    (
        variable_contribution - fixed_cost
        - 0.22 * refund_amount
    ) / NULLIF(orders, 0)
        AS margin_reversal_cm_per_order,

    (
        variable_contribution - fixed_cost
        - refund_amount
    ) / NULLIF(orders, 0)
        AS full_burden_cm_per_order

FROM combined

ORDER BY period, city_standardised


)

SELECT

    period,

    SUM(orders) AS orders,

    SUM(refunded_orders) AS refunded_orders,

    SUM(refund_amount) AS refund_amount,

    SUM(official_contribution)
        AS official_contribution,

    SUM(margin_reversal_cm)
        AS margin_reversal_cm,

    SUM(full_refund_burden_cm)
        AS full_refund_burden_cm,

    SUM(official_contribution)
        / SUM(orders)
        AS official_cm_per_order,

    SUM(margin_reversal_cm)
        / SUM(orders)
        AS margin_reversal_cm_per_order,

    SUM(full_refund_burden_cm)
        / SUM(orders)
        AS full_burden_cm_per_order

FROM results

GROUP BY period

ORDER BY period;
