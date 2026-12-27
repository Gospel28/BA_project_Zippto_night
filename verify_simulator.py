"""Simulator control checks. Run: uv run python verify_simulator.py [start | redraw | saved | live | vary | plans]   (default: all)

A second click during a slow run makes Streamlit drop the undelivered screen but keep the stored settings. The
browser then draws the controls again from the starting value the page sends, and returns those values on the next click.
start   every Simulator control starts at the value the results use.
redraw  returning those starting values changes no result, saved plan or downloaded scenario.
saved   the same after a saved plan or a screened plan is opened, and for a fee without study data.
live    figures, order bar, chart by plan and rider chart follow every setting and equal the download.
vary    the adaptive chart: automatic and manual choice of the variable, and every plotted value worked out by hand.
plans   saved plans keep, show and restore every setting; different periods are never compared silently.
"""
import io
import json
import re
import sys

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from nightowl.model import CITIES, PRESETS
from nightowl import scenario as S
from nightowl.data import read
from nightowl.metrics import calculate
from nightowl.scenario import CASES, RECOMMENDED_PLAN, same
from nightowl.ui import lakh, money, signed
from nightowl import resilience as R
from nightowl import sensitivity as V
from nightowl.views.planning import VIEWS
from nightowl.views.simulator import PERIODS, SHORT

SIM = 'Interactive Decision Simulator'
REC = RECOMMENDED_PLAN['preset']
CHOICES = {'sim_preset': PRESETS, 'sim_outlook': CASES, 'sim_period': PERIODS, 'sim_view': VIEWS, 'sim_vary': V.NAMES}
KINDS = ('slider', 'checkbox', 'number_input', 'radio', 'selectbox')
passed = 0
files = {}                                 # last content of each download offered


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def _record(label, data=None, file_name=None, *args, _original=st.download_button, **kwargs):
    files[file_name] = data
    return _original(label, data, file_name, *args, **kwargs)


st.download_button = _record


def run(step):
    """Run the page, or change one control and run it."""
    at = step.run()
    ok(not at.exception and not at.error, f'page error: {[e.value for e in at.exception]}')
    return at


def opened():
    at = run(AppTest.from_file('streamlit_app.py', default_timeout=60))
    return run(at.sidebar.radio(key='nav').set_value(SIM))


def controls(at):
    """The settings that belong to the plan, the outlook and the view."""
    keys = tuple(PRESETS) + ('sim_',)
    return [(kind, w) for kind in KINDS for w in getattr(at, kind) if w.key and w.key.startswith(keys)]


def starting(kind, w):
    """The value a browser gives this control when it draws it for the first time."""
    p = w.proto
    if kind in ('radio', 'selectbox'):
        return p.raw_value if p.set_value else p.options[p.default]
    if kind == 'slider':
        return (p.value if p.set_value else p.default)[0]
    if kind == 'number_input':
        field = 'value' if p.set_value else 'default'
        return getattr(p, field) if p.HasField(field) else None
    return p.value if p.set_value else p.default


def in_use(kind, w):
    return w.format_func(w.value) if kind in ('radio', 'selectbox') else w.value


def check_start(at, what):
    """Repeat the run, as after an interrupted one, then compare every control with the value in use."""
    run(at)
    found = controls(at)
    ok(len(found) >= 14, f'{what}: controls found')
    for kind, w in found:
        ok(starting(kind, w) == in_use(kind, w), f'{what}: {w.key} starts at {starting(kind, w)}, results use {in_use(kind, w)}')


def results(at):
    return [(m.label, m.value) for m in at.metric], files.get('scenario.csv')


def check_redraw(at, what):
    """The browser draws all controls again and returns their starting values with the next click."""
    run(at)
    before = results(at)
    ok(before[0] and before[1], f'{what}: result and download present')
    for kind, w in controls(at):
        value = starting(kind, w)
        if kind in ('radio', 'selectbox'):
            w.set_value(next(x for x in CHOICES[w.key] if w.format_func(x) == value))
        elif value is not None:
            w.set_value(type(w.value)(value) if w.value is not None else value)
    run(at)
    ok(results(at) == before, f'{what}: result or download changed after the controls were drawn again')


def start():
    at = opened()
    check_start(at, 'first opening')
    ok(at.radio(key='sim_outlook').value == 'Expected', 'the Simulator opens on the Expected outlook')
    for preset, (stores, fee) in PRESETS.items():
        run(at.selectbox(key='sim_preset').set_value(preset))
        ok([at.slider(key=preset + c).value for c in CITIES] == [int(n) for n in stores], f'{preset}: stores')
        ok(at.checkbox(key=preset + 'fee').value == (fee is None), f'{preset}: the existing delivery-fee policy')
        ok(fee is None or at.slider(key=preset + 'flat').value == fee, f'{preset}: fee')
        for outlook in CASES:
            run(at.radio(key='sim_outlook').set_value(outlook))
            check_start(at, f'{preset}, {outlook}')
    run(at.radio(key='sim_period').set_value(PERIODS[1]))
    for view in VIEWS:
        run(at.radio(key='sim_view').set_value(view))
        check_start(at, f'recorded period, {view}')


def redraw():
    at = opened()
    check_redraw(at, 'today’s plan')
    run(at.selectbox(key='sim_preset').set_value(REC))
    for outlook in CASES:
        run(at.radio(key='sim_outlook').set_value(outlook))
        check_redraw(at, f'recommended plan, {outlook}')
    run(at.button(key='sim_save_btn').click())
    ok(not at.session_state[SHORT], 'the recommended plan is recognised, not saved as a new plan')
    for key, value in (('Mumbai', 4), ('rider', 5), ('basket', 10), ('disc', 5), ('hours', 3)):
        run(at.slider(key=REC + key).set_value(value))
        ok(at.slider(key=REC + key).value == value, f'{key} keeps the user’s setting')
    check_redraw(at, 'changed plan')
    run(at.button(key='sim_save_btn').click())
    p = at.session_state[SHORT][0]
    ok((p['sites'][list(CITIES).index('Mumbai')], p['rider'], p['discount'], p['hours'], p['fee']) == (4, 5, 5, 3, 35)
       and abs(p['basket'] - 1.1) < 1e-9, 'the saved plan holds the settings shown')


def saved():
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))
    run(at.slider(key=REC + 'flat').set_value(40))
    check_start(at, '₹40 fee, no share entered')
    ok(at.number_input(key=REC + 'resp40').value is None and not at.metric, 'an untested fee waits for the user’s share')
    run(at.number_input(key=REC + 'resp40').set_value(80))
    run(at.slider(key=REC + 'rider').set_value(5))
    check_start(at, '₹40 fee, 80% entered')
    check_redraw(at, '₹40 fee, 80% entered')
    run(at.button(key='sim_save_btn').click())
    plan = dict(at.session_state[SHORT][0])
    before = results(at)
    run(at.sidebar.radio(key='nav').set_value('Executive Overview'))
    run(at.button(key='open_Plan A').click())
    ok(at.selectbox(key='sim_preset').value == REC and results(at) == before, 'a saved plan reopens with the same result')
    check_start(at, 'saved plan opened')
    check_redraw(at, 'saved plan opened')
    run(at.button(key='sim_save_btn').click())
    ok(len(at.session_state[SHORT]) == 1 and same(at.session_state[SHORT][0], plan), 'the reopened plan is still the saved plan')
    run(at.radio(key='sim_view').set_value(VIEWS[3]))
    run(at.selectbox(key='screen_pick').set_value(1))
    run(at.button(key='screen_open').click())
    check_start(at, 'screened plan opened')
    check_redraw(at, 'screened plan opened')


def live():
    """The result panel and both charts follow every setting. Each plotted value is worked out again and compared with the download."""
    at = opened()
    base = S.base_of(calculate(read()))
    near = lambda a, b, what: ok(abs(a - b) < 1e-6, f'{what}: {a} is not {b}')
    said = lambda: ' '.join(re.sub(r'<[^>]+>', '', e.proto.body) for e in at.main.get('html'))
    spaced = lambda: ' '.join(' '.join(re.sub(r'<[^>]+>', ' ', e.proto.body).split()) for e in at.main.get('html'))
    total = lambda plan, outlook, **k: float(S.run(base, plan, outlook, **k).scenario.sum())

    def charts():
        drawn = {f['layout'].get('meta'): f for f in (json.loads(c.proto.spec) for c in at.get('plotly_chart'))}
        return drawn.get('contribution by plan'), next((f for k, f in drawn.items() if str(k).startswith('sensitivity: ')), None)

    def follows(what, plan, outlook='Expected', **k):
        """plan: the settings now on screen. The starting plan is always the preset as offered."""
        begin = S.plan_of(plan['preset'], *PRESETS[plan['preset']])
        shared = {a: v for a, v in k.items() if a in ('forecast', 'volume')}
        want, first, now = total(plan, outlook, **k), total(begin, outlook, **shared), total(S.TODAY_PLAN, outlook, **shared)
        by_plan, curve = charts()
        bars = {re.sub('<.*?>', '', a): b for a, b in zip(by_plan['data'][0]['y'], by_plan['data'][0]['x'])}
        near(bars['Selected plan'], want, what + ', selected plan'), near(bars['Current operation'], now, what + ', current operation')
        if not same(begin, S.TODAY_PLAN):
            near(bars['Starting plan'], first, what + ', starting plan')
        if not same(begin, RECOMMENDED_PLAN):
            near(bars['Recommended plan'], total(RECOMMENDED_PLAN, outlook, **shared), what + ', recommended plan')
        flat = lambda v: '₹0' if abs(v) < .5 else signed(v)
        ok([(m.label, m.value) for m in at.metric][:4] == [('Current operation', lakh(now)), ('Selected plan', lakh(want)), ('Change vs current', flat(want - now)),
                                                             ('Change vs starting plan', flat(want - first))], f'{what}: result cards {[m.value for m in at.metric][:4]}')
        t = S.totals(S.run(base, plan, outlook, **k))
        bar = next(e.proto.body for e in at.get('html') if 'class="no-orders"' in e.proto.body)
        ok(f'Projected orders<b>{t["orders"]:,.0f}</b>' in bar, what + ': projected orders')
        if t['break_even'] is None:
            ok('Break-even orders<b>Not reachable</b>' in bar and 'class="track"' not in bar, what + ': no marker without a break-even')
        else:
            gap = t['orders'] - t['break_even']
            ok(f'Break-even orders<b>{t["break_even"]:,}</b>' in bar and f'{abs(gap):,.0f} <small>({gap / t["break_even"]:+.1%})'.replace('-', '−') in bar
               and ('Order surplus' in bar) == (gap >= 0), what + ': order gap')
            fill, mark = float(re.search(r'width:([\d.]+)%', bar).group(1)), float(re.search(r'<u style="left:([\d.]+)%', bar).group(1))
            ok(abs(fill / mark - t['orders'] / t['break_even']) < .01 and max(fill, mark) < 100, what + ': bar and marker are to scale')
        shown = [a['text'] for a in by_plan['layout']['annotations']]
        ok(shown == [f'<b>{signed(v, lambda z: money(z, 0))}</b>' for v in by_plan['data'][0]['x']], what + ': figures beside the bars')
        if 'scenario.csv' in files:              # offered in the first detailed view
            f = pd.read_csv(io.BytesIO(files['scenario.csv']), encoding='utf-8-sig')
            near(f.scenario.sum(), bars['Selected plan'], what + ', download'), near(f.baseline.sum(), bars['Current operation'], what + ', download baseline')
        if not S.run(base, plan, outlook, **k).orders.sum():
            return ok(curve is None, what + ': no curve without orders')
        x, y = curve['data'][0]['x'], curve['data'][0]['y']
        if curve['layout']['meta'] == 'sensitivity: rider':
            ok(plan['rider'] in x and len(x) >= 6 and min(x) >= -30 and max(x) <= 50, what + ': the curve covers the selected rider pay')
            for v, c in zip(x, y):
                near(c, total(dict(plan, rider=v), outlook, **k), f'{what}, rider pay {v}')
            near(y[x.index(plan['rider'])], bars['Selected plan'], what + ', selected point')
            ok(sum(s > 10 for s in curve['data'][0]['marker']['size']) == 1, what + ': one point is marked')
        ok([c for c in y if abs(c - bars['Selected plan']) < 1e-6], what + ': the selected plan is on the chart')

    today, pilot = dict(S.TODAY_PLAN), dict(RECOMMENDED_PLAN)
    follows('first opening', today)
    run(at.selectbox(key='sim_preset').set_value(REC))
    for o in ('Cautious', 'Optimistic', 'Expected'):
        run(at.radio(key='sim_outlook').set_value(o))
        follows(f'pilot, {o}', pilot, o)
        extra = float(S.assumptions(o).extra)
        ok(('of service cost per order' in said()) == (extra > 0) and 'Rider pay: ₹58 base, no change = ₹58 per order' in said(), f'{o}: service cost is not called rider pay')
    ok('No changes from the starting plan' in said() and 'Break-even: at most ₹62.02 (+₹4.02 on the ₹58 base). The selected ₹58 meets it.' in said(), 'pilot limit')

    run(at.slider(key=REC + 'rider').set_value(5))
    follows('rider +5', dict(pilot, rider=5))
    ok('₹58 base + ₹5 extra = ₹63 per order' in said() and at.metric[1].value == '−₹12,044' and at.metric[3].value == '−₹61,461', 'approved example: ₹5 more rider pay')
    ok('Changed from the starting plan: rider pay +₹5 per order.' in said() and 'The selected ₹63 misses it.' in said() and 'Rider expenditure per order ₹58 +₹5 ₹63' in spaced(), 'the change is named')
    run(at.radio(key='sim_outlook').set_value('Cautious'))
    follows('rider +5, Cautious', dict(pilot, rider=5), 'Cautious')
    ok('₹58 base + ₹5 extra = ₹63 per order' in said() and 'also adds ₹5 of service cost' in said()
       and 'Rider expenditure per order ₹58 +₹5 ₹63' in spaced() and 'Extra service cost per order (Cautious case) ₹0 +₹5 ₹5' in spaced(), 'rider pay and service cost are counted apart')
    run(at.button(key='sim_reset').click())
    ok(at.radio(key='sim_outlook').value == 'Cautious' and at.slider(key=REC + 'rider').value == 0, 'reset clears the settings and keeps the planning case')
    follows('reset, Cautious', pilot, 'Cautious')
    run(at.radio(key='sim_outlook').set_value('Expected'))
    follows('reset', pilot)
    ok(at.metric[1].value == '₹49,416' and 'Break-even 11,608' in said(), 'reset restores the pilot')

    for r in (-30, -10, 11, 50):
        run(at.slider(key=REC + 'rider').set_value(r))
        follows(f'rider {r}', dict(pilot, rider=r))
    run(at.slider(key=REC + 'rider').set_value(-10))
    ok('₹58 base − ₹10 reduction = ₹48 per order' in said(), 'lower rider pay')
    plan = dict(pilot, rider=-10)
    for key, value, change in (('Mumbai', 4, dict(sites=[3, 3, 3, 4])), ('flat', 25, dict(fee=25)), ('basket', 10, dict(basket=1.1)), ('disc', 5, dict(discount=5)), ('hours', 3, dict(hours=3))):
        run(at.slider(key=REC + key).set_value(value))
        plan = dict(plan, **change)
        follows(f'{key} {value}', plan)
    run(at.slider(key=REC + 'Expectedckeep').set_value(80))
    run(at.slider(key=REC + 'Expectedavoid').set_value(60))
    follows('kept and saved', plan, keep=.8, avoid=.6)
    ok('80% of demand retained after closures' in said() and '60% of closed-store cost saved' in said(), 'changed assumptions are named')
    run(at.radio(key='sim_period').set_value(PERIODS[1]))
    follows('recorded period', plan, keep=.8, avoid=.6, forecast=False)
    run(at.radio(key='sim_period').set_value(PERIODS[0]))
    run(at.button(key='sim_reset').click())
    follows('reset after many changes', pilot)
    run(at.slider(key=REC + 'Expectedckeep').set_value(0))
    follows('no orders', pilot, keep=0)
    run(at.button(key='sim_reset').click())

    # An untested fee: nothing from the last plan may stay on screen
    files.clear()
    run(at.slider(key=REC + 'flat').set_value(40))
    ok(charts() == (None, None) and not at.metric and 'scenario.csv' not in files and at.button(key='sim_save_btn').disabled and 'One input needed' in said(), 'no stale result')
    ok('Rider pay: ₹58 base' in said(), 'rider pay is known without an answer about the fee')
    run(at.number_input(key=REC + 'resp40').set_value(80))
    follows('₹40, 80% kept', dict(pilot, fee=40, response=.8))
    run(at.button(key='sim_reset').click())
    follows('reset from an untested fee', pilot)
    for preset, start_ in PRESETS.items():
        run(at.selectbox(key='sim_preset').set_value(preset))
        follows(preset, S.plan_of(preset, *start_))
    run(at.selectbox(key='sim_preset').set_value(REC))
    for view in VIEWS:
        run(at.radio(key='sim_view').set_value(view))
        follows(f'view {view}', pilot)


def by_hand(base, plan, outlook='Expected', forecast=True, keep=None, avoid=None, loss=0, cost=0, demand=None):
    """Contribution, orders and store costs written out from the recorded averages and the study's assumptions, without the dashboard's calculation."""
    c, a = S.config(), S.assumptions(outlook)
    nights, split = (28, c['city_demand']) if forecast else (56, base.orders.to_dict())
    demand = demand if demand is not None else a.demand if forecast else base.orders.sum()
    keep, avoid = a.retention if keep is None else keep, a.avoidable if avoid is None else avoid
    changed = plan['fee'] is not None or min(plan['sites']) < 4
    paid = 1 + a.transfer * (c['paid_ratio'] - 1)
    price = {None: 1, 0: 1 + c['free_transfer'] * (c['free_ratio'] - 1), 25: paid, 35: paid * a.response35}.get(plan['fee'], paid * (plan.get('response') or 0))
    money_, orders_, fixed_ = 0, 0, 0
    for city, stores in zip(CITIES, plan['sites']):
        r = base.loc[city]
        orders = (demand * split[city] / sum(split[x] for x in CITIES) * price * c['hours_kept'][plan['hours']][city] * (a.service if changed else 1) * (1 - loss)
                  * (keep if stores < 4 else 1))
        each = (.22 * (r.gmv / r.orders * plan['basket'] - r.discounts / r.orders - plan['discount']) + (r.fees / r.orders if plan['fee'] is None else plan['fee'])
                - r.riders / r.orders - plan['rider'] - r.packaging / r.orders - (a.extra if changed else 0) - cost)
        fixed = 2300 * nights * (4 - (4 - stores) * avoid)
        money_, orders_, fixed_ = money_ + orders * each - fixed, orders_ + orders, fixed_ + fixed
    return money_, orders_, fixed_


def vary():
    at = opened()
    base = S.base_of(calculate(read()))
    near = lambda a, b, what, tol=1e-5: ok(abs(a - b) < tol, f'{what}: {a} is not {b}')
    said = lambda: ' '.join(re.sub(r'<[^>]+>', '', e.proto.body) for e in at.main.get('html'))
    chart = lambda: next(f for f in (json.loads(c.proto.spec) for c in at.get('plotly_chart')) if str(f['layout'].get('meta')).startswith('sensitivity: '))
    k = dict(outlook='Expected', forecast=True, keep=None, avoid=None)

    # The current operation in every case: 16 stores and today's fees, at the demand of that case and nothing else
    for o in (*R.OUTLOOKS, 'Optimistic'):
        now = by_hand(base, S.TODAY_PLAN, o)[0]
        near(now, S.totals(S.run(base, S.TODAY_PLAN, o))['scenario'], 'current operation ' + o)
        near(now, S.totals(S.run(base, RECOMMENDED_PLAN, o))['baseline'], 'baseline of the pilot ' + o)
        near(by_hand(base, RECOMMENDED_PLAN, o)[0], S.totals(S.run(base, RECOMMENDED_PLAN, o))['scenario'], 'pilot ' + o)

    LABEL = {'fee': {'Existing policy': None, 'Free': 0}, 'hours': {f'Until {h} am': h for h in (1, 2, 3, 4)}}

    def checked(key, plan, now, **own):
        """Every plotted value of the variable on the chart, by hand."""
        ok(at.selectbox(key='sim_vary').value == key, f'{key} is on the chart, not {at.selectbox(key="sim_vary").value}')
        f = chart()
        ok(f['layout']['meta'] == 'sensitivity: ' + key, key + ' is drawn')
        d, q = f['data'][0], {**k, **own}
        at_values = [LABEL.get(key, {}).get(v, v) for v in d['x']] if d['type'] == 'bar' else d['x']
        if d['type'] == 'bar':
            at_values = [int(str(v).strip('₹')) if v is not None else None for v in at_values]
            ok(len(f['data']) == 1, key + ': separate options are not joined by a line')
        for v, y in zip(at_values, d['y']):
            p, s = dict(plan), dict(q)
            if key == 'delay':
                near(y, R.on_time(v), f'delay {v}')
                continue
            if key.startswith(V.STORE):
                p['sites'] = [v if c == key[len(V.STORE):] else n for c, n in zip(CITIES, p['sites'])]
            elif key == 'fee':
                p['fee'] = v
            elif key == 'response':
                p['response'] = v / 100
            elif key == 'basket':
                p['basket'] = 1 + v / 100
            elif key == 'demand':
                s['demand'] = v
            elif key in ('keep', 'avoid', 'loss'):
                s[key] = v / 100
            elif key == 'cost':
                s['cost'] = v
            else:
                p[key] = v
            near(y, by_hand(base, p, **s)[0], f'{key} at {v}')
        ok(now in at_values, f'{key}: the selected value {now} is on the chart')
        if d['type'] != 'bar':
            ok(d['marker']['size'][at_values.index(now)] == max(d['marker']['size']) and sorted(d['marker']['size'])[-2] < max(d['marker']['size']), key + ': one selected point')
            even = [t for t in f['data'] if t.get('marker', {}).get('symbol') == 'line-ns']
            signs = {y > 0 for y in d['y']}
            ok(key == 'delay' or bool(even) == (len(signs) == 2), key + ': break-even is marked when the line crosses zero')
        else:
            ok([w > 0 for w in d['marker']['line']['width']] == [v == now for v in at_values], key + ': the selected option is outlined')
            if key == 'fee':
                ok(set(at_values) <= {None, 0, 25, 35, plan['fee']}, 'no untested fee is added')
        return f

    pilot = dict(RECOMMENDED_PLAN)
    run(at.selectbox(key='sim_preset').set_value(REC))
    checked('rider', pilot, 0)
    # Automatic choice: each setting brings up its own variable
    moves = [('rider', 'rider', 3, dict(rider=3)), ('flat', 'fee', 25, dict(fee=25)), *[(c, V.STORE + c, 2, None) for c in CITIES], ('basket', 'basket', 10, dict(basket=1.1)),
             ('disc', 'discount', 4, dict(discount=4)), ('hours', 'hours', 3, dict(hours=3)), ('Expectedckeep', 'keep', 85, None), ('Expectedavoid', 'avoid', 60, None)]
    plan = dict(pilot)
    for control, key, value, change in moves:
        run(at.slider(key=REC + control).set_value(value))
        if control in CITIES:
            plan['sites'] = [value if c == control else n for c, n in zip(CITIES, plan['sites'])]
        elif change:
            plan.update(change)
        else:
            k[key] = value / 100
        checked(key, plan, value)
    # Manual choice: every other variable, with all of these changes still in place (combined pressures)
    keys = [x for x in V.ORDER if x != 'response']
    ok(list(at.selectbox(key='sim_vary').options) == [V.NAMES[x] for x in keys], 'variables that apply')
    now = {'rider': 3, 'fee': 25, 'keep': 85, 'avoid': 60, 'basket': 10, 'discount': 4, 'hours': 3, 'loss': 0, 'cost': 0, 'delay': 0,
           'demand': float(S.assumptions('Expected').demand), **{V.STORE + c: 2 for c in CITIES}}
    for o in ('Cautious', 'Expected'):
        run(at.radio(key='sim_outlook').set_value(o))
        if o == 'Expected':                          # a planning case always opens with its own stated assumptions
            ok([at.slider(key=REC + 'Expected' + c).value for c in ('ckeep', 'avoid')] == [95, 75], 'case assumptions')
            at.slider(key=REC + 'Expectedckeep').set_value(85)
            run(at.slider(key=REC + 'Expectedavoid').set_value(60))
        k.update(outlook=o, keep=None if o == 'Cautious' else .85, avoid=None if o == 'Cautious' else .6)
        shown = {**now, 'demand': float(S.assumptions(o).demand), **({} if o == 'Expected' else {'keep': round(100 * S.assumptions(o).retention), 'avoid': round(100 * S.assumptions(o).avoidable)})}
        for x in keys:
            run(at.selectbox(key='sim_vary').set_value(x))
            checked(x, plan, shown[x])
    run(at.selectbox(key='sim_vary').set_value('demand'))
    run(at.radio(key='sim_period').set_value(PERIODS[1]))
    k['forecast'] = False
    checked('demand', plan, float(base.orders.sum()))
    run(at.radio(key='sim_period').set_value(PERIODS[0]))
    run(at.button(key='sim_reset').click())
    k.update(forecast=True, keep=None, avoid=None)
    checked('demand', pilot, float(S.assumptions('Expected').demand))
    ok('Break-even: at least 13,324' in said(), 'demand limit equals the pilot’s own minimum')

    # Several controls before one run: the last one wins, and no setting is lost
    at.slider(key=REC + 'basket').set_value(-5)
    at.slider(key=REC + 'disc').set_value(6)
    run(at.slider(key=REC + 'rider').set_value(2))
    ok(at.selectbox(key='sim_vary').value in ('basket', 'discount', 'rider') and [at.slider(key=REC + x).value for x in ('basket', 'disc', 'rider')] == [-5, 6, 2], 'rapid changes')
    checked(at.selectbox(key='sim_vary').value, dict(pilot, basket=.95, discount=6, rider=2), {'basket': -5, 'discount': 6, 'rider': 2}[at.selectbox(key='sim_vary').value])
    run(at.button(key='sim_reset').click())

    # Closures undone: retention and store savings no longer change anything, so they leave the list
    run(at.selectbox(key='sim_vary').set_value('keep'))
    for c in CITIES:
        at.slider(key=REC + c).set_value(4)
    run(at)
    ok(at.selectbox(key='sim_vary').value not in ('keep', 'avoid') and V.NAMES['keep'] not in at.selectbox(key='sim_vary').options, 'variables that do not apply are not offered')
    run(at.button(key='sim_reset').click())
    # From 16 stores, closing one uses the share kept that the planning case states
    run(at.selectbox(key='sim_preset').set_value('Universal paid delivery'))
    run(at.selectbox(key='sim_vary').set_value(V.STORE + 'Mumbai'))
    checked(V.STORE + 'Mumbai', S.plan_of('x', '4444', 25), 4)
    run(at.selectbox(key='sim_preset').set_value(REC))

    # An untested fee: no chart before the answer, then its own response is the variable and its own bar is the only new fee
    run(at.slider(key=REC + 'flat').set_value(45))
    ok(not [1 for c in at.get('plotly_chart') if str(json.loads(c.proto.spec)['layout'].get('meta')).startswith('sens')], 'no chart without an answer')
    run(at.number_input(key=REC + 'resp45').set_value(70))
    p45 = dict(pilot, fee=45, response=.7)
    checked('response', p45, 70)
    need = S.fee_needs(base, p45)['break_even'][0]
    ok(f'Break-even: at least {-(-round(need * 1000, 6) // 1) / 10:g}%' in said(), 'the threshold equals the stated requirement')
    run(at.selectbox(key='sim_vary').set_value('fee'))
    f = checked('fee', p45, 45)
    ok('there is no evidence on demand' in said() and '₹45' in f['data'][0]['x'], 'fee evidence is named')
    run(at.button(key='sim_reset').click())

    # Service risk and delays set further down the page
    run(at.radio(key='sim_view').set_value(VIEWS[2]))
    run(at.slider(key='risk_cost').set_value(3))
    checked('cost', pilot, 3)
    run(at.slider(key='risk_loss').set_value(4))
    checked('loss', pilot, 4, cost=3)
    run(at.selectbox(key='sim_vary').set_value('cost'))
    checked('cost', pilot, 3, loss=.04)
    ok('The headline result does not include these further risks' in said() and at.metric[1].value == '₹49,416', 'further risk stays apart from the result')
    run(at.radio(key='sim_view').set_value(VIEWS[4]))
    run(at.slider(key='cmp_Moderate_delay').set_value(2))
    checked('delay', pilot, 2)
    ok(f'{R.on_time(2):.1%} would be on time, against 80.3% recorded' in said() and 'no data links rider pay or closures to delivery speed' in said(), 'delay is hypothetical and has no money effect')

    # Nothing to earn: no orders, and a loss on every order
    run(at.radio(key='sim_view').set_value(VIEWS[0]))
    run(at.slider(key=REC + 'Expectedckeep').set_value(0))
    ok('Break-even: not reachable. This plan has no orders.' in said() and 'Projected orders0' in said(), 'no orders')
    ok(not [s for s in at.selectbox if s.key == 'sim_vary'], 'without orders there is nothing to vary')
    run(at.button(key='sim_reset').click())
    run(at.slider(key=REC + 'flat').set_value(0))
    run(at.slider(key=REC + 'rider').set_value(50))
    ok('Break-even: not reachable. Each order costs more than it earns' in said() and 'Break-even: at most ₹34.74 (−₹23.26 on the ₹58 base)' in said(), 'loss per order')
    checked('rider', dict(pilot, fee=0, rider=50), 50)
    run(at.slider(key=REC + 'disc').set_value(150))
    checked('discount', dict(pilot, fee=0, rider=50, discount=150), 150)
    ok('No value of this setting alone brings the plan to break-even' in said(), 'no threshold is invented')


def plans():
    at = opened()
    base = S.base_of(calculate(read()))
    near = lambda a, b, what: ok(abs(a - b) < .006, f'{what}: {a} is not {b}')
    said = lambda: ' '.join(re.sub(r'<[^>]+>', '', e.proto.body) for e in at.main.get('html'))
    full = lambda v: signed(v, lambda z: money(z, 0))
    keys = lambda: {b.key for b in at.main.get('button')}

    def tuned(outlook, period, name, keep, avoid, loss=0, cost=0, go=True, **settings):
        run(at.selectbox(key='sim_preset').set_value(REC))
        run(at.radio(key='sim_view').set_value(VIEWS[0]))
        run(at.radio(key='sim_outlook').set_value(outlook))
        run(at.radio(key='sim_period').set_value(PERIODS[period]))
        run(at.button(key='sim_reset').click())
        for c, v in {**settings, outlook + 'ckeep': keep, outlook + 'avoid': avoid}.items():
            run(at.slider(key=REC + c).set_value(v))
        if loss or cost:
            run(at.radio(key='sim_view').set_value(VIEWS[2]))
            run(at.slider(key='risk_loss').set_value(loss))
            run(at.slider(key='risk_cost').set_value(cost))
        at.text_input(key='sim_name').set_value(name)
        run(at.button(key='sim_save_go' if go else 'sim_save_btn').click())

    tuned('Cautious', 0, 'Lower pay <b>', 80, 60, 5, 2, rider=-6, Mumbai=4, basket=5, disc=3, hours=3)
    ok(at.title[0].value == 'Executive Overview' and at.radio(key='ov_compare').value == 'saved', 'saving opens the comparison')
    q = at.session_state[SHORT][0]
    ok(q['name'] == 'Lower pay b' and q['settings'] == dict(outlook='Cautious', forecast=True, keep=.8, avoid=.6, loss=5, cost=2), f'every setting is stored: {q}')
    a = S.plan_of(REC, [3, 3, 3, 4], 35, rider=-6, basket=1.05, discount=3, hours=3)
    ok(same(q, a), 'the plan is stored')
    held = by_hand(base, a, 'Cautious', keep=.8, avoid=.6, loss=.05, cost=2)[0]
    ok(f'As saved: {full(held)}' in said() and '80% of demand retained after closures' in said() and '5% further orders lost to poor service' in said() and '₹2 further cost per order' in said(), 'result as saved')
    row = next(e.proto.body for e in at.get('html') if e.proto.body.startswith('<div class="no-row">') and full(by_hand(base, a)[0]) in e.proto.body)
    for o in ('Expected', 'Moderate', 'Severe'):
        ok(f'>{full(by_hand(base, a, o)[0])}</b>' in row, 'comparable result ' + o)
    f = pd.read_csv(io.BytesIO(files['plan_shortlist.csv']), encoding='utf-8-sig').set_index('plan')
    near(f.result_as_saved['Lower pay b'], held, 'file as saved'), near(f.severe_4_weeks['Lower pay b'], by_hand(base, a, 'Severe')[0], 'file severe')
    near(f.moderate_4_weeks['Recommended'], by_hand(base, RECOMMENDED_PLAN, 'Moderate')[0], 'file moderate')

    # Open a copy: everything is back, the result is the same, and the saved plan does not change when the copy does
    run(at.button(key='open_Lower pay b').click())
    ok((at.radio(key='sim_outlook').value, at.radio(key='sim_period').value, at.radio(key='sim_view').value) == ('Cautious', PERIODS[0], VIEWS[2]), 'case, period and view restored')
    ok([at.slider(key=REC + c).value for c in ('Mumbai', 'rider', 'basket', 'disc', 'hours', 'Cautiousckeep', 'Cautiousavoid')] == [4, -6, 5, 3, 3, 80, 60]
       and [at.slider(key=c).value for c in ('risk_loss', 'risk_cost')] == [5, 2], 'settings restored')
    ok(at.metric[1].value == lakh(by_hand(base, a, 'Cautious', keep=.8, avoid=.6)[0]) and {m.label: m.value for m in at.metric}['Contribution with these risks'] == lakh(held), 'results restored')
    check_start(at, 'plan with its own settings opened')
    run(at.button(key='sim_save_btn').click())
    ok(len(at.session_state[SHORT]) == 1, 'an unchanged copy is not saved twice')
    run(at.slider(key=REC + 'rider').set_value(-5))
    at.text_input(key='sim_name').set_value('lower PAY b')
    run(at.button(key='sim_save_btn').click())
    ok(len(at.session_state[SHORT]) == 1, 'a name is used once')
    at.text_input(key='sim_name').set_value('')
    run(at.button(key='sim_save_btn').click())
    ok([p['name'] for p in at.session_state[SHORT]] == ['Lower pay b', 'Plan A'] and at.session_state[SHORT][0]['rider'] == -6 and at.session_state[SHORT][1]['rider'] == -5, 'the copy is a new plan')

    # The recorded period has 56 nights: shown apart, never in the 28-night rows
    tuned('Expected', 1, 'Replay', 95, 75, rider=1)
    replay = S.plan_of(REC, '3333', 35, rider=1)
    ok(f'As saved: {full(by_hand(base, replay, forecast=False, keep=.95)[0])}' in said() and 'do not compare it with the 28-night rows' in said() and '56 recorded nights' in said(), 'period is named')
    ok(any(full(by_hand(base, replay)[0]) in e.proto.body for e in at.get('html') if e.proto.body.startswith('<div class="no-row">')), 'the row uses 28 nights')
    ok('Saved plans (3/3)' in at.radio(key='ov_compare').options, 'plan count')
    run(at.button(key='open_Replay').click())
    ok(at.radio(key='sim_period').value == PERIODS[1] and at.button(key='sim_save_go').disabled and at.button(key='sim_save_btn').disabled, 'period restored; three plans is the limit')
    run(at.button(key='sim_compare_btn').click())

    # Selecting and removing. The recommendation never changes
    box = lambda: next(e.proto.body for e in at.get('html') if 'no-plan"' in e.proto.body)
    first = box()
    for ident in ('_now', '_pilot', 'Lower pay b', 'Plan A', 'Replay'):
        run(at.button(key='ov_plan_' + ident).click())
        ok(('rm_' + ident in keys()) == (not ident.startswith('_')) and box() == first, 'selected ' + ident)
    run(at.button(key='rm_Replay').click())
    ok([p['name'] for p in at.session_state[SHORT]] == ['Lower pay b', 'Plan A'] and 'ov_plan_Replay' not in keys() and 'Recommended pilot.' in said(), 'removed; the pilot is selected')
    run(at.radio(key='ov_compare').set_value('risk'))
    ok('ov_case_Severe' in keys() and not any(k.startswith('ov_plan_') for k in keys() if k), 'back to the pilot comparison')
    run(at.sidebar.radio(key='nav').set_value('Demand Forecasting'))
    run(at.sidebar.radio(key='nav').set_value('Executive Overview'))
    ok(at.radio(key='ov_compare').value == 'risk' and len(at.session_state[SHORT]) == 2, 'the open comparison and the saved plans survive a change of page')
    fresh = opened()
    ok(SHORT not in fresh.session_state or not fresh.session_state[SHORT], 'another session sees no saved plan')


if __name__ == '__main__':
    PARTS = {'start': start, 'redraw': redraw, 'saved': saved, 'live': live, 'vary': vary, 'plans': plans}
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part not in ('all', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, check in PARTS.items():
        if part in ('all', name):
            check()
    print(f'PASS · {part} · {passed} simulator control checks')
