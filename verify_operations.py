"""Priority 2 checks. Run: uv run python verify_operations.py [calc | app]   (default: both)

Parts of calc can also run on their own, at the same time: data | risk | screen.
calc  delivery exports against Stage 2; workload, service risk and plan screening against Stage 8.
app   opens the new panels and checks that neutral settings leave every earlier result unchanged.
Expected figures are read from the saved Stage 2 and Stage 8 exports or worked out a second way.
"""
import io
import re
import sys

import numpy as np
import pandas as pd
from scipy.stats import chi2

from nightowl import delivery as D
from nightowl import feasibility as F
from nightowl import scenario as S
from nightowl.build_operations import MIN_ORDERS, reconcile
from nightowl.data import OUT, ROOT, read
from nightowl.metrics import calculate
from nightowl.model import CITIES

S8 = S.STAGE8
passed = 0


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def near(actual, saved, what, tol=.01):
    ok(abs(float(actual) - float(saved)) <= tol, f'{what}: {actual} against {saved}')


data = calculate(read())
base = S.base_of(data)


def calc_delivery():
    frames = [pd.read_parquet(OUT.with_name(f'delivery_{n}.parquet')) for n in ('summary', 'shape', 'groups')]
    reconcile(*frames)                     # Stage 2 network, city, hour and store tables, and summary.parquet
    ok(True, 'exports reconcile')
    for f in frames:
        ok(f.orders.min() >= MIN_ORDERS and not f.isna().any().any(), 'no small or incomplete groups')
        ok(not {'order_id', 'customer_id', 'rider_id'} & set(f.columns), 'no identifiers')
    for r in frames[0].itertuples():
        ok(r.p50 <= r.p90 <= r.p95 <= r.p99 and 0 < r.late < r.orders, 'percentiles are ordered')
    # Chi-square test against the textbook formula
    for level, city, band in (('store', 'All', 'Night'), ('hour', 'Mumbai', 'Night'), ('workload', 'All', 'Night'), ('hour', 'All', 'Day')):
        d = D.groups(level, city, band).reset_index(drop=True)
        rate = d.late.sum() / d.orders.sum()
        stat = ((d.late - d.orders * rate) ** 2 / (d.orders * rate * (1 - rate))).sum()
        near(D.compare(d)['p'], chi2.sf(stat, len(d) - 1), f'{level} {city} p-value', 1e-9)
    cities = data.query("city!='All' and band=='Night' and wk==0 and arm=='All'")
    x = D.compare(cities.assign(late=cities.orders - cities.ontime))
    ok(not x['reliable'] and x['gap'] < 1, 'night cities do not differ reliably')
    ok(D.compare(D.groups('hour', 'Mumbai', 'Night'))['reliable'], 'a real difference is still detected')
    d = D.with_interval(pd.DataFrame({'orders': [100], 'late': [20]})).iloc[0]
    near(d.low, .7112, 'Wilson interval low', 1e-3), near(d.high, .8666, 'Wilson interval high', 1e-3)


def calc_workload():
    hist = pd.read_csv(S8 / 'operations' / 'historical_store_hour_throughput.csv')
    saved = pd.read_csv(S8 / 'operations' / 'historical_throughput_summary.csv').set_index('city_standardised')
    town = pd.read_csv(S8 / 'decisions' / 'city_stress_tests.csv', dtype={'configuration': str})
    for c, d in hist.groupby('city_standardised'):
        ok(len(d) == 896, c + ' store-hours')
        near(d.orders.quantile(.95), saved.p95_hourly[c], c + ' historical peak workload', 1e-9)
        near(d.orders.max(), saved.historical_peak[c], c + ' highest hour', 1e-9)
    for r in town[town.stress_case.isin(S.CASES.values())].itertuples():
        outlook = next(k for k, v in S.CASES.items() if v == r.stress_case)
        w = F.workload(S.run(base, S.plan_of('t', r.configuration, r.fee), outlook)).set_index('city').loc[r.city]
        near(w.busiest, r.estimated_peak, f'{r.configuration} {r.city} busiest hour', 1e-9)
        ok((w.status != 'Within historical peak workload', 'highest' in w.status) == (r.above_p95, r.beyond_peak), f'{r.configuration} {r.city} status')
        h = hist[hist.city_standardised == r.city].orders
        near(w.past_above, (h > saved.p95_hourly[r.city]).mean(), 'past exceedance', 1e-12)
        near(w.plan_above, (h * w.average / saved.mean_hourly[r.city] > saved.p95_hourly[r.city]).mean(), 'plan exceedance', 1e-12)
    # At exactly the recorded workload, the scaled share equals the recorded share
    w = F.workload(S.run(base, S.TODAY_PLAN, forecast=False))
    ok(np.allclose(w.past_above, w.plan_above) and np.allclose(w.average, [saved.mean_hourly[c] for c in w.city]), 'neutral workload replay')


def calc_risk():
    for plan in (S.RECOMMENDED_PLAN, S.TODAY_PLAN, S.plan_of('t', '3223', 35), S.plan_of('t', '3333', 40, response=.9)):
        for o in S.CASES:
            for forecast in (True, False):
                plain, neutral = S.run(base, plan, o, forecast=forecast), S.run(base, plan, o, forecast=forecast, loss=0.0, cost=0.0)
                ok(plain.equals(neutral), 'neutral inputs change nothing')
                x = S.totals(plain)
                ok(F.with_risk(x) == x['variable'] - x['fixed'], 'neutral closed form')
                for loss, cost in ((.05, 0), (0, 7), (.12, 9), (.2, 20)):
                    near(F.with_risk(x, loss, cost), S.run(base, plan, o, forecast=forecast, loss=loss, cost=cost).scenario.sum(), 'closed form')
                    lim = F.risk_limits(x, loss, cost)
                    if lim['max_loss'] is not None:
                        near(F.with_risk(x, lim['max_loss'], cost), 0, 'loss limit')
                        ok(F.with_risk(x, F.down(100 * lim['max_loss'], 1) / 100, cost) >= -.01, 'shown loss limit is safe')
                    else:
                        ok(F.with_risk(x, 0, cost) < 0, 'no room for losses')
                    if lim['max_cost'] is not None:
                        near(F.with_risk(x, loss, lim['max_cost']), 0, 'cost limit')
                        near(lim['budget'], F.with_risk(x, loss, 0), 'budget')
                    else:
                        ok(F.with_risk(x, loss, 0) < 0, 'no room for cost')
    # Adding the Cautious service loss and cost to a case without them gives the saved Conservative row: applied once, not twice
    a, net = S.assumptions('Cautious'), pd.read_csv(S8 / 'decisions' / 'network_stress_tests.csv', dtype={'configuration': str})
    f = S.factors(S.RECOMMENDED_PLAN, 'Cautious', loss=.1, cost=3)
    near(f['service_retention'], a.service * .9, 'further loss multiplies the existing loss', 1e-12)
    near(f['extra_cost'], a.extra + 3, 'further cost adds to the existing cost', 1e-12)
    saved = net[(net.configuration == '3333') & (net.fee == 35)].set_index('stress_case').net_contribution
    near(S.run(base, S.RECOMMENDED_PLAN, 'Cautious').scenario.sum(), saved['Conservative'], 'existing losses stay as Stage 8 set them')
    # Stage 8 combined grid: 5% service loss with an extra cost per order
    for city in CITIES:
        g = pd.read_parquet(S8 / 'combined' / f'combined_{city}.parquet', filters=[('forecast_case', '==', 'Base'), ('stores', '==', 3), ('fee', '==', 35),
                            ('window', '==', '00-04'), ('rider_cost', '==', 58), ('discount', '==', 0), ('basket_change', '==', 0.0), ('price_response', '==', .95)])
        g = g[(g.retention == .95) & (g.avoidable == .75)]
        ok(g.service_retention.nunique() > 1 and g.extra_cost.nunique() > 1, city + ' grid has service cases')
        for r in g.itertuples():
            t = S.run(base, S.RECOMMENDED_PLAN, loss=1 - r.service_retention, cost=r.extra_cost).set_index('city')
            near(t.scenario[city], r.net_contribution, f'{city} service {r.service_retention} cost {r.extra_cost}')


def calc_screen():
    d = F.screen(base)
    ok(len(d) == 1024 and not d.duplicated(['sites', 'fee']).any(), 'every operating plan screened once')
    for r in d.itertuples():
        for o, value in (('Expected', r.expected), ('Cautious', r.cautious), ('Optimistic', r.optimistic)):
            x = S.totals(S.run(base, S.plan_of('t', r.sites, r.fee), o))
            near(value, x['scenario'], f'{r.sites} {r.fee} {o}')
            if o == 'Expected':
                ok(r.above == x['above_peak'] and r.break_even == x['break_even'], f'{r.sites} {r.fee} workload')
                ok(r.passes == (x['scenario'] > 0 and not x['above_peak']) == (r.result == 'Qualifies'), f'{r.sites} {r.fee} rule')
    ok(d.expected.is_monotonic_decreasing, 'ordered by Expected contribution')
    m = pd.read_csv(S8 / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
    x = d.assign(code=[''.join(map(str, s)) for s in d.sites]).set_index(['code', 'fee'])
    for r in m.itertuples():
        row = x.loc[(r.configuration, r.fee)]
        near(row.expected, r.net_contribution, f'{r.configuration} {r.fee} Stage 8')
        ok(len(row.above) == r.cities_above_p95, f'{r.configuration} {r.fee} Stage 8 workload')
    # Independent rebuild of the ₹35 set-ups from the Stage 8 combined grid
    grid = {}
    for city in CITIES:
        g = pd.read_parquet(S8 / 'combined' / f'combined_{city}.parquet', filters=[('forecast_case', '==', 'Base'), ('fee', '==', 35), ('window', '==', '00-04'),
            ('rider_cost', '==', 58), ('discount', '==', 0), ('basket_change', '==', 0.0), ('extra_cost', '==', 0), ('service_retention', '==', 1.0),
            ('price_response', '==', .95)])
        for r in g.itertuples():               # with 4 stores nothing closes, so Stage 8 keeps one row at 100%
            if (r.stores < 4 and r.retention == .95 and r.avoidable == .75) or (r.stores == 4 and r.retention == 1):
                grid[city, r.stores] = r
    found = [all((c, n) in grid for c, n in zip(CITIES, s)) for s in x.loc[(slice(None), 35), :].sites]
    checked = 0
    for (code, fee), row in x[x.index.get_level_values(1) == 35].iterrows():
        keys = list(zip(CITIES, row.sites))
        if all(k in grid for k in keys):
            near(row.expected, sum(grid[k].net_contribution for k in keys), code + ' combined grid')
            ok(row.above == [k[0] for k in keys if grid[k].above_p95], code + ' combined grid workload')
            checked += 1
    ok(checked == len(found) == 256, f'combined grid covers {checked} of {len(found)} operating plans at ₹35')
    print(f'  combined Stage 8 grid confirms {checked} of {len(found)} operating plans at ₹35')
    ok(d[d.passes].iloc[0].sites == (3, 3, 3, 3) and d[d.passes].iloc[0].fee == 35, 'recommended plan leads those that pass')


def calc_wording():
    for name in ('views/operations.py', 'views/planning.py', 'delivery.py', 'feasibility.py', 'explain.py', 'executive.py'):
        text = (ROOT / 'nightowl' / name).read_text(encoding='utf-8-sig').lower()
        for phrase in ('start with <b>', 'check rider supply', 'dispatch delays', 'where to act', 'maximum capacity', 'guaranteed', 'will hold',
                       'safe capacity', 'weighted score'):
            ok(phrase not in text, f'"{phrase}" in {name}')


def app():
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from nightowl.ui import lakh, money, signed
    from nightowl.views.planning import VIEWS
    files, button = {}, st.download_button

    def capture(label, data=None, file_name=None, *a, **k):
        files[file_name] = data
        return button(label, data, file_name, *a, **k)
    st.download_button = capture
    at = AppTest.from_file(str(ROOT / 'streamlit_app.py'), default_timeout=60)

    def run(step):
        step.run()
        ok(not at.exception and not at.error, f'page error: {[e.value for e in at.exception]}')

    def page():
        return ' '.join(e.proto.body for e in at.get('html')) + ' '.join(c.value for c in [*at.caption, *at.subheader])

    def cards():
        return {m.label: m.value for m in at.metric}

    def csv(name):
        return pd.read_csv(io.BytesIO(files[name]))

    # Operational Performance under several filters
    run(at)
    ok('5 of 1,024 operating plans pass both checks' in page(), 'Overview screening line')
    run(at.sidebar.radio[0].set_value('Operational Performance'))
    c = cards()
    ok((c['Delivered on time'], c['Late orders'], c['Typical delivery time'], c['Late-order delay']) == ('80.31%', '5,777', '13 min', '2.5 min'), f'cards {c}')
    ok('No reliable difference between cities' in page() and 'Where to act' not in page(), 'no city is singled out')
    for by in ('store', 'hour'):
        run(at.radio(key='ops_compare').set_value(by))
        ok(f'No reliable difference between {by}s' in page(), by + ' comparison')
        ok(csv(f'on_time_by_{by}.csv').orders.sum() == 29343, by + ' file')
    run(at.selectbox(key='filter_city').set_value('Mumbai'))
    ok('Hours differ' in page() and 'not why' in page(), 'a reliable difference is reported without a cause')
    for key, values in (('band', ('Day', 'All', 'Night')), ('wk', (3, 0)), ('arm', ('control', 'All')), ('city', ('All',))):
        for v in values:
            run(at.selectbox(key='filter_' + key).set_value(v))
    for key, v in (('city', 'Gurugram'), ('band', 'Day'), ('wk', 2), ('arm', 'control')):
        run(at.selectbox(key='filter_' + key).set_value(v))
    ok(at.radio(key='ops_compare').options == ['Stores', 'Hours'], 'single selection still compares stores and hours')

    # Simulator panels
    run(at.sidebar.radio[0].set_value('Interactive Decision Simulator'))
    ok(at.radio(key='sim_view').value == VIEWS[0], 'opens on the earlier view')
    run(at.sidebar.radio[0].set_value('Executive Overview'))
    run(at.button(key='open_plan').click())
    before = cards()
    file = csv('scenario.csv')
    run(at.radio(key='sim_view').set_value(VIEWS[1]))
    ok('All cities remain within their historical peak workload; Bengaluru is highest at 97%' in page() and 'peaks become more frequent' in page(), 'workload finding')
    ok('not a measured capacity' in page() and 'cannot show whether delivery times would hold' in page(), 'benchmark caveat')
    f = csv('store_workload.csv').set_index('city')
    near(f.busiest_hour_orders_per_store['Bengaluru'], file.set_index('city').busiest_hour['Bengaluru'], 'workload file', 1e-9)
    run(at.radio(key='sim_outlook').set_value('Optimistic'))
    ok('Fails the workload check' in page(), 'high demand fails the check')
    run(at.radio(key='sim_outlook').set_value('Expected'))

    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    x = S.totals(S.run(base, S.RECOMMENDED_PLAN))
    c = cards()
    ok(all(c[k] == before[k] for k in before), 'main result is unchanged')
    ok((c['Contribution with these risks'], c['Break-even order loss'], c['Maximum extra cost per order'], c['Maximum extra cost, total'])
       == (lakh(x['scenario']), '5.5%', money(4.02), money(49416, 0)), f'neutral risk cards {c}')
    run(at.slider(key='risk_loss').set_value(3))
    run(at.slider(key='risk_cost').set_value(1))
    want = S.run(base, S.RECOMMENDED_PLAN, loss=.03, cost=1).scenario.sum()
    c = cards()
    ok(c['Contribution with these risks'] == lakh(want) and all(c[k] == before[k] for k in before), 'risk result, main result untouched')
    grid = csv('service_risk.csv').set_index(['further_orders_lost_pct', 'further_cost_per_order']).contribution
    near(grid[0, 0], x['scenario'], 'grid origin'), near(grid[10, 6], S.run(base, S.RECOMMENDED_PLAN, loss=.1, cost=6).scenario.sum(), 'grid cell')
    run(at.slider(key='risk_loss').set_value(10))
    ok('Contribution falls below zero' in page(), 'loss is stated')
    run(at.radio(key='sim_outlook').set_value('Cautious'))
    ok('5% lost to slower delivery, ₹5 extra cost per order' in page() and 'No tolerance for service problems' in page(), 'existing service losses are named')
    ok(cards()['Break-even order loss'] == 'None', 'no room when already negative')
    run(at.radio(key='sim_outlook').set_value('Expected'))
    run(at.slider(key=S.RECOMMENDED + 'Expectedckeep').set_value(0))
    run(at.slider(key=S.RECOMMENDED + 'hours').set_value(2))
    for v in VIEWS[1:]:
        run(at.radio(key='sim_view').set_value(v))
    run(at.radio(key='sim_period').set_value('Last 8 weeks (recorded)'))

    # Screening, from the Overview and back into the Simulator
    run(at.sidebar.radio[0].set_value('Executive Overview'))
    run(at.button(key='open_screen').click())
    ok(at.radio(key='sim_view').value == VIEWS[3] and cards()['Selected plan'] == before['Selected plan'], 'Overview opens the screening')
    c, d = cards(), F.screen(base)
    ok((c['Operating plans screened'], c['Pass both checks'], c['Positive contribution'], c['Within historical peak workload'])
       == ('1,024', str(d.passes.sum()), str(d.positive.sum()), str(d.within.sum())), f'screening cards {c}')
    text = page()
    for r in d[d.passes].itertuples():
        ok(signed(r.expected) in text and signed(r.cautious) in text, 'both outlooks are shown')
    ok('All 5 lose money in the Cautious case' in text and 'not proven' in text and 'not been tested on customers' in text, 'limits are stated')
    ok(len(at.dataframe[0].value) == 1024 - d.passes.sum() and at.dataframe[0].value['Reason for rejection'].str.len().min() > 10, 'rejected operating plans have a reason')
    ok(len(csv('plan_screening.csv')) == 1024, 'screening file')
    for reason in at.selectbox(key='screen_reason').options:
        ok(re.search(r'· [\d,]+$', reason), 'reason shows a count')
    run(at.selectbox(key='screen_reason').set_value('Projected loss'))
    ok(set(d[~d.positive & d.within].stores) >= set(at.dataframe[0].value['Total stores']), 'reason filter')
    run(at.selectbox(key='screen_pick').set_value(1))
    run(at.button(key='screen_open').click())
    ok(at.radio(key='sim_view').value == VIEWS[0] and cards()['Selected plan'] == lakh(d[d.passes].iloc[1].expected), 'a screened plan opens with the same figure')
    pages = at.sidebar.radio[0].options
    ok(len(pages) == 8, 'eight pages')


if __name__ == '__main__':
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    PARTS = {'data': (calc_delivery, calc_workload, calc_wording), 'risk': (calc_risk,), 'screen': (calc_screen,)}
    if part not in ('all', 'calc', 'app', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, checks in PARTS.items():
        if part in ('calc', 'all', name):
            for check in checks:
                check()
    if part in ('app', 'all'):
        app()
    print(f'PASS · {part} · {passed} operations and planning checks')
