"""Store workload, service risk and plan screening. All plan figures come from nightowl.scenario (Stage 8 engine).

Usual peak = the 95th percentile of recorded store-hours in a city (Stage 8). It is a screening benchmark taken from past
demand. It is not a measured capacity, and nothing here says how delivery times would react to a busier store.
"""
import math
from functools import lru_cache
from itertools import product

import pandas as pd

from . import scenario as S
from .model import CITIES


# ---------- Workload ----------

@lru_cache(maxsize=1)
def store_hours():
    """Recorded orders in every store-hour, by city (Stage 8 export, hours with no orders included)."""
    d = pd.read_csv(S.STAGE8 / 'operations' / 'historical_store_hour_throughput.csv')
    return {c: x[['order_hour', 'orders']] for c, x in d.groupby('city_standardised')}


def workload(t, hours=4):
    """Workload of a simulated plan (t = scenario.run) against recorded store-hours, by city.

    past_above: share of recorded store-hours above the usual peak.
    reached:    share of recorded store-hours at least as busy as the plan's average busiest hour.
    plan_above: the recorded store-hours scaled to the plan's average workload, then compared with the usual peak.
                It assumes that quiet and busy nights grow in the same proportion.
    """
    rows = []
    for r in t.itertuples():
        past = store_hours()[r.city]
        past = past[past.order_hour < hours].orders
        scaled = past * (r.orders_per_store_hour / past.mean())
        rows.append({'city': r.city, 'stores': r.stores, 'average': r.orders_per_store_hour, 'busiest': r.busiest_hour,
                     'usual_peak': r.p95_per_hour, 'highest': r.highest_recorded, 'of_peak': r.busiest_hour / r.p95_per_hour,
                     'store_hours': len(past), 'hours_above': int((past > r.p95_per_hour).sum()),
                     'past_above': (past > r.p95_per_hour).mean(), 'reached': (past >= r.busiest_hour).mean(),
                     'plan_above': (scaled > r.p95_per_hour).mean(),
                     'status': 'Above highest recorded hour' if r.beyond_peak else
                               'Above historical peak workload' if r.exceeds_p95 else 'Within historical peak workload'})
    return pd.DataFrame(rows)


def overall(w, column):
    """Network share of store-hours: cities weighted by the stores the plan keeps open."""
    return (w[column] * w.stores).sum() / w.stores.sum()


# ---------- Service risk ----------

def with_risk(x, loss=0.0, cost=0.0):
    """Contribution after losing a further share of orders and paying more per order. x = scenario.totals."""
    return (1 - loss) * (x['variable'] - x['orders'] * cost) - x['fixed']


def risk_limits(x, loss=0.0, cost=0.0):
    """Where the plan reaches zero.

    max_loss: largest further share of orders that can be lost at this extra cost (None = already below zero).
    max_cost: largest extra cost per order at this loss. budget: the same limit as a total for the period.
    """
    share, status = S.share_needed({'orders': x['orders'], 'variable': x['variable'] - x['orders'] * cost, 'fixed': x['fixed']}, 0)
    budget = with_risk(x, loss)
    orders = x['orders'] * (1 - loss)
    return {'max_loss': 1 - share if status in ('ok', 'met') else None,
            'max_cost': budget / orders if budget >= 0 and orders > 0 else None,
            'budget': budget if budget >= 0 else None}


def down(v, digits):
    """Round down, so that a limit shown on screen is never above the true limit."""
    return math.floor(round(v * 10**digits, 6)) / 10**digits


# ---------- Plan screening ----------

FEES = (None, 0, 25, 35)          # today's fees and every fee with a Stage 8 demand assumption
FEE_NAME = {None: 'Existing delivery-fee policy', 0: 'Free delivery', 25: '₹25 fee', 35: '₹35 fee'}


def store_code(sites):
    return ' '.join(f'{c[0]}{n}' for c, n in zip(CITIES, sites))


def _by_city(base, fee, outlook):
    """{(city, stores): result row}. A city's result does not depend on the store numbers of the other cities."""
    out = {}
    plans = [[n] * 4 for n in (1, 2, 3, 4)]
    if fee is None:               # 16 stores at today's fees means no change at all, so read 4-store cities from changed plans
        plans = plans[:3] + [[3, 4, 4, 4], [4, 4, 4, 3]]
    for sites in plans:
        for r in S.run(base, S.plan_of('screen', sites, fee), outlook).itertuples():
            out[r.city, r.stores] = r
    return out


def screen(base):
    """Every mix of 1 to 4 stores per city with every fee in FEES, checked against two rules and nothing else:

    1. positive contribution in the Expected outlook; 2. no city above its usual peak in the Expected outlook.
    There is no score. Plans are ordered by Expected contribution only.
    """
    rows = []
    for fee in FEES:
        cities = {o: _by_city(base, fee, o) for o in S.CASES}
        for sites in product((1, 2, 3, 4), repeat=4):
            if fee is None and sites == (4, 4, 4, 4):
                part = {o: list(S.run(base, S.TODAY_PLAN, o).itertuples()) for o in S.CASES}
            else:
                part = {o: [cities[o][k] for k in zip(CITIES, sites)] for o in S.CASES}
            e = part['Expected']
            orders, variable, fixed = (sum(getattr(r, k) for r in e) for k in ('orders', 'variable', 'fixed'))
            tight = max(e, key=lambda r: r.busiest_hour / r.p95_per_hour)
            net = {o: sum(r.scenario for r in part[o]) for o in S.CASES}
            above = [r.city for r in e if r.exceeds_p95]
            rows.append({'sites': sites, 'fee': fee, 'stores': sum(sites), 'expected': net['Expected'], 'cautious': net['Cautious'],
                         'optimistic': net['Optimistic'], 'orders': orders, 'earned': variable, 'store_costs': fixed,
                         'break_even': S.calculate_break_even(fixed, variable / orders), 'above': above,
                         'above_high_demand': [r.city for r in part['Optimistic'] if r.exceeds_p95],
                         'tight_city': tight.city, 'tight_busiest': tight.busiest_hour, 'tight_peak': tight.p95_per_hour,
                         'of_peak': tight.busiest_hour / tight.p95_per_hour,
                         'positive': net['Expected'] > 0, 'within': not above})
    d = pd.DataFrame(rows)
    d['fee'] = pd.Series([r['fee'] for r in rows], dtype=object)      # None = today's fees
    d['passes'] = d.positive & d.within
    d['result'] = ['Qualifies' if p and w else 'Loss and above historical peak workload' if not p and not w else
                   'Projected loss' if w else 'Above historical peak workload' for p, w in zip(d.positive, d.within)]
    return d.sort_values('expected', ascending=False, ignore_index=True)
