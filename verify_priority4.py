"""Priority 4 checks. Run: uv run python verify_priority4.py [calc | app | controls]   (default: all)

calc      downside cases against the 84 saved Stage 8 results, extra rider cost, delays, combined stress, screening, trade-offs.
app       the shorter Overview, the comparison panel, its limits, "no feasible plan", saved plans and downloads.
controls  every control starts at the value in use, so an interrupted run cannot reset it.
Expected figures are read from saved exports or worked out a second way. The reviewed reference figures are typed in once, below.
"""
import io
import json
import math
import re
import sys

import pandas as pd

from nightowl import delivery as D
from nightowl import feasibility as F
from nightowl import resilience as R
from nightowl import scenario as S
from nightowl.data import OUT, ROOT, read
from nightowl.metrics import calculate
from nightowl.model import CITIES

passed = 0
base = S.base_of(calculate(read()))
net = pd.read_csv(S.STAGE8 / 'decisions' / 'network_stress_tests.csv', dtype={'configuration': str})
raw = pd.read_csv(S.STAGE8 / 'metadata' / 'stress_assumptions.csv').set_index('stress_case')
plan = lambda code, fee, **k: S.plan_of('test', code, fee, **k)
value = lambda *a, **k: S.totals(S.run(base, *a, **k))['scenario']


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def near(actual, want, what, tol=.01):
    ok(abs(float(actual) - float(want)) <= tol, f'{what}: {actual} against {want}')


def by_hand(sites, fee, a, today=False):
    """Contribution worked out here from the city records, without the dashboard's or Stage 8's functions."""
    split, total = S.config()['city_demand'], 0
    for city, n in zip(CITIES, sites):
        r = base.loc[city]
        orders = a['demand'] * split[city] / sum(split.values())
        if today:
            total += orders * (r.cm + r.fixed) / r.orders - 4 * 28 * 2300
            continue
        orders *= (1 + a['transfer'] * (S.config()['paid_ratio'] - 1)) * (a['response35'] if fee == 35 else 1) * a['service'] * (a['retention'] if n < 4 else 1)
        unit = (r.aov - r.discounts / r.orders) * .22 + fee - r.riders / r.orders - r.packaging / r.orders - a['extra']
        total += orders * unit - 28 * 2300 * (n + (4 - n) * (1 - a['avoidable']))
    return total


def calc():
    # All 84 saved stress results, by case name and through the combined-stress function
    ok(len(net) == 84, '84 saved results')
    for r in net.itertuples():
        p, name = plan(r.configuration, r.fee), f'{r.configuration} ₹{r.fee} {r.stress_case}'
        x = S.totals(S.run(base, p, r.stress_case))
        near(x['scenario'], r.net_contribution, name)
        near(x['orders'], r.orders, name + ' orders', 1e-6)
        ok(x['break_even'] == r.break_even_orders and len(x['above_peak']) == r.cities_above_p95, name + ' break-even and workload')
        near(S.totals(R.stress(base, p, R.conditions(r.stress_case), r.stress_case))['scenario'], r.net_contribution, name + ' as a combined stress')
        near(by_hand(p['sites'], r.fee, raw.loc[r.stress_case]), r.net_contribution, name + ' by hand')

    # Moderate: midpoint of the assumptions, never of the results; Severe: the saved case; the three outlooks unchanged
    m = S.assumptions('Moderate')
    for k in raw.columns:
        near(m[k], (raw.loc['Planning', k] + raw.loc['Conservative', k]) / 2, 'Moderate ' + k, 1e-12)
        near(S.assumptions('Severe')[k], raw.loc['Severe', k], 'Severe ' + k, 0)
    ok([round(m[k], 4) for k in ('demand', 'retention', 'avoidable', 'service', 'extra', 'transfer', 'response35')]
       == [13659, .9, .75, .975, 2.5, .625, .925], 'reviewed Moderate assumptions')
    ok(list(S.CASES) == ['Cautious', 'Expected', 'Optimistic'] and 'Moderate' not in S.config()['stress'].index, 'validated outlooks are untouched')
    for code in ('3333', '4333', '3223', '2222'):
        for fee in (25, 35):
            near(value(plan(code, fee), 'Moderate'), by_hand([int(c) for c in code], fee, m), f'{code} ₹{fee} Moderate by hand')
    middle = (value(S.RECOMMENDED_PLAN) + value(S.RECOMMENDED_PLAN, 'Cautious')) / 2
    ok(abs(value(S.RECOMMENDED_PLAN, 'Moderate') - middle) > 1000, 'Moderate is not an average of two results')
    ok([round(value(S.RECOMMENDED_PLAN, o)) for o in R.OUTLOOKS] == [49416, -98741, -226396, -516739], 'reviewed 3333 results')
    ok([round(value(plan('3223', 35), o)) for o in R.OUTLOOKS[:2]] == [146016, -2141], 'reviewed 3223 results')

    # Unchanged operation at the same demand, in every case
    for o in (*R.OUTLOOKS, *R.stage8_tests()):
        x, today = S.totals(S.run(base, S.RECOMMENDED_PLAN, o)), value(S.TODAY_PLAN, o)
        near(x['baseline'], today, o + ' unchanged')
        near(today, by_hand([4] * 4, None, S.assumptions(o), today=True), o + ' unchanged by hand')
        near(x['improvement'], x['scenario'] - today, o + ' gap to unchanged')
        near(S.totals(R.stress(base, S.TODAY_PLAN, dict(R.conditions(o), loss=.3, extra=20.), o))['scenario'], today, o + ': service and cost do not touch it')

    # Extra rider cost replaces the cost inside a case
    for code, fee in (('3333', 35), ('4333', 35), ('3223', 35), ('3333', 25)):
        p = plan(code, fee)
        for o in R.OUTLOOKS:
            t, room = R.rider_cost(base, p, o)
            a = dict(S.assumptions(o))
            ok(list(t.index) == [0, 2, 4, 6, 8, 10], 'steps')
            for x in t.index:
                near(t.scenario[x], by_hand(p['sites'], fee, dict(a, extra=x)), f'{code} {o} +₹{x}')
                ok(t.break_even[x] >= t.break_even[0], 'break-even rises')
            own = float(a['extra'])
            if own in t.index:
                near(t.scenario[own], value(p, o), f'{code} {o}: its own cost is not added twice')
            if room is None:
                ok(t.scenario[0] < 0, 'no room')
            else:
                near(by_hand(p['sites'], fee, dict(a, extra=room)), 0, f'{code} {o} largest cost', .01)
    t, room = R.rider_cost(base, S.RECOMMENDED_PLAN)
    ok(F.down(room, 2) == 4.02 and t.scenario[4] > 0 > t.scenario[6], 'tolerance of about ₹4.02')

    # Delays, from the recorded minutes
    d = D.shape('All', 'Night')
    for m in range(8):
        near(R.on_time(m), sum(n for g, n in zip(d.gap, d.orders) if g <= -m) / 29343, f'{m} minutes later', 1e-12)
    ok([round(100 * R.on_time(m), 1) for m in R.DELAYS] == [80.3, 71.7, 61.2, 49.8, 28.4], 'reviewed delays')
    ok(R.on_time() == 1 - D.summary('All', 'Night', 0, 'All').late / 29343, 'recorded on-time share')
    ok((R.max_delay(.803), R.max_delay(.7), R.max_delay(.61), R.max_delay(.9)) == (0, 1, 2, None), 'largest delay')

    # Combined stress: every value replaces, nothing is counted twice, and the parts add up
    a = dict(S.assumptions('Expected'), demand=13000., response35=.9, retention=.88, service=.96, extra=3., avoidable=.6)
    c = dict(R.conditions('Expected'), demand=13000., response=.9, keep=.88, loss=.04, extra=3., avoid=.6)
    x = R.pressures(base, S.RECOMMENDED_PLAN, c)
    near(x['result']['scenario'], by_hand([3] * 4, 35, a), 'combined by hand')
    near(x['start']['scenario'] + sum(v for *_, v in x['alone']) + x['rest'], x['result']['scenario'], 'parts add up')
    ok({k for k, *_ in x['alone']} == {'demand', 'response', 'keep', 'loss', 'extra', 'avoid'}, 'every pressure listed')
    ok(R.pressures(base, S.RECOMMENDED_PLAN, R.conditions())['alone'] == [], 'nothing replaced, nothing listed')
    for h in (1, 2, 3):
        near(S.totals(R.stress(base, S.RECOMMENDED_PLAN, dict(R.conditions(), hours=h)))['scenario'], value(dict(S.RECOMMENDED_PLAN, hours=h)), f'{h} hours')
    q = plan('3333', 40, response=.8)
    near(S.totals(R.stress(base, q, dict(R.conditions(), response=.5)))['scenario'], value(q), 'a user’s own fee answer is not overwritten')

    # Every set-up
    g = R.grid(base)
    ok(len(g) == 1024 and g.unchanged.sum() == 1, '1,024 operating plans')
    for r in g.iloc[::9].itertuples():
        p = S.TODAY_PLAN if r.unchanged else plan(r.sites, r.fee)
        x = R.outlooks(base, p)
        for o in R.OUTLOOKS:
            near(getattr(r, o.lower()), x[o]['scenario'], f'{r.sites} {r.fee} {o}')
        near(r.worst, x['worst'], f'{r.sites} {r.fee} lowest test')
    final = pd.read_csv(S.STAGE8 / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
    key = {(''.join(map(str, s)), f): i for i, s, f in zip(g.index, g.sites, g.fee)}
    for r in final.itertuples():
        near(g.worst[key[r.configuration, r.fee]], r.worst_contribution, f'{r.configuration} ₹{r.fee} saved lowest result')

    # Screening
    three = R.rules(g, positive=('Expected', 'Moderate'))
    stages, left, checked = R.screen(g, three)
    ok([n for _, n, _ in stages] == [1024, 32, 5, 0] and left.empty, f'reviewed counts {stages}')
    ok((checked.reasons != '').all() and stages[0][1] - sum(gone for *_, gone in stages) == 0, 'every rejection has a reason')
    name, last = R.nearest(g, three)
    ok('Moderate' in name and len(last) == 5, 'the limit that leaves nothing is named')
    stages, left, checked = R.screen(g, R.rules(g))
    ok(set(left.index) == set(g[g.passes].index) and set(checked[checked.reasons == ''].index) == set(left.index), 'same five as Plan screening')
    ok(len(R.screen(g, R.rules(g, peak=False, positive=()))[1]) == 1024, 'no limits, nothing removed')
    ok(R.screen(g, R.rules(g, room=4))[1].sites.tolist() == [(3, 3, 3, 3)] and R.screen(g, R.rules(g, room=5))[1].empty, 'room for extra cost')
    ok(R.screen(g, R.rules(g, max_loss=5e5))[1].worst.min() >= -5e5, 'loss limit')
    ok(len(R.screen(g, R.rules(g, minimum=.8))[1]) == 5 and R.screen(g, R.rules(g, minimum=.8, delay=1))[1].empty, 'on-time minimum')
    ok(R.screen(g, R.rules(g, positive=(), minimum=.8, delay=1))[1].unchanged.tolist() == [True], 'an assumed delay does not touch the unchanged operation')

    # Trade-offs
    good = g[g.passes]
    keep = good[R.efficient(good)]
    ok(keep.sites.tolist() == [(3, 3, 3, 3), (4, 3, 3, 3)] and (keep.fee == 35).all(), 'reviewed trade-off plans')
    for i, r in good.iterrows():
        beaten = any((o[list(R.MEASURES)] >= r[list(R.MEASURES)]).all() and (o[list(R.MEASURES)] > r[list(R.MEASURES)]).any() for _, o in good.iterrows())
        ok(beaten != (i in keep.index), f'{r.sites} trade-off')
    ways = [dict(), dict(positive=()), dict(positive=('Expected', 'Moderate')), dict(peak=False), dict(max_loss=5e5), dict(room=2), dict(minimum=.8, delay=1),
            dict(peak=False, positive=('Expected', 'Moderate', 'Cautious')), dict(positive=(), minimum=.8, delay=1)]
    for k in ways:                                           # the named choices always obey the limits that management set
        left = R.screen(g, R.rules(g, **k))[1]
        c = R.choices(g, left)
        for m_ in R.MEASURES:
            ok((c[m_] is None) == left.empty and (left.empty or c[m_][m_] == left[m_].max()), f'{k} {m_} leader')
        ok(c['pilot'] is None or (c['pilot'].name in left.index and c['pilot'].passes and not c['pilot'].unchanged), f'{k} pilot obeys the limits and both checks')
        ok(c['unchanged'].unchanged, 'changing nothing is always shown')
    c = R.choices(g, g[g.passes])
    ok(c['pilot'].sites == (3, 3, 3, 3) and c['pilot'].fee == 35 and c['worst'].sites == (4, 3, 3, 3) and c['unchanged'].worst > c['worst'].worst, 'standard choices')
    ok(R.choices(g, R.screen(g, R.rules(g, positive=('Expected', 'Moderate')))[1])['pilot'] is None, 'no pilot is named when nothing is feasible')
    some = [S.TODAY_PLAN, S.RECOMMENDED_PLAN, plan('4333', 35), plan('3223', 35)]
    rows = R.as_rows(base, some)
    for k in ways:                                           # a plan in the comparison gets the same verdict as in the screening
        a, b = R.screen(rows, R.rules(rows, **k))[2].reasons, R.screen(g, R.rules(g, **k))[2].reasons
        for i, p in enumerate(some):
            ok(a[i] == b[key[''.join(map(str, p['sites'])), p['fee']]], f'{k} {p["sites"]}: same verdict and reasons')

    # Rider cost and demand together, and the unchanged operation at that same demand
    for code, fee in (('3333', 35), ('4333', 35), ('3223', 35), ('3333', 25)):
        p = plan(code, fee)
        for o in R.OUTLOOKS:
            for demand in (9000., 12000., 13208., 14110., 16000.):
                same_demand = value(S.TODAY_PLAN, o, volume=demand)
                near(same_demand, by_hand([4] * 4, None, dict(S.assumptions(o), demand=demand), today=True), f'{o} {demand} unchanged by hand')
                for extra in (0., 2., 5., 10.):
                    x = S.totals(R.stress(base, p, dict(R.conditions(o), demand=demand, extra=extra), o))
                    near(x['scenario'], by_hand(p['sites'], fee, dict(S.assumptions(o), demand=demand, extra=extra)), f'{code} {o} {demand} +₹{extra}')
                    near(x['baseline'], same_demand, f'{code} {o} {demand} +₹{extra}: compared with today at the same demand')
    for p in (plan('3333', 40, response=.8), plan('3333', 35, rider=8, hours=3, basket=1.1, discount=5)):
        for o in R.OUTLOOKS:
            near(S.totals(S.run(base, p, o))['baseline'], value(S.TODAY_PLAN, o), 'saved plans use the same unchanged operation')

    # Switching points: both plans must be level there, and the order must differ on either side
    pairs = [(S.RECOMMENDED_PLAN, plan('4333', 35)), (plan('3223', 35), S.RECOMMENDED_PLAN), (S.RECOMMENDED_PLAN, S.TODAY_PLAN), (plan('3333', 25), S.RECOMMENDED_PLAN)]
    found = 0
    for a, b in pairs:
        for k in R.SWITCH:
            v = R.switch_point(base, a, b, k)
            if v is None or k == 'closure':
                continue
            gap = lambda w: S.totals(R.stress(base, a, dict(R.conditions(), **{k: w})))['scenario'] - S.totals(R.stress(base, b, dict(R.conditions(), **{k: w})))['scenario']
            near(gap(v), 0, f'{a["sites"]} {b["sites"]} {k}', .05)
            ok(gap(v * .99) * gap(v * 1.01) < 0, 'the order changes')
            own = R.conditions()[k]                          # on screen: "below" or "above" this value the other plan leads
            ok(gap(own) * gap(v * (.9 if v < own else 1.1)) < 0, 'the side named on screen is the side where the order reverses')
            found += 1
    ok(found == 4, f'{found} switching points checked')       # 3333/4333 on cost saved, 3333/today on fee and cost, ₹25/₹35 on fee
    for a, b, cities, want in ((*pairs[0], ['Bengaluru'], .851), (*pairs[1], ['Gurugram', 'Hyderabad'], .645)):
        v = R.switch_point(base, a, b, 'closure')
        near(v, want, 'closure switching point', .001)
        t, low = S.run(base, a).set_index('city').scenario, S.run(base, a, keep=v).set_index('city').scenario
        near(low[cities].sum() + t.drop(cities).sum(), value(b), 'closure switching point is level', .05)


def app():
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from nightowl.ui import lakh, money, signed
    from nightowl.views.planning import VIEWS
    from verify_communication import main_text
    files, button = {}, st.download_button

    def capture(label, data=None, file_name=None, *a, **k):
        files[file_name] = data
        return button(label, data, file_name, *a, **k)
    st.download_button = capture
    # Priority 5: the screening file is now built in the browser. The data it receives is checked in the same way.
    from nightowl import browser
    csv_button = browser._download

    def built(*a, data=None, **k):
        files[data['name']] = data['csv'].encode('utf-8-sig')
        return csv_button(*a, data=data, **k)
    browser._download = built
    at = AppTest.from_file(str(ROOT / 'streamlit_app.py'), default_timeout=60)

    def run(step):
        step.run()
        ok(not at.exception and not at.error, f'page error: {[e.value for e in at.exception]}')

    csv = lambda name: pd.read_csv(io.BytesIO(files[name]))
    text = lambda: ' ¦ '.join(t for t, _ in main_text(at))

    # Overview: order, length, content and warnings. The recommendation comes first since the final release; the limit covers every visible word.
    run(at)
    found = main_text(at)
    open_ = [t for t, box in found if not box and t]
    story = [t for t in open_ if not re.match(r'Showing|Zippto ·|Next step', t)]
    story = [t for t in story if t not in {m.label for m in at.metric}][1:]      # without header, filter line and the five card labels
    approved = 'Each threshold assumes all other conditions remain at their planned values. Combined pressures may cause losses sooner.'
    once = lambda t: re.sub(r'28-night contribution (Current operation −₹[\d,]+ Pilot [+−]₹[\d,]+) Change ', r'\1 ', t)      # these two names show only on phones, where the header row is hidden
    every = sum(len(once(t).split()) for t in open_) + sum(len(b.label.split()) for b in at.main.get('button') if str(b.key).startswith('ov_case'))
    ok(sum(t.count(approved) for t in open_) == 1, 'the threshold statement is visible once')
    ok(every < 400, f'{every} visible words, labels included')
    labels = {e.label for e in at.expander}
    words = sum(len(once(t).split()) for t in story if t not in labels)
    ok(words < 300, f'{words} words of narrative')
    print(f'  Overview: {words} words of narrative, {every} with every label')
    now = ' ¦ '.join(open_)
    order = ('Current business verdict', 'Do not expand free night delivery', 'Recorded results', 'Night orders delivered', 'Proposed management strategy', 'Financial and operational risks', 'Saved plans', 'Conditions for expanding')
    ok(len(at.metric) == 5 and '₹21.52 per delivered order' in now and 'Contribution per order −₹21.52' in text() and [now.index(t) for t in order] == sorted(now.index(t) for t in order), 'verdict, recorded results, strategy, risks, conditions')
    for t in ('₹6.32 L over 56 nights', '₹48.71 available per order, against ₹70.23', 'Orders rose 14.855%', 'fell ₹12.48 per assigned customer', 'about zero by Week 8', 'habits are unproven', 'Four-week forecast: 14,110 orders. Break-even: 21,157',
              '12,292', '11,608', '684 orders (5.9%) above break-even', '28-night comparison using each policy’s applicable demand assumptions', 'Historical workloads provide a benchmark'):
        ok(now.count(t) >= 1, 'verdict, strategy and risks: ' + t)
    ok(all(abs(float(w) - v) < .06 for bars, x in zip([e.proto.body for e in at.get('html') if 'class="pair"' in e.proto.body], [S.totals(S.run(base, S.RECOMMENDED_PLAN, o)) for o in R.OUTLOOKS])
           for w, v in zip(re.findall(r'width:([\d.]+)%', bars), [100 * abs(x[k]) / 566155.0 for k in ('baseline', 'scenario')])), 'bars share one scale and one zero line')
    for o in R.OUTLOOKS:
        x = S.totals(S.run(base, S.RECOMMENDED_PLAN, o))
        ok(at.button(key='ov_case_' + o) and f'Current operation {money(x["baseline"], 0)} Pilot {signed(x["scenario"], lambda v: money(v, 0))} Change {signed(x["improvement"], lambda v: money(v, 0))}' in now, o + ' next to the current operation')
    ok('−₹98,741' in now and '+₹49,416' in now and '11,608' in now, 'approved checkpoints')
    ok('12 stores combined' in now and '80.3% recorded' in text() and 'target not set' in text(), 'scope of the order limit; on-time delivery is history, not a target')
    for t in ('Customers were tested at ₹0 and ₹25. Customer acceptance of ₹35 requires a pilot', 'margin is thin', 'Actual store and rider capacity requires pilot validation', 'four-week loss of ₹98,741', 'pilot loses ₹5.17 L versus ₹3.87 L under unchanged operations', 'hypothetical', 'Not a network-wide rollout', 'Stop and review'):
        ok(t in now, 'warning: ' + t)
    # Why ₹35, and how the cases were built: folded, below the pilot, and worked out from the study's own files
    why = next(e for e in at.expander if e.label == 'Why ₹35 and how were the scenarios constructed?')
    ok(not why.proto.expanded, 'folded')
    seen = re.sub('<[^>]+>', ' ', ' '.join(getattr(e, 'value', None) or getattr(e.proto, 'body', '') for e in why.children.values()))
    seen = re.sub(r'\s+', ' ', seen)
    a, g = S.assumptions('Expected'), R.grid(base)
    paid = 14110 * (1 + .5 * (pd.read_csv(S.STAGE8 / 'pricing' / 'policy_demand_sensitivity.csv').query("policy=='Paid'").historical_ratio.iloc[0] - 1))
    journey = [14110, paid, paid * .95, paid * .95 * .95]
    ok([f'{v:,.0f}' for v in journey] == ['14,110', '13,620', '12,939', '12,292'] and math.isclose(journey[-1], S.totals(S.run(base, S.RECOMMENDED_PLAN))['orders'], rel_tol=1e-12), 'the demand steps end at the projected orders')
    at_ = [seen.index(f'{v:,.0f}') for v in journey]
    ok(at_ == sorted(at_), 'demand steps in order')
    good = g[g.within & g.positive]
    ok((len(g), int(g.within.sum()), len(good), set(good.fee)) == (1024, 32, 5, {35}) and tuple(good.loc[good.expected.idxmax()].sites) == (3, 3, 3, 3), 'screening counts')
    for t in ('1,024 operating plans were evaluated. 32 stayed', '5 of those also had a positive', 'All 5 use ₹35', 'Three stores per city has the highest', 'not an experimental result or a proven best price', 'It does not record why ₹35 was chosen',
              '₹15 and ₹45 were modelled', 'Still to validate', 'None has an assigned probability', 'Experimental evidence, partly applied', 'Hypothetical: 95% of demand retained, not tested', 'Expected:', 'Moderate:', 'Cautious:', 'Severe:', '13,659', '₹2.50'):
        ok(t in seen, 'basis of the plan: ' + t)
    study = json.loads((S.STAGE8 / 'metadata' / 'pricing_operating_assumptions.json').read_text(encoding='utf-8-sig'))
    ok(study['alternative_fees'] == 'Hypothetical', 'the study calls other fees hypothetical')
    ok('None of the 32 within historical peak workload stay positive in Moderate' in text(), 'no plan within the benchmark survives Moderate')
    ok('same demand' not in re.sub(r'start from the same demand', '', text()), 'the same starting demand, not the same delivered volume')
    box = lambda: next(e.proto.body for e in at.get('html') if 'no-plan"' in e.proto.body)
    first, card = box(), at.metric[0].value
    run(at.selectbox(key='filter_city').set_value('Mumbai'))
    ok(box() == first and at.metric[0].value != card, 'filters move the cards, not the recommendation')
    run(at.selectbox(key='filter_city').set_value('All'))

    # The panel
    run(at.button(key='open_risks').click())
    ok(at.radio(key='sim_view').value == VIEWS[4] and len(at.tabs) == 5, 'the Overview opens the panel')
    ok('★ Controlled pilot' in text() and '✕ Rejected: busier than the historical peak workload' in text() and 'Downside exposure' in text(), 'pilot, rejection and downside are marked')
    ok('5 of 1,024 operating plans meet your limits' in text() and 'moderate downside, 0 remain' in text(), 'default limits')
    f = csv('plan_risk_comparison.csv').set_index('plan')
    for o in R.OUTLOOKS:
        near(f[o.lower() + '_contribution']['Recommended'], value(S.RECOMMENDED_PLAN, o), 'file ' + o)
        near(f[o.lower() + '_unchanged_operation']['Recommended'], f[o.lower() + '_contribution']['Current operation'], 'file unchanged ' + o)
    ok('no score' in text() and 'too favourable' in text() and 'not an average of two results' in text(), 'rules and model limits are stated')
    run(at.checkbox(key='cmp_pos_Moderate').check())
    ok('NO FEASIBLE PLAN' in text() and '−₹98,741 in a moderate downside' in text(), 'no feasible plan')
    ok(text().count('NO FEASIBLE PLAN') == 3 and 'Balanced controlled pilot' not in text() and '★ Controlled pilot' not in text()
       and '✕ Rejected: not positive in Moderate' in text(), 'no tab names a pilot when nothing is feasible')
    f = csv('plan_risk_comparison.csv').set_index('plan')
    ok((f.meets_your_limits == 'No').all() and f.reasons['Recommended'] == 'not positive in Moderate', 'the comparison file agrees')
    f = csv('plan_limits.csv')
    ok(len(f) == 1024 and (f.status == 'Rejected').all() and f.reasons.notna().all(), 'rejections are downloadable')
    run(at.checkbox(key='cmp_pos_Moderate').uncheck())
    run(at.checkbox(key='cmp_need').check())
    ok('NO FEASIBLE PLAN' not in text() and 'at most 0 extra minutes' in text(), '80% minimum')
    run(at.slider(key='cmp_delay').set_value(1))
    ok('NO FEASIBLE PLAN' in text() and '▲ Missed' in text(), 'an assumed delay misses the minimum')
    run(at.checkbox(key='cmp_need').uncheck())
    run(at.checkbox(key='cmp_cap').check())
    ok(csv('plan_limits.csv').query("status!='Rejected'").lowest_of_7_stress_tests.min() >= -5e5, 'loss limit')
    run(at.checkbox(key='cmp_cap').uncheck())
    run(at.selectbox(key='cmp_pick').set_value(R.grid(base).query('passes').index[1]))
    run(at.button(key='cmp_open').click())
    ok(at.slider(key=S.RECOMMENDED + 'Bengaluru').value == 4 and {m.label: m.value for m in at.metric}['Selected plan'] == lakh(value(plan('4333', 35))), 'opens a listed plan')

    # Combined stress on screen, and a saved plan with an untested fee
    run(at.radio(key='sim_view').set_value(VIEWS[4]))
    for o in R.OUTLOOKS:
        run(at.radio(key='cmp_start').set_value(o))
        near(csv('combined_stress.csv').contribution[0], value(S.RECOMMENDED_PLAN, o), 'stress starts at ' + o, 1)
    run(at.radio(key='cmp_start').set_value('Expected'))
    run(at.slider(key='cmp_Expected_extra').set_value(4.0))
    near(csv('combined_stress.csv').contribution[0], R.rider_cost(base, S.RECOMMENDED_PLAN)[0].scenario[4], 'same result as the rider table')
    run(at.slider(key=S.RECOMMENDED + 'flat').set_value(40))
    run(at.number_input(key=S.RECOMMENDED + 'resp40').set_value(80))
    run(at.radio(key='sim_view').set_value(VIEWS[4]))         # the views are hidden while an untested fee waits for its answer
    run(at.button(key='sim_save_btn').click())
    f = csv('plan_risk_comparison.csv').set_index('plan')
    near(f.moderate_contribution['Plan A'], value(plan('4333', 40, response=.8), 'Moderate'), 'saved plan in the comparison')
    ok('not validated' in f.fee_basis['Plan A'], 'its own assumption is labelled')
    run(at.selectbox(key='cmp_stress_plan').set_value('Plan A'))
    run(at.selectbox(key='cmp_versus').set_value('Plan A'))
    run(at.button(key='sim_compare_btn').click())
    ok(at.title[0].value == 'Executive Overview' and at.radio(key='ov_compare').value == 'saved' and at.button(key='ov_plan_Plan A') and 'Plan A.' in text(), 'the saved plans open, with the last one selected')
    run(at.button(key='rm_Plan A').click())
    run(at.radio(key='ov_compare').set_value('risk'))
    run(at.button(key='open_risks').click())
    ok(at.selectbox(key='cmp_stress_plan').value != 'Plan A', 'a removed plan is no longer selected')
    pages = at.sidebar.radio[0].options
    ok(len(pages) == 8, 'eight pages')
    for name in pages:
        run(at.sidebar.radio[0].set_value(name))


def controls():
    from verify_simulator import KINDS, REC, VIEWS, in_use, opened, run, starting
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))

    def check(what, *keys):
        run(at)
        for kind in KINDS:
            for w in getattr(at, kind):
                if w.key and w.key.startswith(keys):
                    ok(starting(kind, w) == in_use(kind, w), f'{what}: {w.key} starts at {starting(kind, w)}, results use {in_use(kind, w)}')
    for key, v in (('Expectedckeep', 90), ('Expectedavoid', 60)):
        run(at.slider(key=REC + key).set_value(v))
        ok(at.slider(key=REC + key).value == v, key + ' keeps the setting')
    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    run(at.slider(key='risk_loss').set_value(4))
    run(at.slider(key='risk_cost').set_value(3))
    check('plan and service risk', REC, 'risk_', 'sim_')
    run(at.radio(key='sim_view').set_value(VIEWS[4]))
    check('panel opened', 'cmp_')
    for box in ('cmp_pos_Cautious', 'cmp_cap', 'cmp_need', 'cmp_peak'):
        run(at.checkbox(key=box).set_value(not at.checkbox(key=box).value))
    moves = {'cmp_loss': 6.5, 'cmp_min': 70.0, 'cmp_delay': 1, 'cmp_room': 2, 'cmp_Moderate_demand': 13000, 'cmp_Moderate_response': 91.0, 'cmp_Moderate_keep': 88.0,
             'cmp_Moderate_avoid': 60.0, 'cmp_Moderate_loss': 4.0, 'cmp_Moderate_extra': 3.0, 'cmp_Moderate_hours': 3, 'cmp_Moderate_delay': 2}
    for key, v in moves.items():
        at.slider(key=key).set_value(v)                      # several changes before one run, as with rapid clicks
    run(at)
    for key, v in moves.items():
        ok(at.slider(key=key).value == v, key + ' keeps the setting')
    check('panel changed', 'cmp_')


if __name__ == '__main__':
    PARTS = {'calc': calc, 'app': app, 'controls': controls}
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part not in ('all', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, check in PARTS.items():
        if part in ('all', name):
            check()
    print(f'PASS · {part} · {passed} Priority 4 checks')
