WITH network AS (

    
    WITH financial_base AS (

        SELECT

            'Network' AS business_level,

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
                AS final_contribution

        FROM store_night_economics

        GROUP BY ALL
    ),

    unit_metrics AS (

        SELECT
            *,

            orders / store_nights
                AS actual_orders_per_night,

            gmv / NULLIF(orders, 0)
                AS actual_aov,

            discount / NULLIF(orders, 0)
                AS discount_per_order,

            delivery_fee / NULLIF(orders, 0)
                AS actual_delivery_fee,

            rider_cost / NULLIF(orders, 0)
                AS actual_rider_cost,

            packaging_cost / NULLIF(orders, 0)
                AS packaging_per_order,

            variable_contribution / NULLIF(orders, 0)
                AS variable_cm_per_order,

            fixed_cost / NULLIF(orders, 0)
                AS fixed_cost_per_order,

            final_contribution / NULLIF(orders, 0)
                AS final_cm_per_order,

            fixed_cost / store_nights
                AS fixed_cost_per_night,

            100.0 * variable_contribution
                / NULLIF(fixed_cost, 0)
                AS fixed_cost_coverage_pct

        FROM financial_base
    ),

    break_even AS (

        SELECT
            *,

            CASE
                WHEN variable_contribution > 0
                THEN fixed_cost_per_night
                    / variable_cm_per_order
            END AS exact_be_orders_per_night,

            CASE
                WHEN variable_contribution > 0
                THEN CAST(
                    CEIL(
                        fixed_cost_per_night
                        / variable_cm_per_order
                    ) AS BIGINT
                )
            END AS be_orders_per_night,

            CASE
                WHEN variable_contribution > 0
                THEN CAST(
                    CEIL(
                        fixed_cost / variable_cm_per_order
                    ) AS BIGINT
                )
            END AS be_total_orders,

            (
                actual_rider_cost
                + packaging_per_order
                + fixed_cost_per_order
                - actual_delivery_fee
            ) / 0.22
            + discount_per_order AS be_aov,

            actual_rider_cost
                + packaging_per_order
                + fixed_cost_per_order
                - 0.22 * (
                    actual_aov - discount_per_order
                )
                AS be_delivery_fee,

            0.22 * (
                actual_aov - discount_per_order
            )
                + actual_delivery_fee
                - packaging_per_order
                - fixed_cost_per_order
                AS max_sustainable_rider_cost

        FROM unit_metrics
    )

    SELECT

        *,

        CASE
            WHEN be_total_orders IS NOT NULL
            THEN GREATEST(be_total_orders - orders, 0)
        END AS additional_orders_required,

        CASE
            WHEN exact_be_orders_per_night IS NOT NULL
            THEN GREATEST(
                exact_be_orders_per_night
                - actual_orders_per_night, 0
            )
        END AS additional_orders_per_night,

        CASE
            WHEN variable_cm_per_order > 0
            THEN 100.0 * (
                actual_orders_per_night
                - exact_be_orders_per_night
            ) / NULLIF(actual_orders_per_night, 0)
        END AS margin_of_safety_pct,

        CASE
            WHEN orders > 0
            THEN GREATEST(be_aov - actual_aov, 0)
        END AS required_aov_increase,

        CASE
            WHEN orders > 0
            THEN GREATEST(
                be_delivery_fee - actual_delivery_fee, 0
            )
        END AS required_fee_increase,

        CASE
            WHEN orders > 0
            THEN GREATEST(
                actual_rider_cost
                - max_sustainable_rider_cost, 0
            )
        END AS required_rider_cost_reduction,

        CASE
            WHEN orders = 0 THEN 'No observed orders'
            WHEN variable_contribution <= 0
                THEN 'No finite volume break-even'
            WHEN final_contribution >= 0
                THEN 'Cost recovered'
            ELSE 'Below break-even'
        END AS financial_status

    FROM break_even
    

),

stores AS (

    
WITH break_even AS (

    
    WITH financial_base AS (

        SELECT

            city_standardised, store_id,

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
                AS final_contribution

        FROM store_night_economics

        GROUP BY ALL
    ),

    unit_metrics AS (

        SELECT
            *,

            orders / store_nights
                AS actual_orders_per_night,

            gmv / NULLIF(orders, 0)
                AS actual_aov,

            discount / NULLIF(orders, 0)
                AS discount_per_order,

            delivery_fee / NULLIF(orders, 0)
                AS actual_delivery_fee,

            rider_cost / NULLIF(orders, 0)
                AS actual_rider_cost,

            packaging_cost / NULLIF(orders, 0)
                AS packaging_per_order,

            variable_contribution / NULLIF(orders, 0)
                AS variable_cm_per_order,

            fixed_cost / NULLIF(orders, 0)
                AS fixed_cost_per_order,

            final_contribution / NULLIF(orders, 0)
                AS final_cm_per_order,

            fixed_cost / store_nights
                AS fixed_cost_per_night,

            100.0 * variable_contribution
                / NULLIF(fixed_cost, 0)
                AS fixed_cost_coverage_pct

        FROM financial_base
    ),

    break_even AS (

        SELECT
            *,

            CASE
                WHEN variable_contribution > 0
                THEN fixed_cost_per_night
                    / variable_cm_per_order
            END AS exact_be_orders_per_night,

            CASE
                WHEN variable_contribution > 0
                THEN CAST(
                    CEIL(
                        fixed_cost_per_night
                        / variable_cm_per_order
                    ) AS BIGINT
                )
            END AS be_orders_per_night,

            CASE
                WHEN variable_contribution > 0
                THEN CAST(
                    CEIL(
                        fixed_cost / variable_cm_per_order
                    ) AS BIGINT
                )
            END AS be_total_orders,

            (
                actual_rider_cost
                + packaging_per_order
                + fixed_cost_per_order
                - actual_delivery_fee
            ) / 0.22
            + discount_per_order AS be_aov,

            actual_rider_cost
                + packaging_per_order
                + fixed_cost_per_order
                - 0.22 * (
                    actual_aov - discount_per_order
                )
                AS be_delivery_fee,

            0.22 * (
                actual_aov - discount_per_order
            )
                + actual_delivery_fee
                - packaging_per_order
                - fixed_cost_per_order
                AS max_sustainable_rider_cost

        FROM unit_metrics
    )

    SELECT

        *,

        CASE
            WHEN be_total_orders IS NOT NULL
            THEN GREATEST(be_total_orders - orders, 0)
        END AS additional_orders_required,

        CASE
            WHEN exact_be_orders_per_night IS NOT NULL
            THEN GREATEST(
                exact_be_orders_per_night
                - actual_orders_per_night, 0
            )
        END AS additional_orders_per_night,

        CASE
            WHEN variable_cm_per_order > 0
            THEN 100.0 * (
                actual_orders_per_night
                - exact_be_orders_per_night
            ) / NULLIF(actual_orders_per_night, 0)
        END AS margin_of_safety_pct,

        CASE
            WHEN orders > 0
            THEN GREATEST(be_aov - actual_aov, 0)
        END AS required_aov_increase,

        CASE
            WHEN orders > 0
            THEN GREATEST(
                be_delivery_fee - actual_delivery_fee, 0
            )
        END AS required_fee_increase,

        CASE
            WHEN orders > 0
            THEN GREATEST(
                actual_rider_cost
                - max_sustainable_rider_cost, 0
            )
        END AS required_rider_cost_reduction,

        CASE
            WHEN orders = 0 THEN 'No observed orders'
            WHEN variable_contribution <= 0
                THEN 'No finite volume break-even'
            WHEN final_contribution >= 0
                THEN 'Cost recovered'
            ELSE 'Below break-even'
        END AS financial_status

    FROM break_even
    

),

performance AS (

    
SELECT

    city_standardised,
    store_id,

    COUNT(*) AS eligible_nights,

    COUNT(*) FILTER (
        WHERE orders = 0
    ) AS zero_order_nights,

    COUNT(*) FILTER (
        WHERE final_contribution > 0
    ) AS profitable_nights,

    COUNT(*) FILTER (
        WHERE final_contribution < 0
    ) AS loss_making_nights,

    SUM(orders) AS orders,

    AVG(orders) AS orders_per_night,

    MIN(orders) AS minimum_orders,

    MEDIAN(orders) AS median_orders,

    MAX(orders) AS observed_max_orders,

    QUANTILE_CONT(orders, 0.95) AS p95_orders,

    SUM(gmv) AS gmv,

    SUM(gmv) / NULLIF(SUM(orders), 0) AS aov,

    SUM(discount) AS discount,

    SUM(delivery_fee) AS delivery_fee,

    SUM(net_revenue) AS net_revenue,

    SUM(rider_cost) AS rider_cost,

    SUM(packaging_cost) AS packaging_cost,

    SUM(variable_contribution) AS variable_contribution,

    SUM(fixed_cost) AS fixed_cost,

    SUM(final_contribution) AS final_contribution,

    SUM(variable_contribution)
        / NULLIF(SUM(orders), 0)
        AS variable_cm_per_order,

    SUM(fixed_cost)
        / NULLIF(SUM(orders), 0)
        AS fixed_cost_per_order,

    SUM(final_contribution)
        / NULLIF(SUM(orders), 0)
        AS contribution_per_order,

    SUM(final_contribution) / COUNT(*)
        AS contribution_per_night,

    100.0 * SUM(variable_contribution)
        / NULLIF(SUM(fixed_cost), 0)
        AS fixed_cost_coverage_pct,

    100.0 * COUNT(*) FILTER (
        WHERE final_contribution > 0
    ) / COUNT(*) AS profitable_nights_pct

FROM store_night_economics

GROUP BY city_standardised, store_id

ORDER BY final_contribution


),

operations AS (

    SELECT

        store_id,

        AVG(average_delivery_time)
            AS avg_delivery_minutes,

        AVG(within_15_minutes_pct)
            AS avg_service_pct,

        AVG(active_riders)
            AS avg_active_riders,

        AVG(orders_per_active_rider)
            AS avg_orders_per_active_rider

    FROM store_operational_finance

    GROUP BY store_id
)

SELECT

    b.city_standardised,
    b.store_id,

    b.orders,

    b.actual_orders_per_night,

    b.be_orders_per_night,

    b.additional_orders_required,

    b.variable_cm_per_order,

    b.final_cm_per_order,

    b.final_contribution,

    b.fixed_cost_coverage_pct,

    b.margin_of_safety_pct,

    p.profitable_nights_pct,

    p.observed_max_orders,

    p.p95_orders,

    o.avg_delivery_minutes,

    o.avg_service_pct,

    o.avg_active_riders,

    o.avg_orders_per_active_rider,

    CASE

        WHEN b.orders = 0
            THEN 'A - No observed demand'

        WHEN b.variable_contribution <= 0
            THEN 'B - Non-positive variable economics'

        WHEN b.final_contribution >= 0
            THEN 'C - Fixed costs recovered'

        WHEN p.profitable_nights = 0
            THEN 'D - No profitable nights'

        ELSE 'E - Intermittently profitable'

    END AS store_classification,

    CASE

        WHEN b.orders = 0
            THEN 'Review operating eligibility'

        WHEN b.variable_contribution <= 0
            THEN 'Review variable economics'

        WHEN b.final_contribution >= 0
            THEN 'Monitor sustainability'

        WHEN p.profitable_nights = 0
            THEN 'Priority consolidation assessment'

        ELSE 'Demand and cost recovery assessment'

    END AS review_priority

FROM break_even b

JOIN performance p
    ON b.store_id = p.store_id

JOIN operations o
    ON b.store_id = o.store_id

ORDER BY b.final_contribution


)

SELECT

    n.*,

    (SELECT COUNT(*) FROM stores)
        AS total_stores,

    (
        SELECT COUNT(*)
        FROM stores
        WHERE final_contribution >= 0
    ) AS cost_recovered_stores,

    (
        SELECT COUNT(*)
        FROM stores
        WHERE final_contribution < 0
    ) AS loss_making_stores,

    (
        SELECT COUNT(*)
        FROM stores
        WHERE profitable_nights_pct = 0
    ) AS never_profitable_stores,

    (
        SELECT SUM(final_contribution)
        FROM stores
        WHERE city_standardised IN (
            'Hyderabad', 'Gurugram'
        )
    ) / NULLIF(n.final_contribution, 0) * 100
        AS hyd_gur_loss_share_pct

FROM network n;
