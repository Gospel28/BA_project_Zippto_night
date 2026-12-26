"""Local only. Builds the delivery-time exports used by the Operational Performance page.

Run: uv run python -m nightowl.build_operations
Reads the local database read-only and writes three aggregated files. No order, customer or rider identifiers leave
DuckDB, and every published group holds at least MIN_ORDERS orders. Totals must match the Stage 2 exports first.
- delivery_summary.parquet: one row per dashboard selection (city, hours, week, experiment group)
- delivery_shape.parquet:   orders by minutes before or after the promised time, per city and hour band
- delivery_groups.parquet:  stores, clock hours and store workload levels
"""
import duckdb
import pandas as pd

from .data import DB, KEY, OUT, ROOT, RUNS

STAGE2 = ROOT / 'reports' / 'eda' / RUNS['eda'] / 'operations'
THROUGHPUT = ROOT / 'reports' / 'scenarios' / RUNS['scenarios'] / 'operations' / 'historical_throughput_summary.csv'
MIN_ORDERS = 10
EARLIEST, LATEST = -8, 6          # minutes against the promise; the ends hold everything beyond them

FACTS = """
CREATE TEMP TABLE facts AS
SELECT d.city_standardised city, d.store_id store, hour(d.created_at_ist) h, d.created_at_ist::date dt,
 if(hour(d.created_at_ist)<4,'Night','Day') band, 1+((d.created_at_ist::date-DATE '2026-09-28')//7) wk,
 a.experiment_group arm, d.delivered_minutes m, d.promised_minutes p, d.delivered_minutes-d.promised_minutes gap
FROM core.delivered_orders d LEFT JOIN core.experiment_assignment a USING(customer_id)
WHERE d.created_at_ist::date BETWEEN DATE '2026-09-28' AND DATE '2026-11-22'
"""
# Same definitions as Stage 2: on time includes the promised minute; percentiles are interpolated
STATS = """count(*) orders, count(*) FILTER(WHERE gap>0) late,
 coalesce(sum(gap) FILTER(WHERE gap>0),0)::bigint late_minutes, avg(p) promised, avg(m) average,
 quantile_cont(m,.5) p50, quantile_cont(m,.9) p90, quantile_cont(m,.95) p95, quantile_cont(m,.99) p99"""


def build(db, throughput):
    db.execute("SET TimeZone='Asia/Kolkata'")
    db.execute(FACTS)
    if db.sql('SELECT count(*) FROM facts WHERE m IS NULL OR p IS NULL OR arm IS NULL OR store IS NULL').fetchall()[0][0]:
        raise ValueError('Missing delivery inputs. Inspect locally.')
    summary = db.sql(f"""SELECT coalesce(city,'All') city, coalesce(band,'All') band, coalesce(wk,0) wk,
        coalesce(arm,'All') arm, {STATS} FROM facts GROUP BY CUBE(city,band,wk,arm)""").df()
    shape = db.sql(f"""SELECT coalesce(city,'All') city, coalesce(band,'All') band, g gap, count(*) orders
        FROM (SELECT *, greatest({EARLIEST},least({LATEST},gap)) g FROM facts) GROUP BY g, CUBE(city,band)""").df()
    db.register('levels', throughput)
    groups = db.sql(f"""
        SELECT 'store' AS level, city, coalesce(band,'All') band, store name, {STATS} FROM facts GROUP BY city,store,CUBE(band)
        UNION ALL
        SELECT 'hour', coalesce(city,'All'), band, h::varchar, {STATS} FROM facts GROUP BY h,band,CUBE(city)
        UNION ALL
        SELECT 'workload', coalesce(city,'All'), 'Night', load, {STATS} FROM (
          SELECT f.*, CASE WHEN n>p95_hourly THEN 'above' WHEN n>median_hourly THEN 'busy' ELSE 'quiet' END load
          FROM (SELECT *, count(*) OVER(PARTITION BY store,dt,h) n FROM facts WHERE band='Night') f
          JOIN levels ON city=city_standardised) GROUP BY load,CUBE(city)""").df()
    return (summary.sort_values(KEY), shape.sort_values(['city', 'band', 'gap']),
            groups.sort_values(['level', 'city', 'band', 'name']))


def reconcile(summary, shape, groups):
    """Stop unless the exports agree with Stage 2, with the dashboard summary and with each other."""
    def same(actual, saved, what, tol=1e-6):
        if abs(float(actual) - float(saved)) > tol:
            raise ValueError(f'{what}: {actual} against saved {saved}')

    def against(row, saved, what):
        same(row.orders, saved.delivered_orders, what + ' orders')
        same(row.average, saved.avg_delivery_minutes, what + ' average')
        same(row.p95, saved.delivery_p95, what + ' 95th percentile')
        same(100 * (1 - row.late / row.orders), saved.on_time_pct, what + ' on-time share')
        same(row.late_minutes / row.late, saved.avg_delay_when_late, what + ' delay when late')

    s = summary.set_index(KEY)
    network = pd.read_csv(STAGE2 / 'delivery_performance.csv').set_index(['launch_period', 'time_period'])
    for band in ('Night', 'Day'):
        row, saved = s.loc[('All', band, 0, 'All')], network.loc[('Post-launch', band)]
        against(row, saved, band)
        for mine, theirs in (('p50', 'median_delivery_minutes'), ('p90', 'delivery_p90'), ('p99', 'delivery_p99')):
            same(row[mine], saved[theirs], f'{band} {mine}')
    for r in pd.read_csv(STAGE2 / 'city_delivery.csv').itertuples():
        against(s.loc[(r.city_standardised, r.time_period, 0, 'All')], r, f'{r.city_standardised} {r.time_period}')
    g = groups.set_index(['level', 'city', 'band', 'name'])
    for r in pd.read_csv(STAGE2 / 'night_delivery_hour.csv').itertuples():
        against(g.loc[('hour', 'All', 'Night', str(r.order_hour))], r, f'hour {r.order_hour}')
    for r in pd.read_csv(STAGE2 / 'store_night_performance.csv').itertuples():
        row = g.loc[('store', r.city_standardised, 'Night', r.store_id)]
        same(row.orders, r.total_orders, r.store_id + ' orders')
        same(100 * (1 - row.late / row.orders), r.on_time_pct, r.store_id + ' on-time share')
    main = pd.read_parquet(OUT).set_index(KEY)
    if len(s) != 405 or not s.index.sort_values().equals(main.index.sort_values()):
        raise ValueError('Selections differ from summary.parquet')
    joined = s.join(main[['orders', 'ontime']].add_suffix('_main'))
    if (joined.orders != joined.orders_main).any() or (joined.orders - joined.late != joined.ontime_main).any():
        raise ValueError('Orders or on-time counts differ from summary.parquet')
    for (city, band), d in shape.groupby(['city', 'band']):
        row = s.loc[(city, band, 0, 'All')]
        same(d.orders.sum(), row.orders, f'{city} {band} distribution')
        same(d[d.gap > 0].orders.sum(), row.late, f'{city} {band} late distribution')
    for level, d in groups[groups.city != 'All'].groupby(['level', 'band']):
        same(d.orders.sum(), s.loc[('All', level[1], 0, 'All')].orders, f'{level} total')
    smallest = min(summary.orders.min(), shape.orders.min(), groups.orders.min())
    if smallest < MIN_ORDERS:
        raise ValueError(f'A published group has only {smallest} orders')


if __name__ == '__main__':
    with duckdb.connect(str(DB), read_only=True) as con:
        frames = build(con, pd.read_csv(THROUGHPUT)[['city_standardised', 'median_hourly', 'p95_hourly']])
    reconcile(*frames)
    for name, frame in zip(('delivery_summary', 'delivery_shape', 'delivery_groups'), frames):
        path = OUT.with_name(name + '.parquet')
        temp = path.with_suffix('.tmp')
        frame.reset_index(drop=True).to_parquet(temp, index=False)
        temp.replace(path)
        print('Reconciled with Stage 2:', path.name, len(frame), 'rows')
