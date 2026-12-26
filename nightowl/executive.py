"""Executive brief for the Overview page.

Presentation only. Every figure is read from existing validated outputs:
- nightowl/summary.parquet (via the df passed in) for the network night totals
- nightowl/effects.csv for the free-delivery experiment
- reports/scenarios/<Stage 8 run>/ decisions/final_decision_matrix.csv, decisions/network_stress_tests.csv,
  metadata/stress_assumptions.csv, pricing/delivery_fee_reference_comparison.csv and
  findings/scenario_findings_register.csv for the plan.
The recommendation (3 stores per city at ₹35) is the Stage 8 priority pilot in
docs/Zippto_Stage_8_Scenario_Simulation.md.
"""
import html
import pandas as pd
import streamlit as st
from .data import OUT, ROOT, RUNS
from .metrics import select
from .ui import money, lakh, signed, tiles, table
from .explain import STAGE8_RANK, stress_terms
from .views.simulator import shortlist_panel, load, RECOMMENDED_PLAN

STAGE8 = ROOT / 'reports' / 'scenarios' / RUNS['scenarios']
PILOT, FEE, TESTED = '3333', 35, 25
OPTIONS = ['3333', '3223', '2223', '2222']
STORES = {'4444': '16 stores · 4 per city', '3333': '12 stores · 3 per city', '3223': '10 stores · B3 G2 H2 M3',
          '2223': '9 stores · B2 G2 H2 M3', '2222': '8 stores · 2 per city'}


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


def verdict(df):
    n = select(df).iloc[0]                                   # network · night · all weeks · both groups
    before = (n.cm + n.fixed) / n.orders
    store = n.fixed / n.orders
    e = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    lift = e.loc['n', 'free'] / e.loc['n', 'control'] - 1
    drop = e.loc['margin', 'free'] - e.loc['margin', 'control']
    tiles([
        ('Result', 'Loss · ' + lakh(n.cm), f'{n.orders:,.0f} night orders in 56 nights', 'Actual · 4 cities',
         'good' if n.cm >= 0 else 'bad'),
        ('Per order', money(n.unit), 'Every night order loses money after all costs', 'Actual', 'bad'),
        ('Main cause', 'Store costs', f'{money(store)} per order, against {money(before)} earned per order',
         'Actual', 'bad'),
        ('Free delivery', 'Did not pay off', f'+{lift:.1%} orders, but {money(drop)} profit per customer',
         'Actual · 42,000-customer test', 'bad'),
    ])
    try:
        m, s, f, fees = _stage8()
        p = m.loc[(PILOT, FEE)]
    except (FileNotFoundError, KeyError, IndexError):
        return
    today = float(f['S8-003'])
    st.html('<div class="no-plan"><small>Recommended plan</small>'
            f'<div class="h">3 stores per city · ₹{FEE} delivery fee · 4-week pilot</div><div class="row">'
            f'<div><b class="pos">{signed(p.net_contribution)}</b>expected profit in 4 weeks</div>'
            f'<div><b class="neg">{lakh(today)}</b>if nothing changes</div>'
            f'<div><b>{p.break_even_orders:,.0f} orders</b>to break even · expected {p.orders:,.0f}</div>'
            '</div></div>')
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
        _risk_card(p, s)
    with st.expander('All 7 stress tests: what each one assumes'):
        _risk(s)
    with st.expander('Other store set-ups compared'):
        _options(m, today)


def _cell(v):
    return f'<td class="{"win" if v > 0 else "neg"}">{signed(v)}{" ✓" if v > 0 else ""}</td>'


def _why(m, fees):
    rows = ''
    for code in ('4444', PILOT):
        rows += (f'<tr><td>{STORES[code]}{" (as today)" if code == "4444" else ""}</td>'
                 f'{_cell(m.loc[(code, TESTED)].net_contribution)}{_cell(m.loc[(code, FEE)].net_contribution)}</tr>')
    tried = (' We modelled ' + ', '.join(f'₹{x}' for x in fees[:-1]) + f' and ₹{fees[-1]}.') if fees else ''
    st.html('<div class="no-card"><div class="t">Neither change works alone. Together they make a profit.</div>'
            f'<table class="no-table"><thead><tr><th>4-week result</th><th>₹{TESTED} fee</th><th>₹{FEE} fee</th></tr>'
            f'</thead><tbody>{rows}</tbody></table><ul>'
            f'<li><b>Why ₹{FEE}:</b> ₹{TESTED} is the only fee tested on real customers. ₹{FEE} is the next level '
            f'we modelled and the lowest that makes money with 12 stores.{tried}</li>'
            f'<li><b>Why not higher:</b> a bigger jump from what customers pay today risks losing more of them.</li>'
            '<li><b>Why not fewer stores:</b> more profit on paper, but the remaining stores would run above '
            'their usual peak.</li></ul></div>')


def _risk_card(p, s):
    case = s.set_index('stress_case').net_contribution
    rows = [('Best case', case.get('Optimistic', p.best_contribution)),
            ('Expected', case.get('Planning', p.net_contribution)),
            ('Worst case', case.get('Severe', p.worst_contribution))]
    body = ''.join(f'<tr><td>{k}</td><td class="{"win" if v > 0 else "neg"}">{signed(v)}</td></tr>' for k, v in rows)
    st.html('<div class="no-card"><div class="t">What could go wrong</div>'
            f'<table class="no-table"><thead><tr><th>Outlook</th><th>4-week result</th></tr></thead><tbody>{body}'
            '</tbody></table><ul>'
            '<li><b>Loses money if</b> demand is low, customers leave when their store closes, or a closed '
            'store’s costs are not fully saved.</li>'
            f'<li>Profitable in <b>{p.profitable_tests:.0f} of {p.total_tests:.0f}</b> stress tests, so run it as a '
            'pilot first, not a full roll-out.</li>'
            '<li><b>Not yet checked:</b> store sites and capacity on the ground.</li></ul></div>')


def _risk(s):
    s = s.sort_values('net_contribution', ascending=False)
    top = s.net_contribution.abs().max()
    rows = ''
    for r in s.itertuples():
        w = 50 * abs(r.net_contribution) / top
        side = 'pos' if r.net_contribution >= 0 else 'neg'
        rows += (f'<div class="no-range-row"><b>{html.escape(r.stress_case)}</b>'
                 f'<span class="as">{html.escape(stress_terms(r))}</span>'
                 f'<span class="bar"><em class="{side}" style="width:{w:.1f}%"></em></span>'
                 f'<span class="v {side}">{signed(r.net_contribution)}</span></div>')
    st.html(f'<div class="no-range"><div class="no-range-row hd"><b>Test</b><span class="as">What it assumes</span>'
            f'<span class="bar">Loss ◂ 0 ▸ Profit</span><span class="v">4 weeks</span></div>{rows}</div>')
    st.caption('Each test also varies how much of the experiment’s fee effect carries over (25–100%). '
               'Simulated, 3 stores per city at ₹35.')


def _options(m, today):
    rows = [['<b>Today</b>', STORES['4444'] + ', current fees', lakh(today), '—', '—', '—']]
    for code in OPTIONS:
        r = m.loc[(code, FEE)]
        rows.append([f'<b>{STAGE8_RANK[code]}</b>', STORES[code], signed(r.net_contribution), lakh(r.worst_contribution),
                     f'{r.profitable_tests:.0f} of {r.total_tests:.0f}', f'{r.cities_above_p95:.0f} of 4'])
    table(['Assessment', 'Stores', 'Expected 4 weeks', 'Worst case', 'Stress tests profitable',
           'Cities above usual peak'], rows)
    st.caption(f'All at a ₹{FEE} fee. Fewer stores raise profit, but each remaining store gets busier. '
               'Usual peak = the busiest 5% of past store-hours.')
