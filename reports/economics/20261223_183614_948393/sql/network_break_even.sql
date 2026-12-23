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

    FROM break_even;
