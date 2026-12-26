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
from .ui import money, lakh, signed, tiles, table, callout
from .explain import STAGE8_RANK, STRESS_NAME, stress_terms
from .feasibility import down
from .scenario import (NIGHTS, STAGE8, RECOMMENDED_PLAN, TODAY_PLAN, assumptions, base_of, evaluate, limits, plan_of, run, same,
                       totals)
from .views.simulator import shortlist_panel, load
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


def verdict(df):
    st.caption('Network summary: all four cities, all 8 weeks. The sidebar filters change only the “Explore” section further down.')
    n = select(df).iloc[0]                                   # network · night · all weeks · both groups
    before = (n.cm + n.fixed) / n.orders
    store = n.fixed / n.orders
    e = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    lift = e.loc['n', 'free'] / e.loc['n', 'control'] - 1
    drop = e.loc['margin', 'free'] - e.loc['margin', 'control']
    story = [
        ('What happened', 'Loss · ' + lakh(n.cm), f'{n.orders:,.0f} night orders in 56 nights, with an average contribution of '
         f'<span style="white-space:nowrap">{money(n.unit)}</span> per order', 'Recorded', 'good' if n.cm >= 0 else 'bad'),
        ('Why it happened', 'Store costs', f'On average {money(store)} per order, against {money(before)} earned per order',
         'Recorded', 'bad'),
        ('What free delivery changed', 'More orders, less contribution', f'+{lift:.1%} orders, but {money(drop)} contribution per customer '
         'before store costs', 'Experiment · 42,000 customers', 'bad'),
    ]
    try:
        m, s, f, fees = _stage8()
        p = m.loc[(PILOT, FEE)]
    except (FileNotFoundError, KeyError, IndexError):
        tiles(story)
        return
    base = base_of(df)
    res = evaluate(base, RECOMMENDED_PLAN)
    x, lim = res['Expected'], limits(res['Expected'], RECOMMENDED_PLAN, base)
    today = x['baseline']
    now = totals(run(base, TODAY_PLAN))
    tiles(story + [
        ('What demand was forecast', f'{now["orders"]:,.0f} orders', f'For 23 Nov – 20 Dec 2026. Today’s 16 stores need {now["break_even"]:,} to break even',
         'Forecast', 'warn'),
        ('What to consider', 'A controlled pilot', f'12 stores and a ₹{FEE} fee change earnings and costs together. Details below', 'Simulated', 'info'),
    ])
    st.html('<div class="no-plan"><small>Management recommendation · simulated · all four cities</small>'
            f'<div class="h">3 stores per city · ₹{FEE} delivery fee · controlled 4-week pilot</div><div class="row">'
            f'<div><b class="pos">{signed(x["scenario"])}</b>projected contribution in 4 weeks, under planning assumptions</div>'
            f'<div><b class="neg">{lakh(today)}</b>projected if nothing changes</div>'
            f'<div><b>{x["break_even"]:,} orders</b>to break even · projected {x["orders"]:,.0f}</div>'
            '</div></div>')
    callout(f'Projected orders are only {lim["buffer_orders"]:,.0f} ({lim["buffer_share"]:.1%}) above break-even. '
            f'With low demand alone the result is {signed(lim["low_demand"])}; in the full Cautious outlook it is '
            f'{signed(res["Cautious"]["scenario"])}. ₹{FEE} has not been tested on customers yet, which is why this is a pilot.',
            'warn', 'Thin margin')
    st.button('Open this plan in the Simulator  →', on_click=_open_plan, type='primary', key='open_plan',
              help='Opens the Simulator with 3 stores per city and a ₹35 fee loaded.')
    st.subheader('Compare plans')
    st.caption('Today, the recommended plan and up to 3 plans you save in the Simulator, side by side.')
    shortlist_panel(df)
    st.subheader('Why this plan')
    left, right = st.columns(2, gap='medium')
    with left:
        _why(m, fees)
    with right:
        _risk_card(p, s, lim, _unchanged(base, s))
    _screening(base)
    _monitoring(x, lim, n.service)
    with st.expander('All 7 stress tests: what each one assumes'):
        _risk(s)
    with st.expander('Other store set-ups compared'):
        _options(m, today)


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


def _monitoring(x, lim, on_time):
    k = pilot_limits(x, lim)
    up = lambda v: math.ceil(round(v * 1000, 6)) / 10                 # rounded up, so keeping the share shown is always enough
    st.subheader('Pilot monitoring: what to watch over the four weeks')
    table(['Indicator', 'Plan assumes', 'Contribution reaches zero at about', '<span class="l m">What it tells you</span>'], [
        ['<b>Night orders</b>', f'{k["orders_plan"]:,.0f} a night', f'{math.ceil(k["orders_limit"]):,} a night',
         '<span class="l m">Whether demand holds with fewer stores and a higher fee</span>'],
        [f'<b>Orders kept at the ₹{FEE} fee</b>', f'{k["fee_plan"]:.0%}', f'{up(k["fee_limit"]):.1f}%', '<span class="l m">Whether customers accept the fee</span>'],
        ['<b>Orders lost where a store closes</b>', f'{k["closure_plan"]:.0%}', f'{down(100 * k["closure_limit"], 1):.1f}%', '<span class="l m">Whether customers use another store</span>'],
        ['<b>Closed-store costs really saved</b>', f'{k["saving_plan"]:.0%}', f'{math.ceil(100 * k["saving_limit"])}%', '<span class="l m">Whether the saving is real</span>'],
        ['<b>Delivered on time</b>', f'{on_time:.1%} recorded (reference)', 'No tested limit: agree one before launch', '<span class="l m">Whether service holds in busier stores</span>'],
    ])
    st.caption('Each limit is a conditional estimate: one assumption moves and all others stay at plan. Limits are rounded to the safe side, so '
               'reaching one means contribution is at or just above zero. Smaller misses on several at once can '
               'also bring contribution to zero.')
    callout('any limit above is crossed, several indicators slip together, finance cannot confirm the closed-store saving, or on-time delivery '
            'falls below the level agreed before launch. Decide in advance who can stop the pilot.', 'info', 'Management should reassess if')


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
    st.html('<div class="no-card"><div class="t">Neither change is enough alone. Together the projection turns positive.</div>'
            f'<table class="no-table"><thead><tr><th>Projected 4 weeks</th><th>₹{TESTED} fee</th><th>₹{FEE} fee</th></tr>'
            f'</thead><tbody>{rows}</tbody></table><ul>'
            f'<li><b>Why ₹{FEE}:</b> ₹{TESTED} is the only paid fee tested on real customers. ₹{FEE} is the next level '
            f'we modelled, and the lowest of those with a positive projection for 12 stores.{tried}</li>'
            f'<li><b>Why not higher:</b> a bigger jump from what customers pay today risks losing more of them.</li>'
            '<li><b>Why not fewer stores:</b> a higher projection, but stores in at least two cities would run '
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
    st.html('<div class="no-card"><div class="t">What could go wrong</div>'
            f'<table class="no-table"><thead><tr><th>Scenario</th><th>Projected 4 weeks</th></tr></thead><tbody>{body}'
            '</tbody></table><ul>'
            f'<li><b>Any one of these alone turns it negative</b> (limits rounded to the safe side): demand under {lim["min_demand"]:,} orders (forecast '
            f'{a.demand:,.0f}), more than {down(100 * lim["max_closure_loss"], 1):.1f}% of orders lost to closures (plan assumes {1 - a.retention:.0%}), '
            f'or under {lim["min_avoidable"]:.0%} of closed-store costs saved (plan assumes {a.avoidable:.0%}).</li>'
            f'<li>Positive in <b>{p.profitable_tests:.0f} of {p.total_tests:.0f}</b> stress tests. That is a count of scenarios, not a '
            'chance of success, so run it as a pilot first, not a full roll-out.</li>'
            f'<li><b>Against changing nothing</b> at the same demand, the plan is better in {better} of {p.total_tests:.0f} tests. In the severe '
            f'test it ends {lakh(abs(severe))} {"worse" if severe < 0 else "better"}.</li>'
            '<li><b>Not yet checked:</b> store sites, riders and capacity on the ground.</li></ul></div>')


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
    st.html(f'<div class="no-range"><div class="no-range-row hd"><b>Test</b><span class="as">What it assumes</span>'
            f'<span class="bar">Negative ◂ 0 ▸ Positive</span><span class="v">4 weeks</span></div>{rows}</div>')
    st.caption('Each test also varies how much of the experiment’s fee effect carries over (25–100%). '
               'Simulated, 3 stores per city at ₹35.')


def _options(m, today):
    rows = [['<b>Today</b>', STORES['4444'] + ', current fees', lakh(today), '—', '—', '—']]
    for code in OPTIONS:
        r = m.loc[(code, FEE)]
        rows.append([f'<b>{STAGE8_RANK[code]}</b>', STORES[code], signed(r.net_contribution), lakh(r.worst_contribution),
                     f'{r.profitable_tests:.0f} of {r.total_tests:.0f}', f'{r.cities_above_p95:.0f} of 4'])
    table(['Assessment', 'Stores', 'Projected 4 weeks', 'Worst scenario tested', 'Stress tests with a positive result',
           'Cities above usual peak'], rows)
    st.caption(f'All at a ₹{FEE} fee. Simulated. Fewer stores raise the projection, but each remaining store gets busier. '
               'Usual peak = the busiest 5% of past store-hours.')
