"""Local only. No private keys or row-level records leave DuckDB."""
import duckdb
from .data import DB, OUT, inventory
from .metrics import check

SQL = """
WITH raw AS (
 SELECT d.city_standardised city, d.customer_id, a.experiment_group arm,
        d.created_at_ist::date dt, hour(d.created_at_ist) h,
        d.gmv, d.discount, d.delivery_fee, d.delivered_minutes <= d.promised_minutes timely,
        c.rider_cost_per_order rider
 FROM core.delivered_orders d
 LEFT JOIN core.experiment_assignment a USING(customer_id)
 LEFT JOIN core.cost_rider_by_hour c ON hour(d.created_at_ist)=c.hour
 WHERE d.created_at_ist::date BETWEEN DATE '2026-09-28' AND DATE '2026-11-22'
), facts AS (
 SELECT *, if(h<4,'Night','Day') band, 1+((dt-DATE '2026-09-28')//7) wk FROM raw
), buyers AS (
 SELECT coalesce(city,'All') city, coalesce(band,'All') band, coalesce(wk,0) wk,
 coalesce(arm,'All') arm, customer_id, count(*) n, sum(gmv) gross,
 sum(discount) disc, sum(delivery_fee) fees, sum(rider) riders, sum(timely::int) ok,
 count(*) FILTER(WHERE arm IS NULL OR rider IS NULL OR timely IS NULL OR
 customer_id IS NULL OR city IS NULL OR gmv IS NULL OR discount IS NULL OR delivery_fee IS NULL) bad
 FROM facts GROUP BY customer_id,CUBE(city,band,wk,arm)
), totals AS (
 SELECT city,band,wk,arm,sum(n) orders,sum(gross) gmv,sum(disc) discounts,
 sum(fees) fees,sum(riders) riders,sum(ok) ontime,count(*) active,
 count(*) FILTER(WHERE n>=2) repeaters,sum(bad) bad FROM buyers GROUP BY ALL
), grid AS (
 SELECT DISTINCT s.city_standardised city,g.store_id,g.night_date::date dt,
 1+((g.night_date::date-DATE '2026-09-28')//7) wk
 FROM core.store_night_grid g JOIN core.stores s USING(store_id)
 WHERE g.night_date::date BETWEEN DATE '2026-09-28' AND DATE '2026-11-22'
), costs AS (
 SELECT coalesce(city,'All') city,coalesce(wk,0) wk,count(*)*2300 cost
 FROM grid GROUP BY CUBE(city,wk)
), allocations AS (
 SELECT t.city,t.wk,t.arm,c.cost*t.orders/all_orders.orders AS share
 FROM totals t JOIN costs c USING(city,wk)
 JOIN totals all_orders ON t.city=all_orders.city AND t.wk=all_orders.wk
 AND all_orders.band='Night' AND all_orders.arm='All'
 WHERE t.city<>'All' AND t.wk>0 AND t.band='Night' AND t.arm<>'All'
), shares AS (
 SELECT coalesce(city,'All') city, coalesce(wk,0) wk, arm,sum(share) allocated
 FROM allocations GROUP BY arm,CUBE(city,wk)
)
SELECT t.*, CASE WHEN band='Day' THEN 0 WHEN arm='All' THEN c.cost
 ELSE a.allocated END AS fixed
FROM totals t LEFT JOIN costs c USING(city,wk) LEFT JOIN shares a USING(city,wk,arm)
"""

def build(db):
    db.execute("SET TimeZone='Asia/Kolkata'")
    frame = db.sql(SQL).df()
    if frame.bad.sum() or frame.isna().any().any() or frame.active.min()<10:
        raise ValueError('Missing inputs or too few buyers. Inspect locally.')
    frame = frame.drop(columns='bad')
    frame['repeat_rate'] = frame.repeaters/frame.active
    frame['source']='Local DuckDB'
    return frame

if __name__=='__main__':
    inventory()
    with duckdb.connect(str(DB),read_only=True) as db:
        frame=build(db)
        if db.sql('select count(*) from core.delivered_orders').fetchall()[0][0] != 316981:
            raise ValueError('Delivered count changed')
    check(frame)
    temp=OUT.with_suffix('.tmp')
    frame.to_parquet(temp,index=False)
    temp.replace(OUT)
    print('Verified',len(frame),'aggregate selections',OUT)
