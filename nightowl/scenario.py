"""One shared scenario calculation and configuration for the whole dashboard.

Used by the Executive Overview, Compare Plans, the Decision Simulator, its sensitivity chart, saved plans and
downloads, so the same plan always gives the same figure.

- Assumptions are read from the validated Stage 7 / Stage 8 exports (aggregated files, no customer data).
- Arithmetic is done by nightowl.model.simulate, which calls src/zippto/simulation.py.
- No expected result is stored here. verify_financials.py compares the output with the saved Stage 8 results.

Each demand factor is applied exactly once:
orders = demand × policy × price response × opening hours × service × kept after closures.
"""
import json
import math
from functools import lru_cache

import pandas as pd

from zippto.simulation import calculate_break_even

from .data import OUT, ROOT, RUNS
from .model import CITIES, PRESETS, simulate

STAGE8 = ROOT / 'reports' / 'scenarios' / RUNS['scenarios']
# Dashboard outlook -> Stage 8 stress case
CASES = {'Cautious': 'Conservative', 'Expected': 'Planning', 'Optimistic': 'Optimistic'}
# Extra planning case, not a Stage 8 result: every assumption sits halfway between Expected and Cautious
MODERATE = 'Moderate'
NIGHTS = 28
WINDOWS = {1: '00-01', 2: '00-02', 3: '00-03', 4: '00-04'}


@lru_cache(maxsize=1)
def config():
    """Validated Stage 8 assumptions, read once."""
    def load(path):
        return json.loads((STAGE8 / 'metadata' / path).read_text(encoding='utf-8-sig'))
    policy = load('pricing_operating_assumptions.json')
    evidence = pd.read_csv(STAGE8 / 'pricing' / 'policy_demand_sensitivity.csv')
    ratio = evidence.groupby('policy').historical_ratio.first()
    stress = pd.read_csv(STAGE8 / 'metadata' / 'stress_assumptions.csv').set_index('stress_case')
    tested = pd.read_csv(STAGE8 / 'decisions' / 'network_stress_tests.csv', usecols=['fee']).fee.unique()
    windows = pd.read_csv(STAGE8 / 'operations' / 'operating_window_retention.csv')
    windows = windows[windows.day_type == 'All'].set_index(['city', 'window'])
    profile = pd.read_csv(STAGE8 / 'operations' / 'hourly_weekday_weekend_profile.csv')
    usual = pd.read_csv(STAGE8 / 'operations' / 'historical_throughput_summary.csv').set_index('city_standardised')
    throughput, hours_kept = {}, {}
    for hours, window in WINDOWS.items():
        busiest = profile[profile.order_hour < hours].groupby('city_standardised').mean_orders.max()
        throughput[hours] = {c: {'peak_multiplier': busiest[c] / windows.loc[(c, window), 'mean_hourly_orders'],
                                 'p95': usual.p95_hourly[c], 'highest': usual.historical_peak[c]} for c in CITIES}
        hours_kept[hours] = {c: windows.loc[(c, window), 'hours_retention'] for c in CITIES}
    return {'city_demand': load('validated_financial_inputs.json')['city_demand'], 'stress': stress,
            'paid_ratio': ratio['Paid'], 'free_ratio': ratio['Free'], 'free_transfer': policy['central_transfer_weight'],
            'validated_fees': sorted({0, *(int(x) for x in tested)}), 'throughput': throughput,
            'hours_kept': hours_kept}


def base_of(df):
    """Recorded night economics per city (all weeks, both test groups)."""
    return df.query("city!='All' and band=='Night' and wk==0 and arm=='All'").set_index('city').join(
        pd.read_csv(OUT.with_name('screen.csv')).set_index('city'))


def assumptions(outlook):
    """The assumptions behind an outlook: demand, retention, avoidable, service, extra, transfer, response35.

    outlook: a dashboard outlook, 'Moderate', or the name of any Stage 8 stress case such as 'Severe'.
    Moderate is the midpoint of the Expected and Cautious assumptions. Its results are simulated from those
    assumptions like any other case; they are never an average of two results.
    """
    stress = config()['stress']
    if outlook == MODERATE:
        return (stress.loc[CASES['Expected']] + stress.loc[CASES['Cautious']]) / 2
    return stress.loc[CASES.get(outlook, outlook)]


def number(v, digits=2):
    """Rupees to the paisa: a whole amount as an integer, so that 35.0 and 35 are the same fee everywhere."""
    v = round(float(v), digits)
    return int(v) if v.is_integer() else v


def rupees(v):
    """₹35, but ₹25.10: decimals only when the amount has them."""
    v = number(v)
    return f'₹{v}' if isinstance(v, int) else f'₹{v:.2f}'


def is_custom(fee):
    """True when Stage 8 has no demand assumption for this fee, so the user must supply one."""
    return fee is not None and fee not in config()['validated_fees']


def needs_input(plan):
    """True while a plan has an untested fee and no stated share of orders kept. Such a plan has no result.
    The Simulator always states one: its editable hypothetical share."""
    return is_custom(plan['fee']) and plan.get('response') is None


def demand_effect(fee, outlook, response=None):
    """(policy factor, price response) for a fee. Today's observed fees are neutral: (1, 1).

    An untested fee without a stated response raises an error: there is no default.
    """
    if fee is None:
        return 1.0, 1.0
    c, a = config(), assumptions(outlook)
    if fee == 0:                      # Stage 8 assessed free delivery at the central transfer only
        return 1 + c['free_transfer'] * (c['free_ratio'] - 1), 1.0
    policy = 1 + a.transfer * (c['paid_ratio'] - 1)
    if is_custom(fee):
        if response is None:
            raise ValueError(f'State the share of demand retained at a {rupees(fee)} fee: it has not been tested.')
        return policy, float(response)
    return policy, float(a.response35) if fee == 35 else 1.0


# ---------- Plans ----------

def plan_of(preset, sites, fee, rider=0, basket=1.0, discount=0, hours=4, response=None):
    """response = share of orders kept at a fee Stage 8 did not assess (None = not stated yet); ignored for other fees."""
    if not is_custom(fee):
        response = None
    return dict(preset=preset, sites=[int(x) for x in sites], fee=None if fee is None else number(fee), rider=number(rider),
                basket=round(float(basket), 4), discount=number(discount), hours=int(hours),
                response=None if response is None else round(float(response), 6))


RECOMMENDED = '3333 stores with ₹35 fee'
RECOMMENDED_PLAN = plan_of(RECOMMENDED, PRESETS[RECOMMENDED][0], PRESETS[RECOMMENDED][1])
TODAY_PLAN = plan_of('Observed policy', *PRESETS['Observed policy'])


def same(a, b):
    return all(a.get(k) == b.get(k) for k in ('sites', 'fee', 'rider', 'basket', 'discount', 'hours', 'response'))


# ---------- Calculation ----------

def is_changed(plan):
    """True once a plan changes stores or fees. Service loss and extra cost apply only then, as in Stage 8."""
    return plan['fee'] is not None or any(x < 4 for x in plan['sites'])


def factors(plan, outlook, keep=None, avoid=None, loss=0.0, cost=0.0, replace=None):
    """Every assumption applied to a plan. Service loss and extra cost apply once stores or fees change.

    loss, cost: the user's own service-risk inputs, on top of what the outlook already includes. Neutral at 0.
    replace: values that take the place of the outlook's own (never added to them), by the names returned here.
    """
    a = assumptions(outlook)
    policy, response = demand_effect(plan['fee'], outlook, plan.get('response'))
    changed = is_changed(plan)
    return {'policy_factor': policy, 'price_response': response,
            'retention': float(a.retention) if keep is None else keep,
            'avoidable': float(a.avoidable) if avoid is None else avoid,
            'service_retention': (float(a.service) if changed else 1.0) * (1 - loss),
            'extra_cost': (float(a.extra) if changed else 0.0) + cost, **(replace or {})}


def run(base, plan, outlook='Expected', volume=None, forecast=True, keep=None, avoid=None, loss=0.0, cost=0.0, replace=None):
    """City results. forecast=True: next 28 nights and Stage 7 city split; False: replay of the 56 recorded nights."""
    c, f = config(), factors(plan, outlook, keep, avoid, loss, cost, replace)
    if volume is None:
        volume = assumptions(outlook).demand if forecast else base.orders.sum()
    hours = plan['hours']
    return simulate(
        base, plan['sites'], plan['fee'], volume, NIGHTS if forecast else 56,
        {city: f['retention'] if n < 4 else 1 for city, n in zip(CITIES, plan['sites'])},
        plan['basket'], plan['discount'], plan['rider'], hours, f['avoidable'],
        city_demand=c['city_demand'] if forecast else None, policy_factor=f['policy_factor'],
        price_response=f['price_response'], service_retention=f['service_retention'], extra_cost=f['extra_cost'],
        hours_retention=c['hours_kept'][hours], throughput=c['throughput'][hours])


def totals(t):
    """Network totals at full precision. break_even is a whole number of orders, or None if it cannot be reached."""
    orders, variable, fixed = t.orders.sum(), t.variable.sum(), t.fixed.sum()
    unit = variable / orders if orders > 0 else None
    return {'orders': orders, 'baseline': t.baseline.sum(), 'scenario': t.scenario.sum(),
            'improvement': t.improvement.sum(), 'variable': variable, 'fixed': fixed, 'unit': unit,
            'break_even': None if unit is None else calculate_break_even(fixed, unit),
            'above_peak': t.loc[t.exceeds_p95, 'city'].tolist(), 'beyond_highest': t.loc[t.beyond_peak, 'city'].tolist()}


def expected_baseline(base):
    """City contribution if nothing changes, at Expected demand: the baseline of every Stage 8 improvement figure."""
    return run(base, TODAY_PLAN, 'Expected').set_index('city').baseline


def share_needed(full, target):
    """Share of orders that must stay for contribution to reach target. full = totals with every order kept.

    Contribution = share × variable contribution − store costs, so the share is (target + store costs) ÷ variable.
    Returns (share, status): 'ok'; 'over' = more than 100%; 'met' = reached even with no orders;
    'no orders' or 'loss per order' = no share exists (None), because keeping more orders does not help.
    """
    if full['orders'] <= 0:
        return None, 'no orders'
    if full['variable'] <= 0:
        return None, 'loss per order'
    share = (target + full['fixed']) / full['variable']
    return (0.0, 'met') if share <= 0 else (share, 'over' if share > 1 else 'ok')


def fee_needs(base, plan, outlook='Expected', **k):
    """What an untested fee needs, under the same outlook and settings: to break even, and to match the ₹35 reference plan."""
    full = totals(run(base, dict(plan, response=1.0), outlook, **k))
    shared = {a: v for a, v in k.items() if a in ('volume', 'forecast')}
    reference = totals(run(base, RECOMMENDED_PLAN, outlook, **shared))['scenario']
    return {'break_even': share_needed(full, 0), 'match': share_needed(full, reference), 'reference': reference}


def load_per_hour(t, plan, nights=NIGHTS):
    """Average orders per open store per open hour."""
    return t.orders.sum() / (sum(plan['sites']) * nights * plan['hours'])


def evaluate(base, plan):
    """A plan over the next 28 nights under each outlook, plus workload in the Expected outlook."""
    out = {}
    for name in CASES:
        t = run(base, plan, name)
        out[name] = totals(t)
        if name == 'Expected':
            out['load'] = load_per_hour(t, plan)
    return out


def limits(x, plan, base):
    """How far single assumptions can move before the plan stops breaking even (everything else as planned)."""
    a = assumptions('Expected')
    share = x['fixed'] / x['variable']                      # share of planned orders needed to break even
    closed = 16 - sum(plan['sites'])
    rate = base.fixed.sum() / (16 * 56)
    return {'buffer_orders': x['orders'] - x['break_even'], 'buffer_share': x['orders'] / x['break_even'] - 1,
            'min_demand': math.ceil(a.demand * share), 'max_closure_loss': 1 - a.retention * share,
            'min_avoidable': a.avoidable - x['scenario'] / (closed * NIGHTS * rate) if closed else None,
            'low_demand': totals(run(base, plan, 'Expected', volume=assumptions('Cautious').demand))['scenario']}


# ---------- Plain-language descriptions, built from the figures above ----------

def describe_stores(sites):
    """Store numbers with city names: '3 per city', or 'Bengaluru 3, Gurugram 2, Hyderabad 2, Mumbai 3'."""
    sites = [int(n) for n in sites]
    return f'{sites[0]} per city' if len(set(sites)) == 1 else ', '.join(f'{c} {n}' for c, n in zip(CITIES, sites))


def _pc(v):
    """Share as a percentage, with decimals only when it needs them: 5%, 2.5%, 87.35%."""
    return f'{round(100 * v, 2):g}%'


def describe_outlook(name):
    a = assumptions(name)
    t = [{'Cautious': 'Low demand', 'Expected': 'Expected demand', 'Optimistic': 'High demand', 'Severe': 'Low demand',
          MODERATE: 'Demand halfway between expected and low'}[name],
         'no orders lost where a store closes' if a.retention >= 1 else
         f'{1 - a.retention:.0%} of orders lost where a store closes',
         'all of a closed store’s cost saved' if a.avoidable >= 1 else f'{a.avoidable:.0%} of a closed store’s cost saved']
    if a.service < 1:
        t.append(f'{_pc(1 - a.service)} fewer orders from slower delivery')
    if a.extra > 0:
        t.append(f'₹{a.extra:.2f} extra cost per order'.replace('.00', ''))
    return ' · '.join(t)


def describe_fee(fee, outlook, response=None):
    """How the fee changes orders, and how solid that assumption is."""
    if fee is None:
        return 'Today’s mix of paid and free delivery, so orders do not change.'
    if is_custom(fee) and response is None:
        return f'{rupees(fee)} has not been tested, so there is no result until you enter how many orders stay.'
    policy, price = demand_effect(fee, outlook, response)
    if fee == 0:
        return (f'Assumes {policy - 1:+.1%} orders: half of the free-delivery test effect carries over.')
    paid = f'{1 - policy:.1%} fewer orders because nobody gets free delivery (based on the test)'
    if is_custom(fee):
        return f'Assumes {paid}, then {_pc(price)} of the rest kept at {rupees(fee)} (hypothetical assumption).'
    if price < 1:
        return f'Assumes {paid}, then {_pc(1 - price)} fewer at ₹{fee} (planning assumption: ₹{fee} is not yet tested on customers).'
    if fee == 35:
        return f'Assumes {paid} and no further loss at ₹{fee} (planning assumption: ₹{fee} is not yet tested on customers).'
    return f'Assumes {paid}. ₹{fee} is the fee used in the test.'


def fee_basis(fee):
    """Where the customer response to a fee comes from. Shown on screen and in downloads."""
    if fee is None:
        return 'Recorded customer behaviour'
    if is_custom(fee):
        return 'Hypothetical assumption, not validated'
    if fee == 35:
        return 'Planning assumption, not tested on customers'
    return 'Measured in the delivery-fee test, carried over using a planning assumption'
