"""Financial consistency checks. Run: uv run python verify_financials.py [calc | app]   (default: both)

calc  compares the shared calculation with the saved full-precision Stage 7 and Stage 8 exports.
app   opens the dashboard and checks that Overview, Compare Plans, Simulator and downloads agree.
Expected figures are always read from the saved exports, never typed in here, except the acceptance
figures agreed in review, which are checked against those exports as well.
"""
import io
import json
import math
import re
import sys

import pandas as pd

from nightowl import scenario as S
from nightowl.data import OUT, ROOT, RUNS, read
from nightowl.metrics import calculate, check, select
from nightowl.model import CITIES, PRESETS, simulate
from nightowl.views.forecast import RANGE

S7 = ROOT / 'reports' / 'forecasting' / RUNS['forecasting']
S8 = S.STAGE8
RUPEE = .01
passed = 0


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def near(actual, saved, what, tol=RUPEE):
    ok(abs(float(actual) - float(saved)) <= tol, f'{what}: {actual} vs saved {saved}')


raw = read()
data = calculate(raw)
base = S.base_of(data)
net = pd.read_csv(S8 / 'decisions' / 'network_stress_tests.csv', dtype={'configuration': str}).set_index(
    ['configuration', 'fee', 'stress_case'])
town = pd.read_csv(S8 / 'decisions' / 'city_stress_tests.csv', dtype={'configuration': str}).set_index(
    ['configuration', 'fee', 'stress_case', 'city'])
CONFIGS = sorted(net.index.get_level_values(0).unique())
baseline = pd.read_csv(S8 / 'baseline' / 'city_baseline_full_precision.csv').set_index('city')


def plan(code, fee, **k):
    return S.plan_of('test', code, fee, **k)


def matches(t, code, fee, case, days=28):
    """Compare one simulated plan with the saved Stage 8 network and city rows."""
    x, n, name = S.totals(t), net.loc[(code, fee, case)], f'{code} ₹{fee} {case}'
    near(x['orders'], n.orders, name + ' orders', 1e-6)
    near(x['scenario'], n.net_contribution, name + ' contribution')
    near(x['fixed'], n.fixed_cost, name + ' store costs')
    near(x['variable'], n.variable_contribution, name + ' variable contribution')
    near(x['unit'], n.variable_cm, name + ' per order', 1e-9)
    ok(x['break_even'] == n.break_even_orders, name + ' break-even')
    ok(len(x['above_peak']) == n.cities_above_p95 and len(x['beyond_highest']) == n.cities_beyond_peak, name + ' capacity')
    near(t.variable.sum() - t.fixed.sum(), t.scenario.sum(), name + ' totals reconcile')
    for r in t.itertuples():
        c = town.loc[(code, fee, case, r.city)]
        near(r.orders, c.orders, f'{name} {r.city} orders', 1e-6)
        near(r.scenario, c.net_contribution, f'{name} {r.city} contribution')
        near(r.busiest_hour, c.estimated_peak, f'{name} {r.city} busiest hour', 1e-9)
        ok((r.exceeds_p95, r.beyond_peak) == (c.above_p95, c.beyond_peak), f'{name} {r.city} capacity flags')


def calc():
    # Inputs: Stage 7 forecast = Stage 8 allocation = dashboard configuration
    c = S.config()
    s7 = pd.read_csv(S7 / 'forecasts' / 'city_forecast_summary.csv').set_index('city').forecast_orders
    for city, whole in {'Bengaluru': 4877, 'Gurugram': 2456, 'Hyderabad': 2340, 'Mumbai': 4437}.items():
        near(c['city_demand'][city], s7[city], city + ' Stage 7 demand', 1e-9)
        near(c['city_demand'][city], baseline.orders[city], city + ' Stage 8 demand', 1e-9)
        near(s7[city], whole, city + ' reviewed demand', 1e-9)
        near((base.cm[city] + base.fixed[city]) / base.orders[city], baseline.variable_cm_per_order[city], city + ' per order', 1e-9)
    ok(list(RANGE.values()) == [S.assumptions(o).demand for o in ('Cautious', 'Expected', 'Optimistic')], 'forecast page demand')

    # Every comparable Stage 8 configuration, fee and outlook through the shared calculation
    for code in CONFIGS:
        for fee in (25, 35):
            for outlook, case in S.CASES.items():
                matches(S.run(base, plan(code, fee), outlook), code, fee, case)
            # The four stress cases with no outlook, through the same engine
            for case, a in c['stress'].drop(list(S.CASES.values())).iterrows():
                sites = [int(x) for x in code]
                matches(simulate(base, sites, fee, a.demand, 28, {k: a.retention if n < 4 else 1 for k, n in zip(CITIES, sites)},
                                 avoid=a.avoidable, city_demand=c['city_demand'], extra_cost=a.extra,
                                 policy_factor=1 + a.transfer * (c['paid_ratio'] - 1), service_retention=a.service,
                                 price_response=a.response35 if fee == 35 else 1, throughput=c['throughput'][4]), code, fee, case)

    # Acceptance figures from the review
    x = S.totals(S.run(base, S.RECOMMENDED_PLAN))
    ok((round(x['orders'], 2), round(x['scenario'], 2), x['break_even'], round(x['fixed'], 2), round(x['baseline'], 2))
       == (12292.14, 49416.37, 11608, 837200, -343192.89), f'recommended plan {x}')
    ok(round(S.totals(S.run(base, plan('3223', 35), 'Cautious'))['scenario']) == -129796, '3223 Cautious')
    m = pd.read_csv(S8 / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str}).set_index(['configuration', 'fee'])
    lim = S.limits(x, S.RECOMMENDED_PLAN, base)
    near(lim['min_avoidable'], m.loc[('3333', 35)].minimum_avoidable_fraction, 'minimum cost saving', 1e-9)
    near(S.totals(S.run(base, S.RECOMMENDED_PLAN, keep=1 - lim['max_closure_loss']))['scenario'], 0, 'closure-loss limit', .05)
    ok(S.totals(S.run(base, S.RECOMMENDED_PLAN, volume=lim['min_demand']))['scenario'] >= 0 >
       S.totals(S.run(base, S.RECOMMENDED_PLAN, volume=lim['min_demand'] - 1))['scenario'], 'minimum demand limit')

    # Baseline: independent of fee, stores, costs and hours; city totals reconcile
    for p in (plan('4444', None), plan('3333', 35), plan('2222', 0), plan('3223', 45, rider=9, discount=20, hours=2, response=.9)):
        t = S.run(base, p)
        near(t.baseline.sum(), baseline.net_contribution.sum(), 'baseline')
        for r in t.itertuples():
            near(r.baseline, baseline.net_contribution[r.city], r.city + ' baseline')
    for outlook in S.CASES:
        near(S.run(base, S.TODAY_PLAN, outlook).improvement.sum(), 0, 'today is unchanged in ' + outlook, 1e-6)

    # Each factor applied exactly once
    for outlook in S.CASES:
        for fee, response in ((0, None), (25, None), (35, None), (40, .8)):
            p = plan('3443', fee, response=response)
            f, t = S.factors(p, outlook), S.run(base, p, outlook)
            for r in t.itertuples():
                demand = S.assumptions(outlook).demand * c['city_demand'][r.city] / sum(c['city_demand'].values())
                expected = demand * f['policy_factor'] * f['price_response'] * f['service_retention'] * (f['retention'] if r.stores < 4 else 1)
                near(r.orders, expected, f'{outlook} ₹{fee} {r.city} factors', 1e-6)

    # Fee and operating-hour reference tables (Stage 8C and 8D)
    fees = pd.read_csv(S8 / 'pricing' / 'delivery_fee_reference_comparison.csv').set_index('delivery_fee')
    for fee in (0, 15, 25, 45):
        y = S.totals(S.run(base, plan('4444', fee, response=1)))
        near(y['orders'], fees.orders[fee], f'₹{fee} orders', 1e-6)
        near(y['scenario'], fees.net_contribution[fee], f'₹{fee} contribution')
    windows = pd.read_csv(S8 / 'operations' / 'operating_window_economics.csv').set_index('window')
    for hours, window in S.WINDOWS.items():
        y = S.totals(S.run(base, plan('4444', 25, hours=hours)))
        near(y['orders'], windows.orders[window], window + ' orders', 1e-6)
        near(y['scenario'], windows.net_contribution[window], window + ' contribution')

    # Combined grid (Stage 8E): basket, discount, rider pay, extra cost, service and a shorter night together
    t = S.run(base, plan('3333', 35, rider=-3, basket=1.05, discount=10, hours=3)).set_index('city')
    for city in CITIES:
        g = pd.read_parquet(S8 / 'combined' / f'combined_{city}.parquet', filters=[
            ('forecast_case', '==', 'Base'), ('stores', '==', 3), ('fee', '==', 35), ('window', '==', '00-03'), ('rider_cost', '==', 55)])
        g = g[(g.discount == 10) & (g.basket_change == .05) & (g.extra_cost == 0) & (g.service_retention == 1)
              & (g.retention == .95) & (g.avoidable == .75) & (g.price_response == .95)]
        ok(len(g) == 1, city + ' combined row')
        g = g.iloc[0]
        near(t.scenario[city], g.net_contribution, city + ' combined contribution')
        near(t.improvement[city], g.incremental_contribution, city + ' combined improvement')
        near(t.busiest_hour[city], g.estimated_peak, city + ' combined busiest hour', 1e-9)
        ok((t.exceeds_p95[city], t.beyond_peak[city]) == (g.above_p95, g.beyond_peak), city + ' combined capacity')

    # Historical benchmarks: neutral defaults and the 56-night replay still give the recorded loss
    check(raw)
    n = select(data).iloc[0]
    near(simulate(base, [4] * 4, None, n.orders, 56).scenario.sum(), n.cm, 'neutral default benchmark')
    near(S.run(base, S.TODAY_PLAN, forecast=False).scenario.sum(), n.cm, 'recorded replay')
    near(S.run(base, S.RECOMMENDED_PLAN, forecast=False).baseline.sum(), n.cm, 'recorded baseline')

    # Edge cases
    x = S.totals(S.run(base, S.RECOMMENDED_PLAN, volume=0))
    ok(x['orders'] == 0 and x['scenario'] == -x['fixed'] and x['break_even'] is None and not x['above_peak'], 'zero demand')
    x = S.totals(S.run(base, S.RECOMMENDED_PLAN, keep=0))
    ok(x['orders'] == 0 and math.isclose(x['scenario'], -x['fixed']), 'no demand retained')
    x = S.totals(S.run(base, plan('4444', 0, rider=50)))
    ok(x['unit'] < 0 and x['break_even'] is None, 'non-positive earnings per order')

    # Custom fees: user response required and labelled, never interpolated, validated fees never overridden
    ok(S.config()['validated_fees'] == [0, 25, 35] and not S.is_custom(None), 'validated fees')
    for fee in range(5, 61, 5):
        p = plan('3333', fee, response=.7)
        if fee in (25, 35):
            ok(p['response'] is None, f'₹{fee} ignores a user response')
        else:
            ok(p['response'] == .7 and S.demand_effect(fee, 'Expected', .7)[1] == .7, f'₹{fee} uses the user response')
            ok('not validated' in S.fee_basis(fee) and 'hypothetical assumption' in S.describe_fee(fee, 'Expected', .7), f'₹{fee} is labelled')
    effect = [math.prod(S.demand_effect(fee, 'Expected')) for fee in S.config()['validated_fees']]
    ok(effect == sorted(effect, reverse=True), 'a higher fee never adds orders')
    calc_untested_fees()
    calc_improvement()

    # No expected result typed into the dashboard, and no retired wording
    code = {p: p.read_text(encoding='utf-8-sig') for p in [*(ROOT / 'nightowl').rglob('*.py'), ROOT / 'streamlit_app.py']}
    for path, text in code.items():
        ok(not re.search(r'49[,_]?416|12[,_]?292|11[,_]?608|343[,_]?192|129[,_]?796|837[,_]?200', text), f'typed-in result in {path.name}')
        for phrase in ('every night order loses', 'on every order', 'lose money on every', 'expected profit', 'makes money',
                       'worst case', 'best case', 'guaranteed profit', 'after all costs', 'why the overview shows less',
                       'why the recommended plan shows more'):
            if path.name != 'ask.py' or phrase == 'after all costs':
                ok(phrase not in text.lower(), f'"{phrase}" in {path.name}')


def refuses(call, what):
    try:
        call()
    except ValueError:
        return ok(True, what)
    ok(False, what)


def calc_untested_fees():
    """The calculation has no response of its own for an untested fee (the Simulator states one), and correct thresholds."""
    ok(not hasattr(S, 'starting_response'), 'no starting value for untested fees')
    for fee in (5, 10, 15, 20, 30, 40, 45, 50, 55, 60):
        p = plan('3333', fee)
        ok(p['response'] is None and S.needs_input(p) and not S.needs_input(plan('3333', fee, response=0)), f'₹{fee} waits for input')
        for outlook in S.CASES:
            refuses(lambda: S.run(base, p, outlook), f'₹{fee} {outlook} gives no result without input')
        refuses(lambda: S.evaluate(base, p), f'₹{fee} cannot be compared without input')
        ok('no result until' in S.describe_fee(fee, 'Expected'), f'₹{fee} says input is needed')
    ok(not any(S.needs_input(plan('3333', fee)) for fee in (None, 0, 25, 35)), 'assessed fees need no input')
    ok(len({S.fee_basis(f) for f in (None, 25, 35, 40)}) == 4, 'four separate evidence labels')

    seen = set()
    for outlook in S.CASES:
        for code in ('4444', '3333', '3223', '2222'):
            for fee in (10, 30, 40, 50, 60):
                for k in ({}, {'keep': .7, 'avoid': .5}, {'forecast': False}):
                    p, name = plan(code, fee, rider=3), f'{code} ₹{fee} {outlook} {k}'
                    need = S.fee_needs(base, p, outlook, **k)
                    forecast = k.get('forecast', True)
                    if forecast:
                        near(need['reference'], net.loc[('3333', 35, S.CASES[outlook])].net_contribution, name + ' ₹35 reference')
                    for key, target in (('break_even', 0), ('match', need['reference'])):
                        share, status = need[key]
                        seen.add(status)
                        ok(status == ('over' if share > 1 else 'ok'), f'{name} {key} status')
                        if status == 'ok':       # the share must reproduce the target, and a little less must miss it
                            near(S.run(base, dict(p, response=share), outlook, **k).scenario.sum(), target, f'{name} {key}', .05)
                            ok(S.run(base, dict(p, response=share - .001), outlook, **k).scenario.sum() < target, f'{name} {key} is the minimum')
                        else:                    # even keeping every order is not enough
                            ok(S.run(base, dict(p, response=1), outlook, **k).scenario.sum() < target, f'{name} {key} is impossible')
    ok(seen == {'ok', 'over'}, 'possible and impossible thresholds both covered')
    for p, k, status in ((plan('3333', 5, rider=50), {}, 'loss per order'), (plan('3333', 40), {'volume': 0}, 'no orders'),
                         (plan('3333', 40), {'keep': 0}, 'no orders')):
        need = S.fee_needs(base, p, **k)
        ok(need['break_even'] == need['match'] == (None, status), f'threshold with {status}')
    full = {'orders': 100, 'variable': 1000, 'fixed': 500}
    ok(S.share_needed(full, 0) == (.5, 'ok') and S.share_needed(full, 500) == (1, 'ok') and S.share_needed(full, 501)[1] == 'over'
       and S.share_needed(full, -500) == (0, 'met') and S.share_needed(dict(full, variable=0), 0) == (None, 'loss per order'), 'threshold limits')


def calc_improvement():
    """Correction 2: both improvement measures, against the saved Stage 8 rows."""
    since = S.expected_baseline(base)
    near(since.sum(), baseline.net_contribution.sum(), 'Expected baseline')
    for city in CITIES:
        near(since[city], baseline.net_contribution[city], city + ' Expected baseline')
    for code in CONFIGS:
        for fee in (25, 35):
            for outlook, case in S.CASES.items():
                x, name = S.totals(S.run(base, plan(code, fee), outlook)), f'{code} ₹{fee} {outlook}'
                near(x['scenario'] - since.sum(), net.loc[(code, fee, case)].incremental_contribution, name + ' Stage 8 improvement')
                near(x['improvement'], x['scenario'] - S.totals(S.run(base, S.TODAY_PLAN, outlook))['scenario'], name + ' same-outlook improvement')
                ok((abs(x['improvement'] - x['scenario'] + since.sum()) < RUPEE) == (outlook == 'Expected'), name + ' measures differ only outside Expected')


def app():
    import streamlit as st
    from streamlit.testing.v1 import AppTest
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
        return ' '.join(e.proto.body for e in at.get('html')) + ' '.join(c.value for c in at.caption)

    def cards():
        return {m.label: m.value for m in at.metric}

    def bars():
        """Plotted values of the 'Contribution by plan' chart, at full precision."""
        fig = next(f for f in (json.loads(c.proto.spec) for c in at.get('plotly_chart')) if f['layout'].get('meta') == 'contribution by plan')
        return {re.sub('<.*?>', '', k): v for k, v in zip(fig['data'][0]['y'], fig['data'][0]['x'])}

    def csv(name):
        return pd.read_csv(io.BytesIO(files[name]))
    saved = {o: net.loc[('3333', 35, case)] for o, case in S.CASES.items()}
    from nightowl.ui import lakh, money, signed

    # Overview and Compare Plans
    run(at)
    text = page()
    def decision():
        """The recommendation box and the figures of its four rows, as shown."""
        body = [e.proto.body for e in at.get('html')]
        return next(b for b in body if 'no-plan"' in b), [b for b in body if b.startswith('<div class="no-row">')], next(b for b in body if 'no-say' in b and re.search(r'<b>(Expected|Moderate|Cautious|Severe)\.</b>', b))
    box, four, said = decision()
    ok('Controlled 4-week pilot' in box and 'Simulated, 23 Nov' in box and 'all four cities' in box and 'using each policy’s applicable demand assumptions' in text, 'the pilot and its basis are labelled')
    ok('<b>Moderate.</b>' in said, 'the downside is open first')
    run(at.button(key='ov_case_Expected').click())
    said = decision()[2]
    ok('684 orders above break-even: 12,292 projected, 11,608 needed' in said, 'Overview break-even')
    full = lambda v: signed(v, lambda z: money(z, 0))
    ok(len(four) == 4, 'four cases')
    for o, line in zip(('Expected', 'Moderate', 'Cautious', 'Severe'), four):
        x = S.totals(S.run(base, S.RECOMMENDED_PLAN, o))
        ok(at.button(key='ov_case_' + o).label == o and f'<em>Current operation</em>{money(x["baseline"], 0)}<' in line and f'>{full(x["scenario"])}</b>' in line and f'</em>{full(x["improvement"])}<' in line, 'Overview case ' + o)
        run(at.button(key='ov_case_' + o).click())
        now, gap = decision()[2], x['orders'] - x['break_even']
        ok(f'<b>{o}.</b> {abs(gap):,.0f} orders {"above" if gap >= 0 else "below"} break-even: {x["orders"]:,.0f} projected, {x["break_even"]:,} needed' in now, 'selected case ' + o)
        ok(('stop the pilot' in now) == (x['improvement'] < 0) and ('less than the current operation' in now) == (x['scenario'] < 0 <= x['improvement']), 'verdict of case ' + o)
    run(at.button(key='ov_case_Expected').click())
    four = ' '.join(four)
    worst = S.totals(S.run(base, S.RECOMMENDED_PLAN, 'Severe'))
    severe = worst['improvement']
    ok(severe < 0 and all(f'{w} {lakh(-v)}' in re.sub('<[^>]+>', '', text) for w, v in (('Under severe pressure, the pilot loses', worst['scenario']), ('versus', worst['baseline']))), 'the severe downside of both policies is stated in words')
    row = re.search(r'<tr><td><b>★ Recommended</b>.*?</tr>', text).group()
    for o, s in saved.items():
        ok(signed(s.net_contribution) in row, f'Compare Plans {o}')
    today = re.search(r'<tr><td><b>Current operation</b>.*?</tr>', text).group()
    ok(money(baseline.net_contribution.sum(), 0) in four and lakh(baseline.net_contribution.sum()) in today, 'baselines agree')
    ok('684' in text and '5.9%' in text and 'not a chance of success' in text, 'buffer and downside shown')

    ok(not re.search(r'\d,\d{3}\.0\b', text), 'whole orders are shown without decimals')

    # The network recommendation does not move with the filters
    run(at.selectbox(key='filter_city').set_value('Mumbai'))
    ok(decision()[0] == box and ' '.join(decision()[1]) == four, 'recommendation and its four cases ignore filters')
    run(at.selectbox(key='filter_band').set_value('Day'))
    ok('daytime store costs are not in this data' in page(), 'day scope stated')
    run(at.selectbox(key='filter_city').set_value('All'))
    run(at.selectbox(key='filter_band').set_value('Night'))

    # Simulator: the same plan gives the same figures in every outlook, on screen and in the file
    run(at.button(key='open_plan').click())
    ok(at.title[0].value == 'Interactive Decision Simulator', 'opens the Simulator')
    for o, s in saved.items():
        run(at.radio(key='sim_outlook').set_value(o))
        ok(cards()['Selected plan'] == lakh(s.net_contribution), f'Simulator {o}: {cards()}')
        f = csv('scenario.csv')
        same_outlook = s.net_contribution - S.totals(S.run(base, S.TODAY_PLAN, o))['scenario']
        ok(cards()['Change vs current'] == signed(same_outlook), f'Change card uses the same outlook {o}')
        second = re.search(r'Change vs current operation at Expected demand: (.*?)\.</b>', page())
        ok((second is None) if o == 'Expected' else second.group(1) == signed(s.incremental_contribution), f'second measure {o}')
        near(f.improvement.sum(), same_outlook, f'download improvement {o}')
        near(f.improvement_vs_expected_baseline.sum(), s.incremental_contribution, f'download Stage 8 improvement {o}')
        ok(set(f.improvement_compared_with) == {'Today, same outlook'}, f'download improvement is labelled {o}')
        near(f.scenario.sum(), s.net_contribution, f'download {o}')
        near(f.orders.sum(), s.orders, f'download orders {o}', 1e-6)
        ok((f.network_break_even_orders == s.break_even_orders).all() and f.exceeds_p95.sum() == s.cities_above_p95, f'download checks {o}')
        ok(('historical peak workload' in ' '.join(e.proto.body for e in at.get('html') if 'no-call' in e.proto.body)) == bool(s.cities_above_p95),
           f'capacity warning {o}')
    run(at.radio(key='sim_outlook').set_value('Expected'))
    near(bars()['Current operation'], baseline.net_contribution.sum(), 'Simulator baseline')

    # Custom fee: control, label, effect, save, compare, download, reopen
    pre = S.RECOMMENDED
    ok(not [s for s in at.number_input if 'resp' in str(s.key)], 'no response control at ₹35')
    ok(len(at.get('plotly_chart')) == 5 and len(at.dataframe) == 2, 'result charts and tables at ₹35')
    ok(S.fee_basis(35) in page() and '₹45 is left out' in page() and 'Requirements for a ₹' not in page(), '₹35 basis and untested neighbour')
    files.clear()
    run(at.slider(key=pre + 'flat').set_value(40))
    text = page()
    ok('Hypothetical, not validated' in text and 'hypothetical' in at.number_input(key=pre + 'resp').label, 'custom fee is labelled')
    ok(at.number_input(key=pre + 'resp').value == 95 and 'as a placeholder for you to change' in text, 'the placeholder is stated as one')
    near(csv('scenario.csv').scenario.sum(), S.run(base, S.plan_of(pre, '3333', 40, response=.95)).scenario.sum(), 'result at once, on the placeholder')
    ok(len(at.get('plotly_chart')) == 5 and len(at.dataframe) == 2, 'every chart and table at once')
    ok(re.search('Selected plan by planning case', text) and 'Compared with the recommended plan' in text and not at.button(key='sim_save_btn').disabled, 'nothing is held back')

    def shown(fee, outlook='Expected', **k):
        """The two thresholds as they should be printed."""
        need = S.fee_needs(base, S.plan_of(pre, '3333', fee, **k), outlook)
        return [f'it would take {math.ceil(s * 1000) / 10:.1f}% of orders' if s > 1 else
                f'<b>{math.ceil(s * 1000) / 10:.1f}%</b> of orders must stay' for s, _ in (need['break_even'], need['match'])]
    for o in ('Cautious', 'Optimistic', 'Expected'):
        run(at.radio(key='sim_outlook').set_value(o))
        ok(all(x in page() for x in shown(40, o)) and at.metric, f'₹40 thresholds {o}')
    run(at.slider(key=pre + 'flat').set_value(30))
    ok('Not possible</b>: ' + shown(30)[1] in page() and shown(30)[0] in page(), 'impossible threshold is stated')
    run(at.slider(key=pre + 'flat').set_value(5))
    run(at.slider(key=pre + 'rider').set_value(50))
    ok(page().count('each order costs more than it earns') == 2 and 'Not reachable' in page(), 'loss on each order is stated')
    run(at.slider(key=pre + 'rider').set_value(0))
    run(at.slider(key=pre + 'flat').set_value(40))
    run(at.number_input(key=pre + 'resp').set_value(100))
    text = ' '.join(e.proto.body for e in at.get('html') if 'no-call' in e.proto.body)
    ok('Positive only under a hypothetical assumption' in text and 'not a recommendation' in text, 'positive custom result is qualified')
    ok(all(x in page() for x in shown(40)), 'thresholds stay visible after input')
    ok(not re.search(r'\d,\d{3}\.0\b', page()), 'whole orders are shown without decimals in the Simulator')
    run(at.number_input(key=pre + 'resp').set_value(95))      # would beat every ranked plan
    run(at.button(key='sim_save_btn').click())
    run(at.button(key='sim_compare_btn').click())
    text = page()
    ok('<b>Plan A</b> is not ranked' in text and 'highest projected contribution' not in text, 'untested fee is never ranked first')
    ok(not re.search(r'<tr><td><b>Plan A</b>.*?</tr>', text).group().count('<b>+'), 'untested fee is not highlighted')
    run(at.button(key='rm_Plan A').click())
    run(at.button(key='open_plan').click())
    run(at.slider(key=pre + 'flat').set_value(40))
    ok(at.number_input(key=pre + 'resp').value == 95, 'opening a plan as offered brings the placeholder back')
    run(at.number_input(key=pre + 'resp').set_value(80))
    p = S.plan_of(pre, '3333', 40, response=.8)
    want = S.run(base, p).scenario.sum()
    near(csv('scenario.csv').scenario.sum(), want, 'custom fee result')
    ok(set(csv('scenario.csv').fee_basis) == {S.fee_basis(40)} and set(csv('scenario.csv').price_response) == {.8}, 'custom fee in file')
    run(at.button(key='sim_save_btn').click())
    run(at.button(key='sim_compare_btn').click())
    text = page()
    ok(at.title[0].value == 'Executive Overview' and 'not validated' in text, 'saved plan is labelled')
    f = csv('plan_shortlist.csv').set_index('plan')
    near(f.expected_4_weeks['Plan A'], want, 'saved plan file')
    for o, s in saved.items():
        near(f[o.lower() + '_4_weeks']['Recommended'], s.net_contribution, f'shortlist file {o}')
        gain = s.net_contribution - S.totals(S.run(base, S.TODAY_PLAN, o))['scenario']
        near(f[o.lower() + '_improvement_same_outlook']['Recommended'], gain, f'shortlist improvement {o}')
        ok(f'{signed(gain)} vs current' in re.search(r'<tr><td><b>★ Recommended</b>.*?</tr>', text).group(), f'Compare Plans improvement {o}')
        if o != 'Expected':
            near(f[o.lower() + '_improvement_vs_expected_baseline']['Recommended'], s.incremental_contribution, f'shortlist Stage 8 improvement {o}')
            ok(signed(s.incremental_contribution) in re.search(r'<tr><td><b>Recommended</b></td><td>Current operation at.*?</tr>', text).group(),
               f'Compare Plans Stage 8 improvement {o}')
    ok('expected_improvement_vs_expected_baseline' not in f, 'no duplicate Expected measure')
    ok(f.expected_break_even_orders['Recommended'] == 11608 and f.orders_kept_at_fee_assumed['Plan A'] == .8, 'shortlist file details')
    ok(signed(want) in re.search(r'<tr><td><b>Plan A</b>.*?</tr>', text).group(), 'saved plan on screen')
    run(at.button(key='open_Plan A').click())
    ok(at.slider(key=pre + 'flat').value == 40 and at.number_input(key=pre + 'resp').value == 80, 'saved plan reopens as saved')
    ok(cards()['Selected plan'] == lakh(want), 'reopened plan gives the same figure')

    # Other controls, presets and pages
    run(at.slider(key=pre + 'hours').set_value(3))
    run(at.slider(key=pre + 'Expectedckeep').set_value(0))
    ok('This plan has no orders' in page(), 'zero-order message')
    run(at.radio(key='sim_period').set_value('Last 8 weeks (recorded)'))
    near(bars()['Current operation'], select(data).iloc[0].cm, 'recorded period baseline')
    run(at.radio(key='sim_period').set_value('Next 4 weeks (forecast)'))
    for name in PRESETS:
        run(at.selectbox(key='sim_preset').set_value(name))
    run(at.selectbox(key='sim_preset').set_value('Universal free delivery'))
    run(at.slider(key='Universal free deliveryrider').set_value(50))
    ok('not reachable' in page(), 'break-even not reachable message')
    pages = at.sidebar.radio[0].options
    ok(len(pages) == 8, 'eight pages')
    for name in pages:
        run(at.sidebar.radio[0].set_value(name))
        ok(at.title[0].value == name, name)
    run(at.sidebar.radio[0].set_value('Ask the Data'))
    from nightowl.explain import TIPS
    for label in ('Contribution', 'Contribution per order'):
        ok('after rider pay, packaging and night store costs' in TIPS[label] and 'overheads' in TIPS[label], f'Ask the Data tooltip: {label}')


if __name__ == '__main__':
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part in ('calc', 'all'):
        calc()
    if part in ('app', 'all'):
        app()
    print(f'PASS · {part} · {passed} financial consistency checks')
