# Zippto Night Owl — Official Business Answers

**India AI Open · Round 2**

Execution run: `20261223_203248_466044`

## Analytical definitions

- Timezone: Asia/Kolkata.
- Night: 00:00 inclusive to 04:00 exclusive.
- Launch: 28 September 2026 at 00:00 IST.
- Delivered orders form the analytical population.
- Refunds are attributed to their original delivered orders.
- Experiment comparisons retain zero-order assigned users.

## Official answer table

| ID | Official question | Answer | Unit | SQL |
|---|---|---|---|---|
| Q1 | How many **delivered orders** are there after cleaning (all 16 weeks)? | 316,981 | Delivered orders | [Query](../sql/Q1.sql) |
| Q2 | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | 1. Bengaluru: ₹32,123,771.74 \| 2. Mumbai: ₹29,164,027.49 \| 3. Gurugram: ₹17,017,372.66 \| 4. Hyderabad: ₹16,815,852.52 | INR | [Query](../sql/Q2.sql) |
| Q3 | What **share of orders** since launch are night orders (%)? | 16.8904% | Percentage | [Query](../sql/Q3.sql) |
| Q4 | What is the **average order value** (GMV) of night orders and of day orders since launch? | Night: ₹475.08 \| Day: ₹575.30 | INR per delivered order | [Query](../sql/Q4.sql) |
| Q5 | What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch? | Night: 80.3122% \| Day: 66.5840% | Percentage | [Query](../sql/Q5.sql) |
| Q6 | What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)? | Night: −₹21.52 \| Day: ₹97.17 | INR per delivered order | [Query](../sql/Q6.sql) |
| Q7 | Which **city** has the most negative contribution margin per night order? | Hyderabad \| −₹52.14 | City and INR per night order | [Query](../sql/Q7.sql) |
| Q8 | What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more? | 85.7159% | Percentage | [Query](../sql/Q8.sql) |
| Q9 | What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch? | Night: 2.7188% \| Day: 1.8104% | Percentage | [Query](../sql/Q9.sql) |
| Q10 | How many **duplicate order rows** did you remove? | 3,685 duplicate rows removed after test exclusion (3,702 raw duplicate occurrences) | Order rows | [Query](../sql/Q10.sql) |
| Q11 | How many **raw rows** have timestamps stamped in UTC? | 102,224 | Raw timestamp rows | [Query](../sql/Q11.sql) |
| Q12 | Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift? | Free delivery: 0.746706 \| Control: 0.650129 \| Lift: +14.8550% | Night orders per assigned user and percentage lift | [Query](../sql/Q12.sql) |

## Calculation methodology and executable SQL

### Q1 — How many **delivered orders** are there after cleaning (all 16 weeks)?

**Answer:** 316,981

**Unit:** Delivered orders

**Methodology:** Count cleaned delivered orders across all 16 weeks after test exclusion and deduplication.

[Individual result](../results/Q1.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

SELECT
    COUNT(*) AS delivered_orders
FROM core.delivered_orders;
```

### Q2 — What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.

**Answer:** 1. Bengaluru: ₹32,123,771.74 | 2. Mumbai: ₹29,164,027.49 | 3. Gurugram: ₹17,017,372.66 | 4. Hyderabad: ₹16,815,852.52

**Unit:** INR

**Methodology:** Aggregate delivered GMV by standardised city since launch. Subtract linked refund amounts using original order timestamps and rank cities by descending net GMV.

[Individual result](../results/Q2.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)

, refunds AS (
    SELECT
        original_order_id,
        -SUM(gmv) AS refunded_gmv
    FROM core.refund_events
    GROUP BY original_order_id
),

order_refunds AS (
    SELECT
        d.*,
        COALESCE(r.refunded_gmv, 0) AS refunded_gmv
    FROM delivered d
    LEFT JOIN refunds r
        ON d.order_id = r.original_order_id
)


, city_summary AS (
    SELECT
        city_standardised,
        COUNT(*) AS delivered_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refunded_gmv) AS refunded_gmv,
        SUM(gmv) - SUM(refunded_gmv) AS net_gmv
    FROM order_refunds
    GROUP BY city_standardised
)

SELECT
    RANK() OVER (
        ORDER BY net_gmv DESC
    ) AS city_rank,
    city_standardised,
    delivered_orders,
    gross_gmv,
    refunded_gmv,
    net_gmv
FROM city_summary
ORDER BY city_rank, city_standardised;
```

### Q3 — What **share of orders** since launch are night orders (%)?

**Answer:** 16.8904%

**Unit:** Percentage

**Methodology:** Divide delivered night orders by all delivered orders since launch and multiply by 100.

[Individual result](../results/Q3.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


SELECT
    COUNT(*) AS total_orders,

    COUNT(*) FILTER (
        WHERE period = 'Night'
    ) AS night_orders,

    COUNT(*) FILTER (
        WHERE period = 'Day'
    ) AS day_orders,

    100.0 * COUNT(*) FILTER (
        WHERE period = 'Night'
    ) / NULLIF(COUNT(*), 0) AS night_share_pct

FROM delivered;
```

### Q4 — What is the **average order value** (GMV) of night orders and of day orders since launch?

**Answer:** Night: ₹475.08 | Day: ₹575.30

**Unit:** INR per delivered order

**Methodology:** Divide total delivered GMV by delivered order count separately for night and day since launch.

[Individual result](../results/Q4.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


SELECT
    period,
    COUNT(*) AS orders,
    SUM(gmv) AS total_gmv,
    SUM(gmv) / NULLIF(COUNT(*), 0) AS average_order_value

FROM delivered

GROUP BY period
ORDER BY period;
```

### Q5 — What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?

**Answer:** Night: 80.3122% | Day: 66.5840%

**Unit:** Percentage

**Methodology:** Divide orders delivered within or exactly at the promised minutes by all delivered orders in each period.

[Individual result](../results/Q5.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


SELECT
    period,
    COUNT(*) AS orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) AS on_time_orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes > promised_minutes
    ) AS late_orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes IS NULL
           OR promised_minutes IS NULL
    ) AS missing_delivery_metrics,

    100.0 * COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) / NULLIF(COUNT(*), 0) AS on_time_pct

FROM delivered

GROUP BY period
ORDER BY period;
```

### Q6 — What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

**Answer:** Night: −₹21.52 | Day: ₹97.17

**Unit:** INR per delivered order

**Methodology:** Calculate 22% of GMV less discounts, add delivery fees, subtract hourly rider costs, INR 7 packaging per order and INR 2300 per eligible store-night including zero-order nights. Divide final contribution by delivered orders.

[Individual result](../results/Q6.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

CREATE OR REPLACE TEMP VIEW order_economics AS
    
WITH order_base AS (

    SELECT
        o.order_id,
        o.customer_id,
        o.store_id,
        o.rider_id,
        o.city_standardised,
        o.created_at_ist,

        CAST(o.created_at_ist AS DATE) AS order_date,

        EXTRACT(
            HOUR FROM o.created_at_ist
        ) AS order_hour,

        CASE
            WHEN EXTRACT(HOUR FROM o.created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period,

        o.gmv,
        o.discount,
        o.delivery_fee,
        o.promo_code,
        o.delivered_minutes,
        o.promised_minutes,

        r.rider_cost_per_order AS rider_cost,

        7.0::DECIMAL(10,2) AS packaging_cost

    FROM core.delivered_orders o

    LEFT JOIN core.cost_rider_by_hour r
        ON EXTRACT(HOUR FROM o.created_at_ist) = r.hour

    WHERE o.created_at_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
),

financial_base AS (

    SELECT
        *,

        gmv - discount AS discounted_gmv,

        0.22 * (gmv - discount)
            AS merchandise_margin,

        0.22 * (gmv - discount) + delivery_fee
            AS net_revenue,

        rider_cost + packaging_cost
            AS variable_cost

    FROM order_base
)

SELECT
    *,
    net_revenue - variable_cost AS variable_contribution

FROM financial_base;

CREATE OR REPLACE TEMP VIEW store_night_economics AS
    
WITH night_orders AS (

    SELECT
        store_id,
        order_date,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(merchandise_margin) AS merchandise_margin,
        SUM(net_revenue) AS net_revenue,

        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(variable_cost) AS variable_cost,

        SUM(variable_contribution)
            AS variable_contribution

    FROM order_economics

    WHERE period = 'Night'

    GROUP BY store_id, order_date
),

store_grid AS (

    SELECT
        g.store_id,

        CAST(g.night_date AS DATE) AS night_date,

        s.city_standardised,

        COALESCE(n.orders, 0) AS orders,
        COALESCE(n.gmv, 0) AS gmv,
        COALESCE(n.discount, 0) AS discount,
        COALESCE(n.delivery_fee, 0) AS delivery_fee,

        COALESCE(n.merchandise_margin, 0)
            AS merchandise_margin,

        COALESCE(n.net_revenue, 0) AS net_revenue,

        COALESCE(n.rider_cost, 0) AS rider_cost,
        COALESCE(n.packaging_cost, 0) AS packaging_cost,
        COALESCE(n.variable_cost, 0) AS variable_cost,

        COALESCE(n.variable_contribution, 0)
            AS variable_contribution,

        2300.0::DECIMAL(12,2) AS fixed_cost

    FROM core.store_night_grid g

    JOIN core.stores s
        ON g.store_id = s.store_id

    LEFT JOIN night_orders n
        ON g.store_id = n.store_id
        AND CAST(g.night_date AS DATE) = n.order_date

    WHERE CAST(g.night_date AS DATE) >= DATE '2026-09-28'
)

SELECT
    *,

    variable_contribution - fixed_cost
        AS final_contribution,

    fixed_cost / NULLIF(orders, 0)
        AS fixed_cost_per_order,

    (variable_contribution - fixed_cost)
        / NULLIF(orders, 0)
        AS contribution_per_order,

    variable_contribution / NULLIF(fixed_cost, 0)
        AS fixed_cost_coverage

FROM store_grid;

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


WITH period_financials AS (

    SELECT
        'Day' AS period,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution)
            AS variable_contribution,

        0::DECIMAL(18,2) AS fixed_cost

    FROM order_economics

    WHERE period = 'Day'

    UNION ALL

    SELECT
        'Night' AS period,

        SUM(orders) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,

        SUM(variable_contribution)
            AS variable_contribution,

        SUM(fixed_cost) AS fixed_cost

    FROM store_night_economics
)

SELECT
    *,

    variable_contribution - fixed_cost
        AS final_contribution,

    variable_contribution / NULLIF(orders, 0)
        AS variable_cm_per_order,

    fixed_cost / NULLIF(orders, 0)
        AS fixed_cost_per_order,

    (variable_contribution - fixed_cost)
        / NULLIF(orders, 0)
        AS contribution_margin_per_order

FROM period_financials

ORDER BY period;
```

### Q7 — Which **city** has the most negative contribution margin per night order?

**Answer:** Hyderabad | −₹52.14

**Unit:** City and INR per night order

**Methodology:** Aggregate night contribution and delivered night orders by standardised city. Select the city with the lowest contribution margin per night order.

[Individual result](../results/Q7.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

CREATE OR REPLACE TEMP VIEW order_economics AS
    
WITH order_base AS (

    SELECT
        o.order_id,
        o.customer_id,
        o.store_id,
        o.rider_id,
        o.city_standardised,
        o.created_at_ist,

        CAST(o.created_at_ist AS DATE) AS order_date,

        EXTRACT(
            HOUR FROM o.created_at_ist
        ) AS order_hour,

        CASE
            WHEN EXTRACT(HOUR FROM o.created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period,

        o.gmv,
        o.discount,
        o.delivery_fee,
        o.promo_code,
        o.delivered_minutes,
        o.promised_minutes,

        r.rider_cost_per_order AS rider_cost,

        7.0::DECIMAL(10,2) AS packaging_cost

    FROM core.delivered_orders o

    LEFT JOIN core.cost_rider_by_hour r
        ON EXTRACT(HOUR FROM o.created_at_ist) = r.hour

    WHERE o.created_at_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
),

financial_base AS (

    SELECT
        *,

        gmv - discount AS discounted_gmv,

        0.22 * (gmv - discount)
            AS merchandise_margin,

        0.22 * (gmv - discount) + delivery_fee
            AS net_revenue,

        rider_cost + packaging_cost
            AS variable_cost

    FROM order_base
)

SELECT
    *,
    net_revenue - variable_cost AS variable_contribution

FROM financial_base;

CREATE OR REPLACE TEMP VIEW store_night_economics AS
    
WITH night_orders AS (

    SELECT
        store_id,
        order_date,

        COUNT(*) AS orders,

        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,

        SUM(merchandise_margin) AS merchandise_margin,
        SUM(net_revenue) AS net_revenue,

        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(variable_cost) AS variable_cost,

        SUM(variable_contribution)
            AS variable_contribution

    FROM order_economics

    WHERE period = 'Night'

    GROUP BY store_id, order_date
),

store_grid AS (

    SELECT
        g.store_id,

        CAST(g.night_date AS DATE) AS night_date,

        s.city_standardised,

        COALESCE(n.orders, 0) AS orders,
        COALESCE(n.gmv, 0) AS gmv,
        COALESCE(n.discount, 0) AS discount,
        COALESCE(n.delivery_fee, 0) AS delivery_fee,

        COALESCE(n.merchandise_margin, 0)
            AS merchandise_margin,

        COALESCE(n.net_revenue, 0) AS net_revenue,

        COALESCE(n.rider_cost, 0) AS rider_cost,
        COALESCE(n.packaging_cost, 0) AS packaging_cost,
        COALESCE(n.variable_cost, 0) AS variable_cost,

        COALESCE(n.variable_contribution, 0)
            AS variable_contribution,

        2300.0::DECIMAL(12,2) AS fixed_cost

    FROM core.store_night_grid g

    JOIN core.stores s
        ON g.store_id = s.store_id

    LEFT JOIN night_orders n
        ON g.store_id = n.store_id
        AND CAST(g.night_date AS DATE) = n.order_date

    WHERE CAST(g.night_date AS DATE) >= DATE '2026-09-28'
)

SELECT
    *,

    variable_contribution - fixed_cost
        AS final_contribution,

    fixed_cost / NULLIF(orders, 0)
        AS fixed_cost_per_order,

    (variable_contribution - fixed_cost)
        / NULLIF(orders, 0)
        AS contribution_per_order,

    variable_contribution / NULLIF(fixed_cost, 0)
        AS fixed_cost_coverage

FROM store_grid;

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
```

### Q8 — What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?

**Answer:** 85.7159%

**Unit:** Percentage

**Methodology:** Divide customers placing at least two night orders by customers placing at least one night order since launch. Multiple orders on the same night qualify.

[Individual result](../results/Q8.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


, customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT CAST(created_at_ist AS DATE))
            AS distinct_nights
    FROM delivered
    WHERE period = 'Night'
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS night_customers,

    SUM(night_orders) AS total_night_orders,

    COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) AS repeat_customers,

    COUNT(*) FILTER (
        WHERE night_orders = 1
    ) AS single_order_customers,

    COUNT(*) FILTER (
        WHERE distinct_nights >= 2
    ) AS multiple_night_customers,

    100.0 * COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) / NULLIF(COUNT(*), 0) AS night_repeat_rate_pct

FROM customer_orders;
```

### Q9 — What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?

**Answer:** Night: 2.7188% | Day: 1.8104%

**Unit:** Percentage

**Methodology:** Divide the magnitude of linked refunded GMV by delivered GMV separately for night and day. Attribute refunds using the original delivered order timestamp.

[Individual result](../results/Q9.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)

, refunds AS (
    SELECT
        original_order_id,
        -SUM(gmv) AS refunded_gmv
    FROM core.refund_events
    GROUP BY original_order_id
),

order_refunds AS (
    SELECT
        d.*,
        COALESCE(r.refunded_gmv, 0) AS refunded_gmv
    FROM delivered d
    LEFT JOIN refunds r
        ON d.order_id = r.original_order_id
)


SELECT
    period,
    COUNT(*) AS orders,
    SUM(gmv) AS gross_gmv,
    SUM(refunded_gmv) AS refunded_gmv,

    COUNT(*) FILTER (
        WHERE refunded_gmv > 0
    ) AS refunded_orders,

    100.0 * SUM(refunded_gmv)
        / NULLIF(SUM(gmv), 0) AS refund_rate_pct

FROM order_refunds

GROUP BY period
ORDER BY period;
```

### Q10 — How many **duplicate order rows** did you remove?

**Answer:** 3,685 duplicate rows removed after test exclusion (3,702 raw duplicate occurrences)

**Unit:** Order rows

**Methodology:** Count excess order ID occurrences after excluding test rows. Report raw duplicate occurrences separately to reconcile the cleaning sequence.

[Individual result](../results/Q10.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH raw_orders AS (
    SELECT
        order_id,
        CAST(is_test AS BOOLEAN) AS is_test
    FROM read_csv(
        'data/raw/extracted/orders.csv',
        header = true,
        all_varchar = true
    )
),
counts AS (
    SELECT
        COUNT(*) AS raw_rows,

        COUNT(*) - COUNT(DISTINCT order_id)
            AS raw_duplicate_occurrences,

        COUNT(*) FILTER (WHERE is_test)
            AS test_rows_removed,

        COUNT(*) FILTER (WHERE NOT is_test)
            AS non_test_rows,

        COUNT(DISTINCT order_id)
            FILTER (WHERE NOT is_test)
            AS unique_non_test_orders

    FROM raw_orders
)
SELECT
    raw_rows,
    raw_duplicate_occurrences,
    test_rows_removed,
    non_test_rows,
    non_test_rows - unique_non_test_orders
        AS duplicate_rows_removed,
    unique_non_test_orders AS expected_clean_ledger_rows
FROM counts;
```

### Q11 — How many **raw rows** have timestamps stamped in UTC?

**Answer:** 102,224

**Unit:** Raw timestamp rows

**Methodology:** Count original raw timestamp strings carrying a UTC designator before timezone conversion, cleaning or test exclusion.

[Individual result](../results/Q11.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

SELECT
    COUNT(*) AS total_raw_rows,

    COUNT(*) FILTER (
        WHERE regexp_matches(
            TRIM(created_at),
            '(Z|[+]00:00|[+]0000)$'
        )
    ) AS raw_utc_rows,

    COUNT(*) FILTER (
        WHERE source_system = 'legacy_pos'
    ) AS legacy_pos_rows,

    COUNT(*) FILTER (
        WHERE regexp_matches(
            TRIM(created_at),
            '(Z|[+]00:00|[+]0000)$'
        ) IS DISTINCT FROM (source_system = 'legacy_pos')
    ) AS timestamp_source_mismatches

FROM read_csv(
    'data/raw/extracted/orders.csv',
    header = true,
    all_varchar = true
);
```

### Q12 — Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?

**Answer:** Free delivery: 0.746706 | Control: 0.650129 | Lift: +14.8550%

**Unit:** Night orders per assigned user and percentage lift

**Methodology:** Start with every assigned customer. Left join delivered night orders since launch and retain zero-order users. Divide orders by assigned users within each group. Calculate lift as (free-delivery mean / control mean - 1) multiplied by 100. Descriptive comparison only.

[Individual result](../results/Q12.csv)

```sql
SET TimeZone = 'Asia/Kolkata';

WITH delivered AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        city_standardised,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        promised_minutes,
        delivered_minutes,

        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) < 4
            THEN 'Night'
            ELSE 'Day'
        END AS period

    FROM core.delivered_orders

    WHERE created_at_ist >=
        TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
)


, assigned_users AS (
    SELECT
        customer_id,
        experiment_group,
        assigned_at
    FROM core.experiment_assignment
),

night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM delivered
    WHERE period = 'Night'
    GROUP BY customer_id
),

customer_summary AS (
    SELECT
        a.customer_id,
        a.experiment_group,
        COALESCE(n.night_order_count, 0)
            AS night_order_count

    FROM assigned_users a

    LEFT JOIN night_orders n
        ON a.customer_id = n.customer_id
),

group_summary AS (
    SELECT
        experiment_group,

        COUNT(*) AS assigned_users,

        COUNT(*) FILTER (
            WHERE night_order_count > 0
        ) AS purchasing_users,

        COUNT(*) FILTER (
            WHERE night_order_count = 0
        ) AS zero_order_users,

        SUM(night_order_count) AS total_night_orders,

        SUM(night_order_count)
            / NULLIF(COUNT(*), 0)
            AS night_orders_per_assigned_user

    FROM customer_summary

    GROUP BY experiment_group
),

control_baseline AS (
    SELECT
        night_orders_per_assigned_user
            AS control_mean
    FROM group_summary
    WHERE experiment_group = 'control'
)

SELECT
    g.experiment_group,
    g.assigned_users,
    g.purchasing_users,
    g.zero_order_users,
    g.total_night_orders,
    g.night_orders_per_assigned_user,

    CASE
        WHEN g.experiment_group = 'free_delivery'
        THEN 100.0 * (
            g.night_orders_per_assigned_user
            - c.control_mean
        ) / NULLIF(c.control_mean, 0)

        ELSE 0.0
    END AS lift_vs_control_pct

FROM group_summary g

CROSS JOIN control_baseline c

ORDER BY g.experiment_group;
```

## Interpretation boundaries

- Q6 and Q7 use the official contribution definition.
- Q8 counts qualifying orders irrespective of distinct dates.
- Q9 measures refunded GMV as a percentage of delivered GMV.
- Q10 distinguishes raw duplicates from rows actually removed.
- Q12 reports descriptive experiment lift.
- Statistical significance has not been assessed.
- Monetary totals retain source precision before presentation.
