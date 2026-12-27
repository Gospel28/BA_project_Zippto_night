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
from .story import weekly_effects
from .feasibility import down
from .resilience import OUTLOOKS, outlooks
from .scenario import (is_custom, NIGHTS, STAGE8, RECOMMENDED_PLAN, TODAY_PLAN, assumptions, base_of, evaluate, factors, limits, plan_of, run, same,
                       totals)
from .views.simulator import (MAX_PLANS, NOW_ROW, PILOT_ROW, SHORT, _remove, as_saved, describe, describe_own, load, own,
                              shortlist_panel, stated)
from .views.decision import case_table, everything
from .views.planning import VIEWS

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


def verdict(df):
    """What the records, the experiment and the forecast say about free night delivery. The whole night service: never follows the filters."""
    n = select(df).iloc[0]                                   # network · night · all weeks · both groups
    e = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    lift = e.loc['n', 'free'] / e.loc['n', 'control'] - 1
    drop = e.loc['margin', 'free'] - e.loc['margin', 'control']
    last = weekly_effects(df).iloc[-1]
    against = n.cm < 0 and drop < 0
    items = [('Store costs exceed contribution', f'{money((n.cm + n.fixed) / n.orders)} available per order, against {money(n.fixed / n.orders)}.'),
             ('Free delivery reduced contribution' if drop < 0 else 'Free delivery raised contribution',
              f'Orders rose {lift:.3%}; variable contribution {"fell" if drop < 0 else "rose"} {money(abs(drop))} per assigned customer. '
              + ('Lift faded to about zero by Week 8: habits are unproven.' if not last.reliable else f'The lift was {last.lift:+.1%} in Week 8.'))]
    if _ready():
        now = totals(run(base_of(df), TODAY_PLAN))
        items.append(('Demand is too low' if now['orders'] < now['break_even'] else 'Demand covers store costs',
                      f'Four-week forecast: {now["orders"]:,.0f} orders. Break-even: {now["break_even"]:,}.'))
    st.html('<div class="no-verdict"><div class="no-cap"><span class="tag bad">Current business verdict</span></div>'
            f'<h2>{"Do not expand free night delivery" if against else "Review free night delivery before expanding"}</h2>'
            f'<p>Night delivery {"lost" if n.cm < 0 else "earned"} <b class="{"neg" if n.cm < 0 else "pos"}">{lakh(abs(n.cm))}</b> over 56 nights: '
            f'<b class="{"neg" if n.cm < 0 else "pos"}">{money(abs(n.unit))} per delivered order.</b></p><div class="g">'
            + ''.join(f'<div><b>{a}</b>{b}</div>' for a, b in items) + '</div></div>')


def strategy(df):
    """The proposed pilot, kept apart from what has been recorded."""
    if not _ready():
        return
    base = base_of(df)
    x = evaluate(base, RECOMMENDED_PLAN)['Expected']
    lim = limits(x, RECOMMENDED_PLAN, base)
    cells = [(f'{x["orders"]:,.0f}', 'projected orders', ''), (f'{x["break_even"]:,}', 'break-even orders', ''),
             (signed(x['scenario'], lambda z: money(z, 0)), 'expected contribution', 'pos' if x['scenario'] >= 0 else 'neg')]
    with st.container(key='no_panel_strategy'):
        st.html('<div class="no-plan"><div class="no-cap"><span class="tag">Proposed management strategy</span><span>Simulated, 23 Nov – 20 Dec 2026, all four cities</span></div>'
                f'<div class="h">Controlled 4-week pilot: 3 stores per city, ₹{FEE} delivery fee</div><div class="row">'
                + ''.join(f'<div><b class="{c}">{v}</b>{t}</div>' for v, t, c in cells) + '</div></div>')
        left, right = st.columns([2, 1], vertical_alignment='center')
        left.html(f'<div class="no-say"><b>Why test:</b> projects {lakh(abs(x["improvement"]))} {"more" if x["improvement"] >= 0 else "less"} than today.<br>'
                  f'<b>Why not expand:</b> margin is thin, {lim["buffer_orders"]:,.0f} orders ({lim["buffer_share"]:.1%}) above break-even. Not a network-wide rollout.</div>')
        with right:
            st.button('Adjust pilot in Simulator  →', on_click=_open_plan, type='primary', key='open_plan', width='stretch',
                      help='Opens the Simulator with 3 stores per city and a ₹35 fee loaded.')
            st.button('Plan and risk comparison  →', on_click=_open_risks, type='tertiary', key='open_risks', width='stretch',
                      help='Downside cases, your own limits, rider cost, delays and a combined stress test.')
        with st.expander(f'Why ₹{FEE} and how were the scenarios constructed?'):
            _basis(base, x)


def _basis(base, x):
    """Where the fee, the orders and the four cases come from. Every figure is read or calculated, none is typed in."""
    fees = _stage8()[3]
    d, a = everything(base), assumptions('Expected')
    good, f = d[d.passes], factors(RECOMMENDED_PLAN, 'Expected')
    only = len(good) and (good.fee == FEE).all()
    top = len(good) and same(plan_of('', good.iloc[0].sites, good.iloc[0].fee), RECOMMENDED_PLAN)
    others = [f'₹{v}' for v in fees or [] if v != FEE]
    modelled = f', alongside {", ".join(others[:-1])} and {others[-1]}' if others else ''
    left_out = [f'₹{v}' for v in fees or [] if v not in {*d.fee.dropna()}]
    st.markdown(f'**Why ₹{FEE}**')
    st.html('<ul class="no-basis">'
            f'<li><b>What was tested:</b> free delivery against ₹{TESTED}. ₹{FEE} is a proposed commercial pricing scenario, not an experimental result or a proven best price.</li>'
            f'<li><b>Where it came from:</b> the study modelled ₹{FEE} as a hypothetical fee{modelled}. It does not record why ₹{FEE} was chosen.</li>'
            f'<li><b>What the screening found:</b> {len(d):,} operating plans were evaluated. {d.within.sum()} stayed within historical peak workload, and {len(good)} of those also had a positive Expected contribution. '
            + (f'All {len(good)} use ₹{FEE}. ' if only else '')
            + (f'Three stores per city has the highest Expected contribution among them, {signed(x["scenario"], lambda v: money(v, 0))}.' if top else '') + '</li>'
            + (f'<li><b>Limit of the screening:</b> it covered the existing delivery-fee policy, free delivery, ₹{TESTED} and ₹{FEE}. {" and ".join(left_out)} were modelled in the study but are not part of this screening; no reason is recorded. So it shows the best of these fees, not the best possible fee.</li>' if left_out else '')
            + f'<li><b>Still to validate:</b> whether customers accept ₹{FEE}. That is the purpose of the pilot.</li></ul>')
    st.markdown('**From forecast to projected orders**')
    paid = float(a.demand) * f['policy_factor']
    kept = paid * f['price_response']
    step = lambda name, basis, v: [f'<div style="white-space:normal"><b>{name}</b><br>{basis}</div>', v]
    table(['Step and basis', 'Orders'], [
        step('Forecast', 'Forecast with the existing delivery-fee policy', f'{a.demand:,.0f}'),
        step('All customers pay for delivery', f'Experimental evidence, partly applied: {a.transfer:.0%} of the measured effect is assumed to carry over', f'≈ {paid:,.0f}'),
        step(f'Fee rises to ₹{FEE}', f'Hypothetical: {f["price_response"]:.0%} of demand retained, not tested', f'≈ {kept:,.0f}'),
        step('One store closes in each city', f'Hypothetical: {f["retention"]:.0%} of demand retained, not tested', f'≈ {kept * f["retention"]:,.0f}')], cls='steps')
    st.markdown('**The four scenarios**')
    st.html('<ul class="no-basis"><li><b>Expected:</b> central planning assumptions.</li>'
            '<li><b>Moderate:</b> halfway between the Expected and Cautious assumptions.</li>'
            '<li><b>Cautious:</b> weaker demand, lower retention and higher service costs.</li>'
            '<li><b>Severe:</b> substantially more demand lost, smaller cost savings and additional expenditure.</li></ul>')
    case_table()
    st.caption('These are hypothetical scenarios. None has an assigned probability. In each one, both policies start from the same demand but can deliver different volumes, because fees and closures retain different shares of it.')


def risks(df):
    """The pilot against the current operation in four cases, or against the saved plans, and when to stop. Never follows the filters."""
    if not _ready():
        return
    base = base_of(df)
    cases = outlooks(base, RECOMMENDED_PLAN)
    saved = st.session_state.get(SHORT, [])
    with st.container(key='no_panel_risks'):
        st.html('<div class="no-cap"><span class="tag warn">Financial and operational risks</span></div>')
        _warnings(cases)
        left, right = st.columns([1, 1], vertical_alignment='center')
        with left:
            tab = st.radio('Comparison', list(TABS), horizontal=True, key='ov_compare', label_visibility='collapsed', on_change=_tab,
                           format_func=lambda k: TABS[k] + (f' ({len(saved)}/{MAX_PLANS})' if k == 'saved' else ''),
                           **_tab_now())
        right.html('<div class="no-cap end">' + ('28-night comparison using each policy’s applicable demand assumptions (hypothetical).' if tab == 'risk' else
                                                 'Expected case, 28 nights') + '</div>')
        if tab == 'risk':
            _against_current(cases)
        else:
            _against_saved(base, saved)
        _stop_rule(pilot_limits(cases['Expected'], limits(cases['Expected'], RECOMMENDED_PLAN, base)))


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
    """Grouped bars: both policies in each case, from one zero line. The rows can be selected."""
    chosen = st.session_state.get('ov_case', 'Moderate')
    values = [cases[o][k] for o in OUTLOOKS for k in ('baseline', 'scenario')]
    low, high = min(0, *values), max(0, *values)
    at = lambda v: 100 * (v - low) / (high - low)

    def bar(v, tone):
        return f'<i><u style="left:{at(0):.1f}%"></u><s class="{tone}" style="left:{at(min(v, 0)):.1f}%;width:{100 * abs(v) / (high - low):.1f}%"></s></i>'

    def pair(x):
        return ('<div class="pair"><div><em>Current operation</em>' + money(x['baseline'], 0) + bar(x['baseline'], 'now') + '</div><div><em>Pilot</em>'
                + _amount(x['scenario']) + bar(x['scenario'], 'pos' if x['scenario'] >= 0 else 'neg') + '</div></div>')
    pick_rows(['Scenario', '28-night contribution', 'Change'],
              [(o, o, [pair(cases[o]), signed(cases[o]['improvement'], lambda z: money(z, 0))]) for o in OUTLOOKS], chosen, 'ov_case', _pick('ov_case'))
    x = cases[chosen]
    gap = x['orders'] - x['break_even']
    text = f'{abs(gap):,.0f} orders {"above" if gap >= 0 else "below"} break-even: {x["orders"]:,.0f} projected, {x["break_even"]:,} needed.'
    if x['scenario'] < 0:
        text += (f' Loses {lakh(x["improvement"])} less than the current operation.' if x['improvement'] >= 0 else
                 f' The current operation would lose {lakh(-x["improvement"])} less: stop the pilot if these pressures emerge.')
    st.html(f'<div class="no-say"><b>{chosen}.</b> {text}</div>')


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
                          _amount(results[i]['Severe']['scenario']), '▲ Above historical peak workload' if results[i]['Expected']['above_peak'] else 'Within historical peak workload'])
               for i, name, _ in plans], chosen, 'ov_plan', _pick('ov_plan'))
    plan = next(p for i, _, p in plans if i == chosen)
    x = results[chosen]
    text = f'<b>{next(n for i, n, _ in plans if i == chosen)}.</b> {describe(plan)}.'
    if chosen != NOW_ROW:
        text += f' {signed(x["Expected"]["improvement"])} against the current operation.'
        if x['Expected']['above_peak']:
            text += f' ▲ Stores in {", ".join(x["Expected"]["above_peak"])} would exceed their historical peak workload.'
    if is_custom(plan['fee']):
        text += ' The fee response is a hypothetical assumption, not validated.'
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
    if not saved:
        st.caption('Save a variation in the Simulator to compare it here. The recommended pilot stays fixed.')


def conditions(df):
    """The evidence behind the strategy and its limits, folded."""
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
    with st.expander('Plan comparison: all cases'):
        shortlist_panel(df)
    with st.expander('Rationale and margin'):
        now = totals(run(base, TODAY_PLAN))
        callout(f'Projected orders ({x["orders"]:,.0f}) are only {lim["buffer_orders"]:,.0f} ({lim["buffer_share"]:.1%}) above break-even. '
                f'With low demand alone the result is {signed(lim["low_demand"])}; in the full Cautious case it is '
                f'{signed(res["Cautious"]["scenario"])}. ₹{FEE} has not been tested on customers yet, which is why this is a pilot.',
                'warn', 'Limited margin')
        st.caption(f'Recorded: {money(abs(n.cm), 0)} {"lost" if n.cm < 0 else "earned"} on {n.orders:,.0f} orders, {money(n.unit)} per night order. {now["orders"]:,.0f} orders were forecast for 23 Nov – 20 Dec 2026. Today’s 16 stores need {now["break_even"]:,} to break even.')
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
    with st.expander('Alternative operating plans'):
        _options(m, today)


def _warnings(cases):
    pilot, now = cases['Severe']['scenario'], cases['Severe']['baseline']
    moderate = cases['Moderate']['scenario']
    loss = lambda v: f'{"loses" if v < 0 else "earns"} {lakh(abs(v))}'
    items = [f'Customers were tested at ₹0 and ₹{TESTED}. <b>Customer acceptance of ₹{FEE} requires a pilot.</b>',
             f'Moderately weaker demand and higher costs would produce a <b>four-week {"loss" if moderate < 0 else "gain"} of {money(abs(moderate), 0)}.</b>',
             f'Under severe pressure, <b>the pilot {loss(pilot)}</b> versus {lakh(abs(now))} under unchanged operations.',
             'Historical workloads provide a benchmark. <b>Actual store and rider capacity requires pilot validation.</b>']
    st.html('<div class="no-risks"><ul>' + ''.join(f'<li>{t}</li>' for t in items) + '</ul></div>')


def _up(v):
    """Share as a percentage, rounded up, so keeping the share shown is always enough."""
    return math.ceil(round(v * 1000, 6)) / 10


def _stop_rule(k):
    """The limits to follow during the pilot, in two sentences. The full list is in the monitoring section."""
    st.html(f'<div class="no-say rule"><b>Conditions for expanding:</b> at least {math.ceil(k["orders_limit"]):,} a night (12 stores combined) and '
            f'at least {_up(k["fee_limit"]):.1f}% of demand retained at ₹{FEE}. '
            '<b>Stop and review</b> if missed. Each threshold assumes all other conditions remain at their planned values. Combined pressures may cause losses sooner.</div>')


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
        [f'<b>Demand retained at the ₹{FEE} fee</b>', f'{k["fee_plan"]:.0%}', f'{_up(k["fee_limit"]):.1f}%', '<span class="l m">Whether customers accept the fee</span>'],
        ['<b>Orders lost where a store closes</b>', f'{k["closure_plan"]:.0%}', f'{down(100 * k["closure_limit"], 1):.1f}%', '<span class="l m">Whether customers use another store</span>'],
        ['<b>Closed-store costs saved</b>', f'{k["saving_plan"]:.0%}', f'{math.ceil(100 * k["saving_limit"])}%', '<span class="l m">Whether the saving is real</span>'],
        ['<b>Delivered on time</b>', f'{on_time:.1%} recorded (reference)', 'No tested limit: target not set, agree one before launch', '<span class="l m">Whether service holds in busier stores</span>'],
    ])
    st.caption('Each limit is a conditional estimate: one assumption moves and all others stay at plan. Limits are rounded to the safe side, so '
               'reaching one means contribution is at or just above zero. Smaller misses on several at once can '
               'also bring contribution to zero.')
    callout('Any limit above is crossed, several indicators slip together, finance cannot confirm the closed-store saving, or on-time delivery '
            'falls below the level agreed before launch. Decide in advance who can stop the pilot.', 'info', 'Reassessment criteria')


def _screening(base):
    d = everything(base)
    good = d[d.passes]
    first = len(good) and same(plan_of('', good.iloc[0].sites, good.iloc[0].fee), RECOMMENDED_PLAN)
    l, r = st.columns([3, 1], vertical_alignment='center')
    l.html(f'<div class="no-be"><b>{len(good)} of {len(d):,} operating plans pass both checks</b>: a positive expected contribution, and no city above its '
           'historical peak workload.' + (' The recommended plan has the highest expected contribution of those that pass.' if first else '')
           + (f' {int((d.within & (d.moderate > 0)).sum()) or "None"} of the {d.within.sum()} within historical peak workload stay positive in Moderate.')
           + ' This counts operating plans; it is not a chance of success.</div>')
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
            f'<li><b>Basis for ₹{FEE}:</b> a modelled fee. ₹{TESTED} is the only paid fee tested on real customers (42,000 took part in the test). Of the fees modelled, '
            f'₹{FEE} is the lowest with a positive projection for 12 stores.{tried} The study does not record why ₹{FEE} was chosen.</li>'
            f'<li><b>Higher fees:</b> a bigger jump from what customers pay today risks losing more of them.</li>'
            '<li><b>Fewer stores:</b> a higher projection, but stores in at least two cities would run '
            'above their historical peak workload.</li></ul></div>')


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
            f'<li><b>Compared with the current operation</b>, from the same starting demand, the plan is better in {better} of {p.total_tests:.0f} tests. In the severe '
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
    rows = [['<b>Current operation</b>', STORES['4444'] + ', existing delivery-fee policy', lakh(today), '—', '—', '—']]
    for code in OPTIONS:
        r = m.loc[(code, FEE)]
        rows.append([f'<b>{STAGE8_RANK[code]}</b>', STORES[code], signed(r.net_contribution), lakh(r.worst_contribution),
                     f'{r.profitable_tests:.0f} of {r.total_tests:.0f}', f'{r.cities_above_p95:.0f} of 4'])
    table(['Assessment', 'Stores', 'Projected 4 weeks', 'Worst scenario tested', 'Stress tests with a positive result',
           'Cities above historical peak workload'], rows)
    st.caption(f'All at a ₹{FEE} fee. Simulated. Fewer stores raise the projection, but each remaining store gets busier. '
               'Historical peak workload = the busiest 5% of past store-hours.')
