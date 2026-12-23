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
