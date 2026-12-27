"""Checks that the Simulator calculates every setting a user can choose. Run: python verify_customisation.py [calc | fees | edges | random | state | saved]   (default: all)

calc    every fee in ₹0.10 steps and 4,000 random plans against the arithmetic written out by hand; the study's own fees and results do not move
fees    decimal fees on screen: slider, exact box, texts, chart, table and download show and use the same fee
edges   lowest and highest value of every control, 0% and 100% retained, loss on every order, break-even out of reach
random  random combinations of all controls, several changed at once, in every planning case and both periods
state   settings survive a hidden control, another view and another page; reset, starting plan and planning case open as stated
saved   decimal plans in the shortlist, comparison, stress test, files and after reopening
"""
import io
import json
import math
import random as rnd
import re
import sys

import pandas as pd

import verify_simulator as V0
from verify_simulator import REC, SHORT, SIM, by_hand, files, ok, opened
from nightowl import resilience as R
from nightowl import scenario as S
from nightowl.data import read
from nightowl.metrics import calculate
from nightowl.model import CITIES, PRESETS
from nightowl.ui import lakh
from nightowl.views.planning import VIEWS
from nightowl.views.simulator import PERIODS

base = S.base_of(calculate(read()))
FEES = (25.1, 25.5, 27, 28, 29, 30, 32, 35, 0, .1, 24.9, 34.9, 35.1, 59.9, 60)
PILOT = dict(S.RECOMMENDED_PLAN)


def run(step):
    files.clear()                                      # a download of the last run must not be read as one of this run
    return V0.run(step)


def near(a, b, what, tol=1e-5):
    ok(a is not None and b is not None and abs(a - b) < tol, f'{what}: {a} is not {b}')


def said(at):
    return ' '.join(re.sub(r'<[^>]+>', '', e.proto.body) for e in at.main.get('html'))


def csv(name):
    return pd.read_csv(io.BytesIO(files[name]), encoding='utf-8-sig')


def drawn(at):
    return {str(f['layout'].get('meta')): f for f in (json.loads(c.proto.spec) for c in at.get('plotly_chart'))}


def agrees(at, plan, what, outlook='Expected', **k):
    """Cards, both charts, order bar and download, each against the arithmetic by hand."""
    want, orders, fixed = by_hand(base, plan, outlook, **k)
    cards = {m.label: m.value for m in at.metric}
    ok(cards['Selected plan'] == lakh(want), f'{what}: card {cards["Selected plan"]} is not {lakh(want)}')
    figures = drawn(at)
    bars = {re.sub('<.*?>', '', n): v for n, v in zip(figures['contribution by plan']['data'][0]['y'], figures['contribution by plan']['data'][0]['x'])}
    near(bars['Selected plan'], want, what + ': chart by plan')
    curve = next((f for m, f in figures.items() if m.startswith('sensitivity: ')), None)
    ok(curve is not None, what + ': the sensitivity chart is drawn')
    if curve['layout']['meta'].split(': ')[1] not in ('delay', 'loss', 'cost'):
        ok(any(abs(v - want) < 1e-5 for v in curve['data'][0]['y']), what + ': the selected plan is on the sensitivity chart')
    unit = (want + fixed) / orders if orders > 0 else 0
    bar = next(e.proto.body for e in at.get('html') if 'class="no-orders"' in e.proto.body)
    if unit <= 1e-9:
        ok('Break-even orders<b>Not reachable</b>' in bar and ('This plan has no orders' in bar or 'Each order costs more than it earns' in bar), what + ': why there is no break-even')
    else:
        ok(f'Break-even orders<b>{math.ceil(round(fixed / unit, 6)):,}</b>' in bar, what + ': break-even')
    ok(f'Projected orders<b>{orders:,.0f}</b>' in bar, what + ': orders')
    ok(not re.search(r'\bnan\b|\binf\b|None%|₹None', said(at)), what + ': an undefined value is on screen')
    if 'scenario.csv' in files:
        f = csv('scenario.csv')
        near(f.scenario.sum(), want, what + ': download'), near(f.orders.sum(), orders, what + ': download orders')
        ok(set(f.fee) == ({'Observed'} if plan['fee'] is None else {plan['fee']}), f'{what}: fee in the file {set(f.fee)}')
        if S.is_custom(plan['fee']):
            ok(all(abs(v - plan['response']) < 1e-12 for v in f.price_response) and set(f.fee_basis) == {S.fee_basis(plan['fee'])}, what + ': assumption in the file')
    return want


# ---------- calculation ----------

def calc():
    total = lambda p, o='Expected', **k: S.totals(S.run(base, p, o, **k))
    last = None
    for i in range(601):                               # ₹0.00 to ₹60.00
        fee = S.number(i / 10)
        p = S.plan_of('t', '3333', i / 10, response=.95)
        ok(p['fee'] == fee and abs(p['fee'] * 10 - i) < 1e-9 and S.is_custom(p['fee']) == (fee not in (0, 25, 35)), f'₹{i / 10} is kept')
        got = total(p)
        near(got['scenario'], by_hand(base, p)[0], f'₹{i / 10}')
        if last and S.is_custom(fee) and S.is_custom(last[0]):       # same share kept, so ₹0.10 more earns ₹0.10 on every order
            near(got['scenario'] - last[1], .1 * got['orders'], f'₹{i / 10}: one step')
        last = fee, got['scenario']
    for v, text in ((35, '₹35'), (35.0, '₹35'), (25.1, '₹25.10'), (25.10000000000001, '₹25.10'), (.1, '₹0.10'), (27.55, '₹27.55')):
        ok(S.rupees(v) == text, f'{v} reads {S.rupees(v)}')
    ok(S.plan_of('t', '3333', 35.0) == dict(PILOT, preset='t') and S.plan_of('t', '3333', 35, response=.5)['response'] is None, '₹35.00 is the study’s ₹35, with the study’s assumption')
    p = S.plan_of('t', '3333', 27.5, rider=2.5, basket=1.025, discount=1.25, response=.8735)
    ok((p['rider'], p['basket'], p['discount'], p['response']) == (2.5, 1.025, 1.25, .8735), 'no input is cut to a whole number')
    near(total(p)['scenario'], by_hand(base, p)[0], 'decimals in every input')

    # Saved results of the study: every one of the 84 stress tests, unchanged
    study = pd.read_csv(S.STAGE8 / 'decisions' / 'network_stress_tests.csv', dtype={'configuration': str})
    for r in study.itertuples():
        x = total(S.plan_of('t', r.configuration, float(r.fee)), r.stress_case)
        near(x['scenario'], r.net_contribution, f'study {r.configuration} ₹{r.fee} {r.stress_case}', .01), near(x['orders'], r.orders, 'study orders', 1e-5)
        ok(x['break_even'] == r.break_even_orders, 'study break-even')
    ok(len(study) == 84, 'all study results')

    pick = rnd.Random(27)
    for i in range(4000):
        fee = pick.choice([None, S.number(pick.randint(0, 600) / 10)])
        p = S.plan_of('t', [pick.randint(1, 4) for _ in CITIES], fee, pick.randint(-30, 50), 1 + pick.randint(-40, 50) / 100, pick.randint(0, 150), pick.randint(1, 4), pick.randint(0, 1000) / 1000)
        o, k = pick.choice(list(S.CASES)), dict(forecast=pick.random() < .7, keep=pick.randint(0, 100) / 100, avoid=pick.randint(0, 100) / 100, loss=pick.randint(0, 20) / 100, cost=pick.randint(0, 20))
        got, (want, orders, fixed) = total(p, o, **k), by_hand(base, p, o, **k)
        near(got['scenario'], want, f'random plan {i} {p} {o} {k}'), near(got['orders'], orders, 'random orders'), near(got['fixed'], fixed, 'random store costs')
        ok((got['break_even'] is None) == (orders <= 0 or want + fixed <= 0), 'random break-even exists only with a gain on each order')


# ---------- screen ----------

def pilot():
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))
    return at


def fees():
    at = pilot()
    for fee in FEES:
        run(at.slider(key=REC + 'flat').set_value(float(fee)))
        custom = S.is_custom(fee)
        p = S.plan_of(REC, '3333', fee, response=.95)
        agrees(at, p, f'fee {fee}')
        ok(at.number_input(key=REC + 'exact').value == fee, f'{fee}: the exact box follows the slider')
        ok(f'{S.rupees(fee)} delivery fee' in said(at), f'{fee}: stated above the result')
        ok(('Hypothetical, not validated' in said(at)) == custom and bool([w for w in at.number_input if w.key == REC + 'resp']) == custom, f'{fee}: labelled only when untested')
        ok(custom == ('This is not a recommendation' in said(at)), f'{fee}: never recommended')
        if at.selectbox(key='sim_vary').value == 'fee':
            f = drawn(at)['sensitivity: fee']
            ok((S.rupees(fee) if fee else 'Free') in f['data'][0]['x'], f'{fee}: on the fee chart as {S.rupees(fee)}')
    for fee in (25.1, 47.3, 25, 0, 60, 35):                      # typed instead of dragged
        run(at.number_input(key=REC + 'exact').set_value(float(fee)))
        ok(at.slider(key=REC + 'flat').value == fee and at.selectbox(key='sim_vary').value == 'fee', f'typed {fee}: the slider follows')
        agrees(at, S.plan_of(REC, '3333', fee, response=.95), f'typed {fee}')
    run(at.slider(key=REC + 'flat').set_value(28.5))
    for share in (87.5, 87.35, 62.0):                            # decimals of the share, on the chart too
        run(at.number_input(key=REC + 'resp').set_value(share))
        agrees(at, S.plan_of(REC, '3333', 28.5, response=share / 100), f'{share}% kept')
        f = drawn(at)['sensitivity: response']['data'][0]
        ok(share in f['x'] and f'{share:g}%' in said(at), f'{share}% is plotted and stated as entered')
    # One tenth at a time, as when the slider is dragged: every stop has its own result
    seen = set()
    for i in range(12):
        run(at.slider(key=REC + 'flat').set_value(round(29.5 + i / 10, 1)))
        seen.add(round(agrees(at, S.plan_of(REC, '3333', round(29.5 + i / 10, 1), response=.62), f'drag {i}'), 2))
    ok(len(seen) == 12, 'every step changes the result')


def edges():
    at = pilot()
    run(at.slider(key=REC + 'flat').set_value(30.0))
    share = lambda v: run(at.number_input(key=REC + 'resp').set_value(float(v)))
    p = lambda **c: S.plan_of(REC, c.pop('sites', '3333'), c.pop('fee', 30), response=c.pop('response', .95), **c)
    share(0)
    agrees(at, p(response=0), '0% kept')
    ok('This plan has no orders' in said(at) and at.metric[1].value == lakh(-by_hand(base, p(response=0))[2]), '0% kept leaves the store costs')
    run(at.selectbox(key='sim_vary').set_value('rider'))
    ok('does not change the result, because the plan has no orders' in said(at), 'a setting without effect is explained')
    share(100)
    agrees(at, p(response=1), '100% kept')
    ok('it would take' in said(at) and 'Not possible' in said(at), 'more than 100% needed to match is explained')
    share(95)
    for key, low, high, field in (('rider', -30, 50, 'rider'), ('disc', 0, 150, 'discount'), ('basket', -40, 50, 'basket'), ('hours', 1, 4, 'hours')):
        for v in (low, high, (low + high) // 2):
            run(at.slider(key=REC + key).set_value(v))
            agrees(at, p(**{field: 1 + v / 100 if key == 'basket' else v}), f'{key} {v}')
        run(at.slider(key=REC + key).set_value({'hours': 4}.get(key, 0)))
    for n in (1, 2, 4):
        for c in CITIES:
            at.slider(key=REC + c).set_value(n)
        run(at)
        agrees(at, p(sites=[n] * 4), f'{n} stores everywhere')
    for c in CITIES:
        at.slider(key=REC + c).set_value(3)
    run(at)
    for keep, avoid in ((0, 100), (100, 0), (100, 100), (0, 0), (50, 50)):
        at.slider(key=REC + 'Expectedckeep').set_value(keep), at.slider(key=REC + 'Expectedavoid').set_value(avoid)
        run(at)
        agrees(at, p(), f'keep {keep}, avoid {avoid}', keep=keep / 100, avoid=avoid / 100)
    # Every order loses money: ₹5 fee, highest rider pay and discount. More than 100% to break even: ₹5 fee alone
    run(at.button(key='sim_reset').click())
    run(at.slider(key=REC + 'flat').set_value(5.0))
    agrees(at, p(fee=5), '₹5')
    ok('To break even: Not possible: it would take' in said(at), 'more than 100% needed to break even is explained')
    at.slider(key=REC + 'rider').set_value(50), at.slider(key=REC + 'disc').set_value(150)
    run(at)
    agrees(at, p(fee=5, rider=50, discount=150), 'loss on every order')
    ok('each order costs more than it earns' in said(at) and at.metric[1].value.startswith('−'), 'loss on every order is explained')
    for view in VIEWS:                                            # no view fails or stays empty at the extremes
        run(at.radio(key='sim_view').set_value(view))
        ok(len(at.get('plotly_chart')) + len(at.dataframe) >= 3, f'{view} has content')
        share(0), agrees(at, p(fee=5, rider=50, discount=150, response=0), f'{view}, no orders')
        share(95)
    run(at.button(key='sim_reset').click())
    # Service risk and the combined stress test at both ends
    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    for loss, cost in ((20, 20), (0, 20), (20, 0), (7, 3)):
        at.slider(key='risk_loss').set_value(loss), at.slider(key='risk_cost').set_value(cost)
        run(at)
        ok({m.label: m.value for m in at.metric}['Contribution with these risks'] == lakh(by_hand(base, PILOT, loss=loss / 100, cost=cost)[0]), f'risk {loss}%, ₹{cost}')
        agrees(at, PILOT, 'the main result does not include further risk')
    run(at.radio(key='sim_view').set_value(VIEWS[4]))
    k = 'cmp_Moderate_'
    a = dict(R.conditions(S.MODERATE))
    for low in (True, False):
        for w in [w for w in at.slider if w.key and w.key.startswith(k)]:
            at.slider(key=w.key).set_value(w.min if low else w.max)
        run(at)
        c = {n: at.slider(key=k + n).value for n in ('demand', 'response', 'keep', 'avoid', 'loss', 'extra', 'hours', 'delay')}
        c = dict(a, demand=c['demand'], response=c['response'] / 100, keep=c['keep'] / 100, avoid=c['avoid'] / 100, loss=c['loss'] / 100, extra=c['extra'], hours=None if c['hours'] == 4 else c['hours'])
        near(csv('combined_stress.csv').contribution[0], S.totals(R.stress(base, PILOT, c, S.MODERATE))['scenario'], 'stress test at its ends', .006)
        ok(low == ('Not reachable' in [m.value for m in at.metric]) and f'{R.on_time(0 if low else 10):.1%} on time' in said(at), 'break-even and delay at the ends')


def random():
    pick, at = rnd.Random(2712), pilot()
    for i in range(45):
        o = pick.choice(list(S.CASES))
        if at.radio(key='sim_outlook').value != o:
            run(at.radio(key='sim_outlook').set_value(o))
        fee = pick.choice([None, S.number(pick.randint(0, 600) / 10), S.number(pick.randint(200, 450) / 10)])
        v = dict(rider=pick.randint(-30, 50), basket=pick.randint(-40, 50), disc=pick.randint(0, 150), hours=pick.randint(1, 4))
        sites, forecast = [pick.randint(1, 4) for _ in CITIES], pick.random() < .7
        box = at.checkbox(key=REC + 'fee')
        if box.value != (fee is None):
            run(box.set_value(fee is None))
        for key, x in (*v.items(), *zip(CITIES, sites)):          # all at once, as with rapid clicks
            at.slider(key=REC + key).set_value(x)
        if fee is not None:
            at.slider(key=REC + 'flat').set_value(float(fee))
        run(at.radio(key='sim_period').set_value(PERIODS[0 if forecast else 1]))
        closing, k = min(sites) < 4, dict(forecast=forecast)
        if closing:
            k.update(keep=pick.randint(0, 100) / 100, avoid=pick.randint(0, 100) / 100)
            at.slider(key=REC + o + 'ckeep').set_value(round(100 * k['keep'])), at.slider(key=REC + o + 'avoid').set_value(round(100 * k['avoid']))
        share = pick.randint(0, 1000) / 10
        if S.is_custom(fee):
            at.number_input(key=REC + 'resp').set_value(share)
        run(at)
        agrees(at, S.plan_of(REC, sites, fee, v['rider'], 1 + v['basket'] / 100, v['disc'], v['hours'], share / 100), f'random {i}: {fee} {v} {sites} {o} {k} {share}', o, **k)


def state():
    at = pilot()
    set_ = {'rider': 7, 'Mumbai': 4, 'flat': 27.3, 'disc': 4, 'basket': 5, 'hours': 3}
    for key, v in set_.items():
        at.slider(key=REC + key).set_value(v)
    run(at)
    run(at.number_input(key=REC + 'resp').set_value(82.5))
    run(at.slider(key=REC + 'Expectedckeep').set_value(88))
    plan = S.plan_of(REC, [3, 3, 3, 4], 27.3, 7, 1.05, 4, 3, .825)
    agrees(at, plan, 'set', keep=.88)
    held = lambda what: (ok([at.slider(key=REC + k).value for k in set_] == list(set_.values()) and at.number_input(key=REC + 'resp').value == 82.5, what + ': settings kept'),
                         agrees(at, plan, what, keep=.88))
    for page in ('Executive Overview', 'Ask the Data', 'Demand Forecasting'):
        run(at.sidebar.radio(key='nav').set_value(page))
        run(at.sidebar.radio(key='nav').set_value(SIM))
        held('back from ' + page)
    run(at.slider(key=REC + 'flat').set_value(35.0))               # the share is hidden at a study fee, and comes back as set
    ok(not [w for w in at.number_input if w.key == REC + 'resp'], 'no share at ₹35')
    run(at.slider(key=REC + 'flat').set_value(27.3))
    held('back from ₹35')
    run(at.checkbox(key=REC + 'fee').check())
    run(at.checkbox(key=REC + 'fee').uncheck())
    held('back from the existing policy')
    for c in CITIES:
        at.slider(key=REC + c).set_value(4)
    run(at)
    for c, n in zip(CITIES, (3, 3, 3, 4)):
        at.slider(key=REC + c).set_value(n)
    run(at)
    held('closures undone and made again')
    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    run(at.slider(key='risk_loss').set_value(6))
    run(at.radio(key='sim_view').set_value(VIEWS[1]))
    held('another view')
    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    ok(at.slider(key='risk_loss').value == 6, 'service risk is kept while its view is closed')
    run(at.radio(key='sim_outlook').set_value('Cautious'))
    agrees(at, plan, 'Cautious opens with its own assumptions', 'Cautious')
    run(at.radio(key='sim_outlook').set_value('Expected'))
    agrees(at, plan, 'Expected opens with its own assumptions')
    run(at.button(key='sim_reset').click())
    agrees(at, PILOT, 'reset')
    ok(at.metric[1].value == '₹49,416' and at.slider(key='risk_loss').value == 0 and at.slider(key=REC + 'flat').value == 35 and at.number_input(key=REC + 'exact').value == 35, 'reset clears everything')
    run(at.slider(key=REC + 'flat').set_value(27.3))
    ok(at.number_input(key=REC + 'resp').value == 95, 'after a reset the placeholder is back')
    for preset, start in PRESETS.items():                          # changed, left and chosen again: as offered
        run(at.selectbox(key='sim_preset').set_value(preset))
        run(at.slider(key=preset + 'rider').set_value(9))
        run(at.selectbox(key='sim_preset').set_value(next(p for p in PRESETS if p != preset)))
        run(at.selectbox(key='sim_preset').set_value(preset))
        agrees(at, S.plan_of(preset, *start), preset + ' opens as offered')
    V0.check_start(at, 'after everything')


def saved():
    at = pilot()
    plans = {'Tenth': (25.1, 90.0, 0), 'Half': (32.5, 87.5, 3), 'Whole': (28.0, 95.0, -4)}
    for name, (fee, share, rider) in plans.items():
        run(at.selectbox(key='sim_preset').set_value(REC))
        run(at.button(key='sim_reset').click())
        run(at.slider(key=REC + 'flat').set_value(fee))
        at.number_input(key=REC + 'resp').set_value(share), at.slider(key=REC + 'rider').set_value(rider)
        at.text_input(key='sim_name').set_value(name)
        run(at)
        run(at.button(key='sim_save_btn').click())
    ok([q['name'] for q in at.session_state[SHORT]] == list(plans) and at.session_state[SHORT][0]['fee'] == 25.1 and at.session_state[SHORT][2]['fee'] == 28, 'three plans saved with their fees')
    want = {n: S.plan_of(REC, '3333', f, r, response=s / 100) for n, (f, s, r) in plans.items()}
    run(at.radio(key='sim_view').set_value(VIEWS[4]))
    f = csv('plan_risk_comparison.csv').set_index('plan')
    for n, p in want.items():
        near(f.moderate_contribution[n], by_hand(base, p, 'Moderate')[0], n + ' in the risk comparison', .006)
        ok(S.rupees(p['fee']) + ' fee' in f.set_up[n], n + ' is described with its fee')
        run(at.selectbox(key='cmp_stress_plan').set_value(n))
        near(csv('combined_stress.csv').contribution[0], by_hand(base, p, 'Moderate')[0], n + ' in the stress test', .006)
        run(at.selectbox(key='cmp_versus').set_value(n))
    run(at.button(key='sim_compare_btn').click())
    f = csv('plan_shortlist.csv').set_index('plan')
    for n, p in want.items():
        for o in S.CASES:
            near(f[o.lower() + '_4_weeks'][n], by_hand(base, p, o)[0], f'{n} {o} in the file', .006)
        ok(abs(f.orders_kept_at_fee_assumed[n] - p['response']) < 1e-12 and 'not validated' in f.fee_basis[n], n + ': share and label in the file')
        ok(S.rupees(p['fee']) + ' fee' in said(at) and f'{100 * p["response"]:g}% of demand retained at this fee (hypothetical' in f.set_up[n], n + ': on the Overview')
        ok(f'{n} is not ranked' in said(at), n + ' is never ranked')
    ok(f.expected_4_weeks['Recommended'] == 49416.37, 'the recommended plan is unchanged')
    for n, p in want.items():
        run(at.sidebar.radio(key='nav').set_value('Executive Overview'))
        run(at.button(key='ov_plan_' + n).click())
        run(at.button(key='open_' + n).click())
        ok(at.slider(key=REC + 'flat').value == p['fee'] and at.number_input(key=REC + 'exact').value == p['fee'] and at.number_input(key=REC + 'resp').value == round(100 * p['response'], 4), n + ' reopens as saved')
        agrees(at, p, n + ' reopened')
        ok(at.button(key='sim_save_btn').disabled and 'scenario.csv' in files, 'three plans is the limit, and the reopened plan has its file')
    V0.check_start(at, 'decimal plan opened'), V0.check_redraw(at, 'decimal plan opened')


if __name__ == '__main__':
    PARTS = {'calc': calc, 'fees': fees, 'edges': edges, 'random': random, 'state': state, 'saved': saved}
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part not in ('all', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, check in PARTS.items():
        if part in ('all', name):
            check()
    print(f'PASS · {part} · {V0.passed} customisation checks')
