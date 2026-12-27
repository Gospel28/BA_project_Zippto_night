"""Executive brief for the Overview page.

Presentation only. The plan box and plan comparison use the shared calculation in nightowl/scenario.py, which the
Simulator also uses. Everything else is read from existing validated outputs:
- nightowl/summary.parquet (via the df passed in) for the network night totals
- nightowl/effects.csv for the free-delivery experiment
- reports/scenarios/<Stage 8 run>/ decisions/final_decision_matrix.csv, decisions/network_stress_tests.csv,
  metadata/stress_assumptions.csv, pricing/delivery_fee_reference_comparison.csv and
  findings/scenario_findings_register.csv for the plan.
The recommendation (3 stores per city at ₹35) is the Stage 8 priority pilot in
docs/Zippto_Stage_8_Scenario_Simulation.md.
"""
import html
import math
import pandas as pd
import streamlit as st
from .data import OUT
from .metrics import select
from .ui import money, lakh, signed, pick_rows, table, callout
from .explain import STAGE8_RANK, STRESS_NAME, stress_terms
from .feasibility import down
from .resilience import OUTLOOKS, outlooks
from .scenario import (is_custom, NIGHTS, STAGE8, RECOMMENDED_PLAN, TODAY_PLAN, assumptions, base_of, evaluate, limits, plan_of, run, same,
                       totals)
from .views.simulator import (MAX_PLANS, NOW_ROW, PILOT_ROW, SHORT, _remove, as_saved, describe, describe_own, load, own,
                              shortlist_panel, stated)
from .views.decision import everything
from .views.planning import VIEWS, screened

PILOT, FEE, TESTED = '3333', 35, 25
OPTIONS = ['3333', '3223', '2223', '2222']
STORES = {'4444': '16 stores · 4 per city', '3333': '12 stores · 3 per city',
          '3223': '10 stores · Bengaluru 3, Gurugram 2, Hyderabad 2, Mumbai 3',
          '2223': '9 stores · Bengaluru 2, Gurugram 2, Hyderabad 2, Mumbai 3', '2222': '8 stores · 2 per city'}


@st.cache_data(show_spinner=False)
def _stage8():
    m = pd.read_csv(STAGE8 / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
    s = pd.read_csv(STAGE8 / 'decisions' / 'network_stress_tests.csv', dtype={'configuration': str})
    a = pd.read_csv(STAGE8 / 'metadata' / 'stress_assumptions.csv')
    f = pd.read_csv(STAGE8 / 'findings' / 'scenario_findings_register.csv').set_index('finding_id')['value']
    try:
        fees = pd.read_csv(STAGE8 / 'pricing' / 'delivery_fee_reference_comparison.csv').delivery_fee.tolist()
    except FileNotFoundError:
        fees = None
    s = s[(s.configuration == PILOT) & (s.fee == FEE)].merge(a, on='stress_case')
    return m.set_index(['configuration', 'fee']), s, f, fees


_open_plan = load(RECOMMENDED_PLAN)          # opens the Simulator with the clean recommended plan loaded
_open_screen = load(RECOMMENDED_PLAN, VIEWS[3])
_open_risks = load(RECOMMENDED_PLAN, VIEWS[4])
TABS = {'risk': 'Pilot vs current', 'saved': 'Saved plans'}


def _ready():
    try:
        _stage8()
        return True
    except (FileNotFoundError, KeyError, IndexError):
        return False


def business_summary(df):
    """The answer to the original question, for the whole night service. It never follows the filters."""
    n = select(df).iloc[0]                                   # network · night · all weeks · both groups
    e = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    lift = e.loc['n', 'free'] / e.loc['n', 'control'] - 1
    drop = e.loc['margin', 'free'] - e.loc['margin', 'control']
    items = [('Performance', f'<b>{lakh(abs(n.cm))} {"lost" if n.cm < 0 else "earned"}</b> on {n.orders:,.0f} orders in 56 nights.'),
             ('Cause', f'Per order: {money((n.cm + n.fixed) / n.orders)} earned, {money(n.fixed / n.orders)} night store costs.'),
             ('Free delivery', f'<b>{lift:.1%} more orders</b>, but {money(-drop)} less per customer before store costs.')]
    if _ready():
        base = base_of(df)
        x, now = outlooks(base, RECOMMENDED_PLAN), totals(run(base, TODAY_PLAN))
        gain, severe = x['Expected']['improvement'], x['Severe']['improvement']
        items += [('Forecast demand', f'{now["orders"]:,.0f} orders in four weeks; today’s break-even is {now["break_even"]:,}.'),
                  ('Decision', '<b>Neither at full scale.</b> Pilot fewer stores with a paid fee.'),
                  ('Pilot outlook', f'{lakh(abs(gain))} {"better" if gain >= 0 else "worse"} than today if demand holds; '
                                    f'{lakh(abs(severe))} {"worse" if severe < 0 else "better"} in the Severe case.')]
    st.html('<div class="no-brief"><div class="no-cap"><h3>Executive business summary</h3><span>All four cities</span></div>'
            '<p>Expand free night delivery, or cut nights to stop losses?</p><div class="g">'
            + ''.join(f'<div><small>{a}</small>{b}</div>' for a, b in items) + '</div></div>')


def decision(df):
    """The recommended pilot against the current operation in four cases, or against the saved plans. Never follows the filters."""
    if not _ready():
        return
    base = base_of(df)
    cases = outlooks(base, RECOMMENDED_PLAN)
    saved = st.session_state.get(SHORT, [])
    with st.container(key='no_panel_decision'):
        st.html('<div class="no-cap"><span class="tag">Management recommendation</span><span>Simulated, 23 Nov – 20 Dec 2026, all four cities</span></div>'
                f'<div class="no-plan"><div class="h">Controlled 4-week pilot: 3 stores per city, ₹{FEE} delivery fee</div></div>')
        _warnings(everything(base), limits(cases['Expected'], RECOMMENDED_PLAN, base))
        left, right = st.columns([1.4, 1], vertical_alignment='center')
        with left:
            tab = st.radio('Comparison', list(TABS), horizontal=True, key='ov_compare', label_visibility='collapsed', on_change=_tab,
                           format_func=lambda k: TABS[k] + (f' ({len(saved)}/{MAX_PLANS})' if k == 'saved' else ''),
                           **_tab_now())
        right.html(f'<div class="no-cap end">{"28 nights, same demand. Moderate is hypothetical." if tab == "risk" else "Expected case, 28 nights"}</div>')
        if tab == 'risk':
            _against_current(cases)
        else:
            _against_saved(base, saved)


def _tab():
    st.session_state['ov_tab'] = st.session_state['ov_compare']


def _tab_now():
    """The open comparison is kept under its own name, so saving a plan in the Simulator can open it here."""
    st.session_state['ov_compare'] = st.session_state.get('ov_tab', 'risk')
    return {}


def _pick(key):
    def of(ident):
        def f():
            st.session_state[key] = ident
        return f
    return of


def _amount(v):
    return f'<b class="{"pos" if v >= 0 else "neg"}">{signed(v, lambda z: money(z, 0))}</b>'


def _against_current(cases):
    chosen = st.session_state.get('ov_case', 'Expected')
    values = [cases[o]['scenario'] for o in OUTLOOKS]
    low, high = min(0, *values), max(0, *values)
    at = lambda v: 100 * (v - low) / (high - low)

    def bar(v):
        return (f'<i class="spark"><u style="left:{at(0):.1f}%"></u><s class="{"pos" if v >= 0 else "neg"}" '
                f'style="left:{at(min(v, 0)):.1f}%;width:{100 * abs(v) / (high - low):.1f}%"></s></i>')
    pick_rows(['Scenario', 'Current operation', 'Pilot', 'Change'],
              [(o, o, [money(cases[o]['baseline'], 0), bar(cases[o]['scenario']) + _amount(cases[o]['scenario']),
                       signed(cases[o]['improvement'], lambda z: money(z, 0))]) for o in OUTLOOKS], chosen, 'ov_case', _pick('ov_case'))
    x = cases[chosen]
    gap = x['orders'] - x['break_even']
    text = f'{abs(gap):,.0f} orders {"above" if gap >= 0 else "below"} break-even: {x["orders"]:,.0f} projected, {x["break_even"]:,} needed.'
    if x['scenario'] < 0:
        text += (f' It still loses {lakh(x["improvement"])} less than the current operation.' if x['improvement'] >= 0 else
                 f' The current operation would lose {lakh(-x["improvement"])} less: stop the pilot if these pressures emerge.')
    if chosen == 'Moderate':
        text += ' This case sits halfway between Expected and Cautious.'
    left, right = st.columns([2, 1], vertical_alignment='center')
    left.html(f'<div class="no-say"><b>{chosen}.</b> {text}</div>')
    with right:
        st.button('Adjust pilot in Simulator  →', on_click=_open_plan, type='primary', key='open_plan', width='stretch',
                  help='Opens the Simulator with 3 stores per city and a ₹35 fee loaded.')
        st.button('Plan and risk comparison  →', on_click=_open_risks, type='tertiary', key='open_risks', width='stretch',
                  help='Downside cases, your own limits, rider cost, delays and a combined stress test.')


def _against_saved(base, saved):
    """Current operation, recommended pilot and saved plans on one basis: Expected case, 28 nights. A plan's own basis is named apart."""
    plans = [(NOW_ROW, 'Current operation', TODAY_PLAN), (PILOT_ROW, 'Recommended pilot', RECOMMENDED_PLAN)] + [(q['name'], q['name'], q) for q in saved]
    results = {i: outlooks(base, p) for i, _, p in plans}
    chosen = st.session_state.get('ov_plan', PILOT_ROW)
    if chosen not in results:
        chosen = PILOT_ROW

    def orders(x):
        if x['break_even'] is None:
            return 'Not reachable'
        gap = x['orders'] - x['break_even']
        return f'{x["break_even"]:,} <small>({abs(gap):,.0f} {"above" if gap >= 0 else "short"})</small>'
    pick_rows(['Plan', 'Contribution', 'Break-even orders', 'Moderate', 'Severe', 'Workload'],
              [(i, name, [_amount(results[i]['Expected']['scenario']), orders(results[i]['Expected']), _amount(results[i]['Moderate']['scenario']),
                          _amount(results[i]['Severe']['scenario']), '▲ Above usual peak' if results[i]['Expected']['above_peak'] else 'Within usual peak'])
               for i, name, _ in plans], chosen, 'ov_plan', _pick('ov_plan'))
    plan = next(p for i, _, p in plans if i == chosen)
    x = results[chosen]
    text = f'<b>{next(n for i, n, _ in plans if i == chosen)}.</b> {describe(plan)}.'
    if chosen != NOW_ROW:
        text += f' {signed(x["Expected"]["improvement"])} against the current operation.'
        if x['Expected']['above_peak']:
            text += f' ▲ Stores in {", ".join(x["Expected"]["above_peak"])} would exceed their usual peak.'
    if is_custom(plan['fee']):
        text += ' The fee response is your assumption, not validated.'
    if chosen in {q['name'] for q in saved}:
        held, q = as_saved(base, plan), own(plan)
        same_basis = not stated(plan) and q['outlook'] == 'Expected'
        if not same_basis:
            text += (f'<br><b>As saved: {signed(held["scenario"], lambda z: money(z, 0))}</b> ({describe_own(plan)}), against {money(held["baseline"], 0)} for the current operation on the same basis.'
                     + (' The period is 56 nights, so do not compare it with the 28-night rows above.' if not q['forecast'] else
                        ' The rows above use each case’s own assumptions, so that all plans can be compared.' if stated(plan) else ''))
    left, right = st.columns([2, 1], vertical_alignment='center')
    left.html(f'<div class="no-say">{text}</div>')
    with right:
        if chosen in {q['name'] for q in saved}:
            st.button('Edit a copy in Simulator  →', key='open_' + chosen, on_click=load(plan), type='primary', width='stretch',
                      help='Opens this plan with every setting it was saved with. The saved plan stays as it is; save your changes as a new plan.')
            st.button('Remove plan', key='rm_' + chosen, on_click=_remove(chosen), type='tertiary', width='stretch')
        else:
            st.button('Adjust pilot in Simulator  →', on_click=_open_plan, type='primary', key='open_plan', width='stretch')
    if not saved:
        st.caption('Save a variation in the Simulator to compare it here. The recommended pilot stays fixed.')


def conditions(df):
    """What to watch during the pilot and when to stop. The evidence stays folded."""
    n = select(df).iloc[0]                                   # network · night · all weeks · both groups
    if not _ready():
        return
    m, s, f, fees = _stage8()
    p = m.loc[(PILOT, FEE)]
    base = base_of(df)
    res = evaluate(base, RECOMMENDED_PLAN)
    x, lim = res['Expected'], limits(res['Expected'], RECOMMENDED_PLAN, base)
    today = x['baseline']
    k = pilot_limits(x, lim)
    _watch(k, n.service)
    with st.expander('Plan comparison: all cases'):
        shortlist_panel(df)
    with st.expander('Rationale and margin'):
        now = totals(run(base, TODAY_PLAN))
        callout(f'Projected orders ({x["orders"]:,.0f}) are only {lim["buffer_orders"]:,.0f} ({lim["buffer_share"]:.1%}) above break-even. '
                f'With low demand alone the result is {signed(lim["low_demand"])}; in the full Cautious case it is '
                f'{signed(res["Cautious"]["scenario"])}. ₹{FEE} has not been tested on customers yet, which is why this is a pilot.',
                'warn', 'Limited margin')
        st.caption(f'Recorded average: {money(n.unit)} per night order. {now["orders"]:,.0f} orders were forecast for 23 Nov – 20 Dec 2026. Today’s 16 stores need {now["break_even"]:,} to break even.')
        left, right = st.columns(2, gap='medium')
        with left:
            _why(m, fees)
        with right:
            _risk_card(p, s, lim, _unchanged(base, s))
        _screening(base)
    with st.expander('Pilot monitoring thresholds'):
        _monitoring(k, n.service)
    with st.expander('Stress tests and assumptions'):
        _risk(s)
    with st.expander('Alternative store set-ups'):
        _options(m, today)


def _warnings(d, lim):
    inside = d[d.within]
    left = int((inside.moderate > 0).sum())
    items = [f'<b>₹{FEE} is untested.</b>', f'<b>The margin is thin:</b> {lim["buffer_share"]:.1%} above break-even.',
             '<b>Capacity is unverified.</b>',
             (f'<b>None of the {len(inside)} set-ups</b> within usual peaks stays positive in Moderate.' if not left else
              f'<b>{left} of {len(inside)} set-ups</b> within usual peaks stay positive in Moderate.')]
    st.html('<div class="no-risks"><b>Key risks</b><div>' + ''.join(f'<span>{t}</span>' for t in items) + '</div></div>')


def _up(v):
    """Share as a percentage, rounded up, so keeping the share shown is always enough."""
    return math.ceil(round(v * 1000, 6)) / 10


def _watch(k, on_time):
    """The three indicators to follow during the pilot. The full list is in the monitoring section."""
    cells = [('Average orders, 12 stores combined', f'at least {math.ceil(k["orders_limit"]):,} a night', f'plan: {k["orders_plan"]:,.0f}'),
             (f'Orders kept at ₹{FEE}', f'at least {_up(k["fee_limit"]):.1f}%', f'plan: {k["fee_plan"]:.0%}'),
             ('Delivered on time', f'{on_time:.1%} recorded', 'target not set')]
    st.html('<div class="no-plan watch"><small>Conditions for expanding the pilot</small><div class="row">'
            + ''.join(f'<div>{a}<b>{b}</b>{c}</div>' for a, b, c in cells)
            + '</div><p>Each threshold assumes all other conditions remain at their planned values. Combined pressures may cause losses sooner.</p>'
            '<p><b>Stop and review</b> if any limit is missed. Not a network-wide rollout.</p></div>')


def _unchanged(base, s):
    """Today's set-up at the demand of each stress test, to show whether the plan would be better or worse than changing nothing."""
    demand = s.set_index('stress_case').demand
    return pd.Series({k: totals(run(base, TODAY_PLAN, volume=v))['scenario'] for k, v in demand.items()})


def pilot_limits(x, lim):
    """Where the recommended plan reaches zero when one assumption moves and all others stay at plan. Full precision.

    Uses the shared scenario results only: x = totals in the Expected outlook, lim = scenario.limits.
    """
    a = assumptions('Expected')
    return {'orders_plan': x['orders'] / NIGHTS, 'orders_limit': x['break_even'] / NIGHTS,
            'fee_plan': float(a.response35), 'fee_limit': float(a.response35) * x['fixed'] / x['variable'],
            'closure_plan': 1 - float(a.retention), 'closure_limit': lim['max_closure_loss'],
            'saving_plan': float(a.avoidable), 'saving_limit': lim['min_avoidable']}


def _monitoring(k, on_time):
    table(['Indicator', 'Plan assumes', 'Approximate break-even threshold', '<span class="l m">Management relevance</span>'], [
        ['<b>Night orders</b>', f'{k["orders_plan"]:,.0f} a night', f'{math.ceil(k["orders_limit"]):,} a night',
         '<span class="l m">Whether demand holds with fewer stores and a higher fee</span>'],
        [f'<b>Orders kept at the ₹{FEE} fee</b>', f'{k["fee_plan"]:.0%}', f'{_up(k["fee_limit"]):.1f}%', '<span class="l m">Whether customers accept the fee</span>'],
        ['<b>Orders lost where a store closes</b>', f'{k["closure_plan"]:.0%}', f'{down(100 * k["closure_limit"], 1):.1f}%', '<span class="l m">Whether customers use another store</span>'],
        ['<b>Closed-store costs saved</b>', f'{k["saving_plan"]:.0%}', f'{math.ceil(100 * k["saving_limit"])}%', '<span class="l m">Whether the saving is real</span>'],
        ['<b>Delivered on time</b>', f'{on_time:.1%} recorded (reference)', 'No tested limit: agree one before launch', '<span class="l m">Whether service holds in busier stores</span>'],
    ])
    st.caption('Each limit is a conditional estimate: one assumption moves and all others stay at plan. Limits are rounded to the safe side, so '
               'reaching one means contribution is at or just above zero. Smaller misses on several at once can '
               'also bring contribution to zero.')
    callout('Any limit above is crossed, several indicators slip together, finance cannot confirm the closed-store saving, or on-time delivery '
            'falls below the level agreed before launch. Decide in advance who can stop the pilot.', 'info', 'Reassessment criteria')


def _screening(base):
    d = screened(base)
    good = d[d.passes]
    first = len(good) and same(plan_of('', good.iloc[0].sites, good.iloc[0].fee), RECOMMENDED_PLAN)
    l, r = st.columns([3, 1], vertical_alignment='center')
    l.html(f'<div class="no-be"><b>{len(good)} of {len(d):,} set-ups pass both checks</b>: a positive expected contribution, and no city above its '
           'usual peak.' + (' The recommended plan has the highest expected contribution of those that pass.' if first else '')
           + ' This counts set-ups; it is not a chance of success.</div>')
    r.button('See plan screening  →', on_click=_open_screen, key='open_screen')


def _cell(v):
    return f'<td class="{"win" if v > 0 else "neg"}">{signed(v)}{" ✓" if v > 0 else ""}</td>'


def _why(m, fees):
    rows = ''
    for code in ('4444', PILOT):
        rows += (f'<tr><td>{STORES[code]}{" (as today)" if code == "4444" else ""}</td>'
                 f'{_cell(m.loc[(code, TESTED)].net_contribution)}{_cell(m.loc[(code, FEE)].net_contribution)}</tr>')
    tried = (' We modelled ' + ', '.join(f'₹{x}' for x in fees[:-1]) + f' and ₹{fees[-1]}.') if fees else ''
    st.html('<div class="no-card"><div class="t">Both changes are required for a positive projection</div>'
            f'<table class="no-table"><thead><tr><th>Projected 4 weeks</th><th>₹{TESTED} fee</th><th>₹{FEE} fee</th></tr>'
            f'</thead><tbody>{rows}</tbody></table><ul>'
            f'<li><b>Basis for ₹{FEE}:</b> ₹{TESTED} is the only paid fee tested on real customers (42,000 took part in the test). ₹{FEE} is the next level '
            f'we modelled, and the lowest of those with a positive projection for 12 stores.{tried}</li>'
            f'<li><b>Higher fees:</b> a bigger jump from what customers pay today risks losing more of them.</li>'
            '<li><b>Fewer stores:</b> a higher projection, but stores in at least two cities would run '
            'above their usual peak.</li></ul></div>')


def _risk_card(p, s, lim, unchanged):
    a = assumptions('Expected')
    case = s.set_index('stress_case').net_contribution
    rows = [('Best scenario tested', case.get('Optimistic', p.best_contribution)),
            ('Planning case (Expected)', case.get('Planning', p.net_contribution)),
            ('Worst scenario tested', case.get('Severe', p.worst_contribution))]
    better = int((case > unchanged[case.index]).sum())
    severe = case.get('Severe', p.worst_contribution) - unchanged.get('Severe', 0)
    body = ''.join(f'<tr><td>{k}</td><td class="{"win" if v > 0 else "neg"}">{signed(v)}</td></tr>' for k, v in rows)
    st.html('<div class="no-card"><div class="t">Scenario range and risks</div>'
            f'<table class="no-table"><thead><tr><th>Scenario</th><th>Projected 4 weeks</th></tr></thead><tbody>{body}'
            '</tbody></table><ul>'
            f'<li><b>Each of these alone makes the contribution negative</b> (limits rounded to the safe side): demand under {lim["min_demand"]:,} orders (forecast '
            f'{a.demand:,.0f}), more than {down(100 * lim["max_closure_loss"], 1):.1f}% of orders lost to closures (plan assumes {1 - a.retention:.0%}), '
            f'or under {lim["min_avoidable"]:.0%} of closed-store costs saved (plan assumes {a.avoidable:.0%}).</li>'
            f'<li>Positive in <b>{p.profitable_tests:.0f} of {p.total_tests:.0f}</b> stress tests. That is a count of scenarios, not a '
            'chance of success, so run it as a pilot first, not a full roll-out.</li>'
            f'<li><b>Compared with the current operation</b> at the same demand, the plan is better in {better} of {p.total_tests:.0f} tests. In the severe '
            f'test it ends {lakh(abs(severe))} {"worse" if severe < 0 else "better"}.</li>'
            '<li><b>Pending validation:</b> store sites, riders and capacity on the ground.</li></ul></div>')


def _risk(s):
    s = s.sort_values('net_contribution', ascending=False)
    top = s.net_contribution.abs().max()
    rows = ''
    for r in s.itertuples():
        w = 50 * abs(r.net_contribution) / top
        side = 'pos' if r.net_contribution >= 0 else 'neg'
        rows += (f'<div class="no-range-row"><b>{html.escape(STRESS_NAME.get(r.stress_case, r.stress_case))}</b>'
                 f'<span class="as">{html.escape(stress_terms(r))}</span>'
                 f'<span class="bar"><em class="{side}" style="width:{w:.1f}%"></em></span>'
                 f'<span class="v {side}">{signed(r.net_contribution)}</span></div>')
    st.html(f'<div class="no-range"><div class="no-range-row hd"><b>Test</b><span class="as">Assumptions</span>'
            f'<span class="bar">Negative ◂ 0 ▸ Positive</span><span class="v">4 weeks</span></div>{rows}</div>')
    st.caption('Each test also varies how much of the experiment’s fee effect carries over (25–100%). '
               'Simulated, 3 stores per city at ₹35.')


def _options(m, today):
    rows = [['<b>Current operation</b>', STORES['4444'] + ', current fees', lakh(today), '—', '—', '—']]
    for code in OPTIONS:
        r = m.loc[(code, FEE)]
        rows.append([f'<b>{STAGE8_RANK[code]}</b>', STORES[code], signed(r.net_contribution), lakh(r.worst_contribution),
                     f'{r.profitable_tests:.0f} of {r.total_tests:.0f}', f'{r.cities_above_p95:.0f} of 4'])
    table(['Assessment', 'Stores', 'Projected 4 weeks', 'Worst scenario tested', 'Stress tests with a positive result',
           'Cities above usual peak'], rows)
    st.caption(f'All at a ₹{FEE} fee. Simulated. Fewer stores raise the projection, but each remaining store gets busier. '
               'Usual peak = the busiest 5% of past store-hours.')
