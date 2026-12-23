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
