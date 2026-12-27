"""Checks of "Find the lowest sustainable delivery fee". Run: python verify_lowest_fee.py [offline | calc | app | saved]   (default: all)

offline  all 417 optimisations and the 84 ₹29 checks in NightOwlMILPCorrected (offline, not used by the dashboard) against the production calculation
calc     reviewed figures, the fee step below the answer, random settings against the shared calculation, and every reason for "no plan"
app      the section on screen: figures, cases, custom inputs, no feasible plan, quick successive changes, nothing else on the page moves
saved    settings survive other pages and closing the section; plans saved while it is open are unchanged
"""
import json
import random as rnd
import re
import sys

import numpy as np
import pandas as pd

import verify_simulator as V0
from verify_simulator import REC, SHORT, by_hand, files, ok, opened, run
from nightowl import lowest_fee as L
from nightowl import resilience as R
from nightowl import scenario as S
from nightowl.data import ROOT, read
from nightowl.metrics import calculate
from nightowl.views.lowest_fee import TITLE

base = S.base_of(calculate(read()))
U = {o: L.prepare(base, o) for o in R.OUTLOOKS}
MILP = ROOT / 'NightOwlMILPCorrected'
code = lambda sites: ''.join(map(str, sites))
V0.CHOICES['sim_low_case'] = R.OUTLOOKS


def near(a, b, what, tol=.01):
    ok(a is not None and b is not None and abs(a - b) < tol, f'{what}: {a} is not {b}')


def offline():
    cases, depth = list(R.OUTLOOKS), {'Expected': 1, 'Moderate': 2, 'Severe': 4}
    d = pd.read_csv(MILP / 'results.csv', dtype={'plan': str, 'price_retention': str})
    for r in d.itertuples():
        money, within = [], []
        for o in cases:
            a = S.assumptions(o)
            q, c, w = L.plans(U[o], float(a.response35) if r.price_retention == 'pilot_by_case' else float(r.price_retention), float(a.avoidable), r.extra_rider_INR)
            money.append(c + (r.fee - 25) * q), within.append(w)
        n = depth[r.through]
        floor = np.where(np.all(within[:n], axis=0), np.min(money[:n], axis=0), -np.inf)
        i = int(floor.argmax())
        what = f'resilience ₹{r.fee} {r.price_retention} +₹{r.extra_rider_INR} {r.through}'
        ok(code(L.PLANS[i]) == r.plan, what + ': store plan')
        near(floor[i], r.floor_INR, what)
        for o, m in zip(cases, money):
            near(m[i], getattr(r, o), f'{what} {o}')
    f = pd.read_csv(MILP / 'frontier.csv', dtype={'plan': str})
    for r in f.itertuples():
        x = L.search(U['Expected'], r.price_retention, r.closure_savings_cap, r.extra_rider_INR)
        what = f'frontier {r.price_retention} {r.closure_savings_cap} +₹{r.extra_rider_INR}'
        if r.status.startswith('no'):
            ok(x['fee'] is None and x['reason'] == 'ceiling', what + ': no solution')
            continue
        near(x['fee'], r.minimum_fee, what, 1e-6)
        # second objective of the offline model: the smallest saving above 75% that is enough at this fee
        q, c, w = L.plans(U['Expected'], r.price_retention, .75, r.extra_rider_INR)
        _, top, _ = L.plans(U['Expected'], r.price_retention, r.closure_savings_cap, r.extra_rider_INR)
        can = w & (top + (x['fee'] - 25) * q >= -1e-4)
        cash = np.where(can, np.maximum(0, -(c + (x['fee'] - 25) * q)), np.inf)
        ok(code(L.PLANS[int(cash.argmin())]) == r.plan, what + ': store plan')
        near(cash.min(), r.extra_savings_INR, what + ': extra saving')
    g = pd.read_csv(MILP / 'fee29.csv', dtype={'plan': str})
    for r in g.itertuples():
        x = L.at_fee(U['Expected'], 29, r.retention, r.fixed_savings_share, r.extra_rider)
        ok(code(x['sites']) == r.plan, f'₹29 {r.retention} {r.fixed_savings_share}: store plan')
        near(x['value'], r.contribution_at_29, '₹29')
        y = L.search(U['Expected'], r.retention, r.fixed_savings_share, r.extra_rider)['fee']
        ok(pd.isna(r.minimum_fee) if y is None else abs(y - r.minimum_fee) < 1e-6, '₹29 file: lowest fee')
    ok((len(d), len(f), len(g)) == (333, 84, 84), '417 optimisations and 84 checks at ₹29')
    print('  offline: 333 + 84 optimisations and 84 checks at ₹29 agree')


def calc():
    e = U['Expected']
    x = L.search(e, .95, .75)
    ok((x['fee'], x['sites'], x['reason']) == (31.0, (3, 3, 3, 3), ''), f'₹31.00 with 3 stores per city: {x}')
    total = lambda sites, fee, *k: S.totals(L.exact(base, sites, fee, *k))
    near(total((3, 3, 3, 3), 31, 'Expected', .95, .75)['scenario'], by_hand(base, S.plan_of('t', '3333', 31, response=.95))[0], '₹31 by hand', 1e-5)
    ok(total((3, 3, 3, 3), 31, 'Expected', .95, .75)['scenario'] >= 0 > total((3, 3, 3, 3), 30.9, 'Expected', .95, .75)['scenario'], '₹30.90 is not enough')
    p = S.totals(S.run(base, S.RECOMMENDED_PLAN))
    near(p['scenario'], 49416.37, 'pilot'), near(p['orders'], 12292.14, 'pilot orders'), near(p['scenario'] / p['orders'], 4.02, 'pilot tolerance', .005)
    near(total((3, 3, 3, 3), 35, 'Expected', .95, .75)['scenario'], p['scenario'], 'the search at ₹35 is the pilot', 1e-6)
    want = {1: ('4333', 30.1), .98: ('4333', 31.5), .97: ('3333', 29.6), .95: ('3333', 31.0)}
    for keep, (plan, fee) in want.items():
        y = L.search(e, keep, .75)
        ok((code(y['sites']), y['fee']) == (plan, fee), f'{keep}: {y}')
    ok(L.search(e, .98, .75)['pilot'] == 28.9 and L.search(e, .95, .75)['pilot'] == 31.0, 'the pilot’s store plan without the workload limit')
    limit, city = L.workload_limit(e)
    ok(city == 'Bengaluru' and .977 < limit < .978, 'Bengaluru decides the workload limit')
    ok(L.at_fee(e, 29, .95, .75)['retention'] is None and .844 < L.at_fee(e, 29, .95, .75)['saving'] < .845, '₹29 conditions')
    near(L.at_fee(e, 29, .95, .85)['value'], 1423.52, '₹29 at 85% saving')
    ok(L.search(e, 0, .75)['reason'] == 'no orders' and L.search(e, .85, .75)['reason'] == 'ceiling' and L.search(U['Moderate'], 1, .75)['needed'] == 38.4, 'reasons')
    busy = dict(e, busiest=e['busiest'] * 3)
    ok(L.search(busy, 1, .75)['reason'] == 'workload', 'every plan too busy')

    pick = rnd.Random(31)
    for i in range(400):
        o, keep, avoid, rider = pick.choice(R.OUTLOOKS), pick.randint(1, 100) / 100, pick.randint(0, 100) / 100, pick.randint(0, 40) / 2
        cap = pick.randint(250, 600) / 10
        q, c, w = L.plans(U[o], keep, avoid, rider)
        k, fee = pick.randrange(256), pick.randint(250, 600) / 10
        t = L.exact(base, L.PLANS[k], fee, o, keep, avoid, rider)
        near(t.scenario.sum(), c[k] + (fee - 25) * q[k], f'random plan {i}', 1e-5), near(t.orders.sum(), q[k], 'random orders', 1e-6)
        ok(bool(w[k]) == (not t.exceeds_p95.any()), 'random workload')
        x = L.search(U[o], keep, avoid, rider, cap)
        if x['fee'] is None:
            ok(not (w & (c + (cap - 25) * q >= 0)).any(), f'random {i}: nothing at the ceiling')
        else:
            t = L.exact(base, x['sites'], x['fee'], o, keep, avoid, rider)
            ok(t.scenario.sum() >= -1e-4 and not t.exceeds_p95.any() and 25 <= x['fee'] <= cap, f'random {i}: the answer covers its costs within the workload limit')
            ok(x['fee'] == 25 or not (w & (c + (x['fee'] - .1 - 25) * q >= 0)).any(), f'random {i}: ₹0.10 less is not enough for any plan')


# ---------- screen ----------

def plain(at):
    return ' '.join(re.sub(r'<[^>]+>', '', e.proto.body) for e in at.main.get('html'))


def heat(at):
    return next((f for f in (json.loads(c.proto.spec) for c in at.get('plotly_chart')) if f['layout'].get('meta') == 'lowest fee'), None)


def open_(at):
    at.session_state['sim_low_open'] = True
    return run(at)


def cards(at):
    return {m.label: m.value for m in at.metric}


def app():
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))
    before, saved = cards(at), files['scenario.csv']
    ok(any(e.label == TITLE for e in at.expander) and heat(at) is None and not [s for s in at.slider if s.key == 'sim_low_kept'], 'closed at first, and nothing is calculated')
    open_(at)
    c = cards(at)
    ok(c['Lowest sustainable fee'] == '₹31.00' and c['Night stores at this fee'] == '12' and c['Contribution at this fee'] == '+₹248', f'opening values: {c}')
    ok(all(c[k] == v for k, v in before.items()) and files['scenario.csv'] == saved, 'the plan above does not move')
    ok(all(m.help for m in at.metric), 'every figure has an explanation')
    t = plain(at)
    for v in ('₹4.02', '84.5%', 'Conditions for a ₹29 fee', 'no level of demand retained is enough', 'above 97.7%, three stores in Bengaluru', 'stays the recommendation', 'has not been tested'):
        ok(v in t, 'explained: ' + v)
    ok(not re.search(r'\bnan\b|None%|₹None|\binf\b', t), 'no undefined value')
    V0.check_start(at, 'section open'), V0.check_redraw(at, 'section open')
    z = heat(at)['data'][0]
    for s, row in zip(z['y'], z['z']):
        for k, v in zip(z['x'], row):
            y = L.search(U['Expected'], int(k[:-1]) / 100, int(s[:-1]) / 100)['fee']
            ok(v == y, f'heatmap {k} {s}: {v} is not {y}')

    # Custom inputs, in every case
    for case in R.OUTLOOKS:
        run(at.radio(key='sim_low_case').set_value(case))
        ok(at.slider(key='sim_low_saved_' + case).value == round(100 * S.assumptions(case).avoidable), case + ' opens with its own saving')
        for keep, avoid, cap, rider in ((95, 75, 35.0, 0.0), (98, 75, 35.0, 2.5), (100, 100, 25.0, 0.0), (0, 0, 60.0, 50.0), (1, 100, 60.0, 0.0), (93, 88, 60.0, 0.5), (97, 82, 29.7, 1.0)):
            at.slider(key='sim_low_kept').set_value(keep), at.slider(key='sim_low_saved_' + case).set_value(avoid)
            at.number_input(key='sim_low_cap').set_value(cap), at.number_input(key='sim_low_rider').set_value(rider)
            run(at)
            x, c, t = L.search(U[case], keep / 100, avoid / 100, rider, cap), cards(at), plain(at)
            what = f'{case} {keep} {avoid} {cap} {rider}'
            if x['fee'] is None:
                ok('No feasible plan' in t and 'Lowest sustainable fee' not in c, what + ': says there is no plan')
                ok({'no orders': 'no orders', 'ceiling': 'above your ceiling', 'workload': 'Every store mix'}[x['reason']] in t, what + ': says why')
            else:
                ok(c['Lowest sustainable fee'] == f'₹{x["fee"]:.2f}' and c['Night stores at this fee'] == str(sum(x['sites'])), what + f': {c}')
            ok('₹35 pilot' in t and not re.search(r'\bnan\b|None%|₹None|\binf\b', t), what + ': clean text')
            ok(all(c[k] == v for k, v in before.items()), what + ': the plan above does not move')
        at.slider(key='sim_low_saved_' + case).set_value(round(100 * S.assumptions(case).avoidable))
    # Quick successive changes: several controls between two runs, then the first setting again
    for k in range(12):
        at.slider(key='sim_low_kept').set_value(90 + k % 11), at.number_input(key='sim_low_cap').set_value(30.0 + k)
        at.slider(key=REC + 'rider').set_value(k % 3), at.radio(key='sim_low_case').set_value(R.OUTLOOKS[k % 4])
        run(at)
    at.slider(key='sim_low_kept').set_value(95), at.number_input(key='sim_low_cap').set_value(35.0), at.number_input(key='sim_low_rider').set_value(0.0)
    at.radio(key='sim_low_case').set_value('Expected'), at.slider(key=REC + 'rider').set_value(0)
    run(at)
    ok(cards(at)['Lowest sustainable fee'] == '₹31.00' and all(cards(at)[k] == v for k, v in before.items()), 'back to the first setting, the first result')


def saved():
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))
    open_(at)
    at.slider(key='sim_low_kept').set_value(97), at.number_input(key='sim_low_cap').set_value(33.3)
    run(at)
    ok(cards(at)['Lowest sustainable fee'] == '₹29.60', 'custom setting')
    run(at.slider(key=REC + 'flat').set_value(31.0))
    run(at.button(key='sim_save_btn').click())
    q = dict(at.session_state[SHORT][0])
    ok(q['fee'] == 31 and q['response'] == .95 and q['sites'] == [3, 3, 3, 3], 'the plan above is saved, not the search')
    for page in ('Executive Overview', V0.SIM):
        run(at.sidebar.radio(key='nav').set_value(page))
    open_(at)
    ok(at.slider(key='sim_low_kept').value == 97 and at.number_input(key='sim_low_cap').value == 33.3 and cards(at)['Lowest sustainable fee'] == '₹29.60', 'settings survive another page')
    at.session_state['sim_low_open'] = False
    run(at)
    ok(heat(at) is None and at.session_state[SHORT][0] == q, 'closed again; the saved plan is unchanged')
    open_(at)
    ok(at.slider(key='sim_low_kept').value == 97, 'settings survive closing the section')
    run(at.button(key='sim_reset').click())
    ok(at.slider(key=REC + 'flat').value == 35 and at.slider(key='sim_low_kept').value == 97, 'Reset acts on the plan only')


if __name__ == '__main__':
    PARTS = {'offline': offline, 'calc': calc, 'app': app, 'saved': saved}
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part not in ('all', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, check in PARTS.items():
        if part in ('all', name):
            check()
    print(f'PASS · {part} · {V0.passed} lowest-fee checks')
