CREATE OR REPLACE TEMP VIEW final_order_economics AS
    
SELECT
    o.*,

    CASE
        WHEN o.period = 'Night'
        THEN s.orders
    END AS store_night_orders,

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost
        ELSE 0
    END AS allocation_numerator,

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost / NULLIF(s.orders, 0)
        ELSE 0
    END AS allocated_fixed_cost,

    o.variable_contribution -

    CASE
        WHEN o.period = 'Night'
        THEN s.fixed_cost / NULLIF(s.orders, 0)
        ELSE 0
    END AS final_contribution

FROM order_economics o

LEFT JOIN store_night_economics s
    ON o.store_id = s.store_id
    AND o.order_date = s.night_date
    AND o.period = 'Night';
