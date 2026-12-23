import duckdb
from streamlit.testing.v1 import AppTest
from nightowl.build import build
from nightowl.data import read,OUT
from nightowl.metrics import select,calculate,check
from nightowl.model import simulate,PRESETS
import pandas as pd

with duckdb.connect() as db:
    db.execute("""
    create schema core;
    create table core.delivered_orders as select 'X' city_standardised,i customer_id,
      timestamptz '2026-09-27 19:00:00+00' created_at_ist, 500 gmv,0 discount,25 delivery_fee,
      15 delivered_minutes,15 promised_minutes from range(20) t(i);
    create table core.experiment_assignment as select i customer_id,if(i<10,'A','B') experiment_group from range(20) t(i);
    create table core.cost_rider_by_hour as select 0 as "hour",58 rider_cost_per_order;
    create table core.store_night_grid as select 1 store_id,unnest([date '2026-09-28',date '2026-09-29']) night_date;
    create table core.stores as select 1 store_id,'X' city_standardised;
    """)
    sample=build(db)
    assert select(sample).iloc[0].fixed==4600
    assert select(sample,arm='B').iloc[0].fixed==2300
    assert select(sample,band='Day').empty
    assert select(sample).iloc[0].ontime==20
    assert select(sample).iloc[0].repeat_rate==0

raw=read()
check(raw)
d=calculate(raw)
base=d.query("city!='All' and band=='Night' and wk==0 and arm=='All'").set_index('city').join(pd.read_csv(OUT.with_name('screen.csv')).set_index('city'))
for name,(counts,fee) in PRESETS.items():
    t=simulate(base,list(map(int,counts)),fee,29343,56)
    expected=base.cm.sum()+(16-sum(map(int,counts)))*2300*56
    if fee is not None:
        expected+=fee*29343-base.fees.sum()
    assert abs(t.scenario.sum()-expected)<.005
    print(name,round(t.scenario.sum(),2))
a=AppTest.from_file(str(OUT.parents[1]/'streamlit_app.py'),default_timeout=20).run()
assert not a.exception
for key,val in zip(['city','band','wk','arm'],['Mumbai','Day',2,'control']):
    a.selectbox(key='filter_'+key).set_value(val).run()
    assert not a.exception
r=select(d,'Mumbai','Day',2,'control').iloc[0]
assert a.metric[0].value==f'{r.orders:,.0f}'
for page in a.sidebar.radio[0].options:
    a.sidebar.radio[0].set_value(page).run()
    assert not a.exception and not a.error,page
print('PASS · SQL fixture, filters, financial totals, preset arithmetic and seven pages')
