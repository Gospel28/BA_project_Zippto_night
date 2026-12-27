"""Lowest delivery fee, in ₹0.10 steps, at which a store plan covers its costs under stated assumptions.

All 256 store mixes (1 to 4 stores in each of 4 cities) are checked. Orders, costs and workload come from nightowl.scenario (the
Stage 8 engine); no solver is needed. The share of demand retained is the user's assumption and is held fixed while the fee moves,
so contribution rises by ₹1 per order for every ₹1 of fee. No customer response is fitted or predicted here.
Checked against the offline optimisation in NightOwlMILPCorrected by verify_lowest_fee.py.
"""
from itertools import product

import numpy as np

from . import scenario as S
from .model import CITIES

START, TOP, STEP = 25.0, 60.0, .1            # the search starts at the fee customers paid in the test
PLANS = np.array(list(product((1, 2, 3, 4), repeat=4)))
PILOT = tuple(S.RECOMMENDED_PLAN['sites'])
_PICK = np.arange(4), PLANS - 1


def exact(base, sites, fee, outlook, retained, avoid, rider=0.0):
    """City results of one plan, straight from the shared calculation. retained replaces the case's own fee response at every fee."""
    return S.run(base, S.plan_of('search', sites, fee, rider, response=retained), outlook, avoid=avoid, replace={'price_response': retained})


def prepare(base, outlook):
    """Orders, variable contribution, store costs and busiest hour at ₹25 with all demand retained, by city and store count."""
    out = {k: np.zeros((4, 4)) for k in ('orders', 'variable', 'busiest', 'peak', 'none_saved', 'all_saved')}
    for n in (1, 2, 3, 4):                   # a city's result does not depend on the store numbers of the other cities
        t = exact(base, [n] * 4, START, outlook, 1.0, 1.0).set_index('city').loc[CITIES]
        for key, column in (('orders', 'orders'), ('variable', 'variable'), ('busiest', 'busiest_hour'), ('peak', 'p95_per_hour'), ('all_saved', 'fixed')):
            out[key][:, n - 1] = t[column]
        out['none_saved'][:, n - 1] = exact(base, [n] * 4, START, outlook, 1.0, 0.0).set_index('city').loc[CITIES].fixed
    return out


def plans(u, retained, avoid, rider=0.0):
    """(orders, contribution at ₹25, within the historical peak workload in every city) for each of the 256 mixes."""
    each = lambda x: x[_PICK].sum(axis=1)
    orders = retained * each(u['orders'])
    fixed = each(u['none_saved'] + avoid * (u['all_saved'] - u['none_saved']))
    return orders, retained * each(u['variable']) - rider * orders - fixed, ~(retained * u['busiest'] > u['peak'])[_PICK].any(axis=1)


def _lowest(orders, value, allowed):
    """(fee, position) of the lowest break-even fee among the allowed mixes, then the highest contribution at it. None if there is none."""
    at = np.flatnonzero(allowed & (orders > 0))
    if not len(at):
        return None
    ticks = np.maximum(0, np.ceil(-10 * value[at] / orders[at] - 1e-8))
    i = np.lexsort((-(value[at] + ticks / 10 * orders[at]), ticks))[0]
    return round(START + ticks[i] / 10, 1), at[i]


def search(u, retained, avoid, rider=0.0, ceiling=35.0):
    """fee and sites of the lowest fee, or fee None with the reason.

    needed: lowest fee without a ceiling. pilot: the fee the pilot's own store plan would need if store workload were ignored.
    reason: '' | 'no orders' | 'workload' (every mix is too busy) | 'ceiling' (the needed fee is above it).
    """
    orders, value, within = plans(u, retained, avoid, rider)
    found, pilot = _lowest(orders, value, within), _lowest(orders, value, (PLANS == PILOT).all(axis=1))
    out = {'fee': None, 'sites': None, 'needed': None, 'pilot': pilot and pilot[0]}
    if found is None:
        return dict(out, reason='no orders' if pilot is None else 'workload')
    out.update(needed=found[0], sites=tuple(int(n) for n in PLANS[found[1]]))
    return dict(out, reason='ceiling') if found[0] > ceiling + 1e-9 else dict(out, fee=found[0], reason='')


def at_fee(u, fee, retained, avoid, rider=0.0):
    """What a given fee needs. value, sites: best contribution within the workload limit, even if negative.

    saving: smallest closed-store saving (0 to 1) at which some mix covers its costs with this share retained; None = not even at 100%.
    retention: smallest share retained (0.1-point steps) at which some mix does so with this saving; None = no share does.
    """
    orders, value, within = plans(u, retained, avoid, rider)
    money = np.where(within & (orders > 0), value + (fee - START) * orders, -np.inf)
    out = {'value': None, 'sites': None, 'saving': None, 'retention': None}
    if np.isfinite(money.max()):
        i = int(money.argmax())
        out.update(value=float(money[i]), sites=tuple(int(n) for n in PLANS[i]))
        none = money - avoid * (u['none_saved'] - u['all_saved'])[_PICK].sum(axis=1)
        gain = (u['none_saved'] - u['all_saved'])[_PICK].sum(axis=1)
        need = np.where(none >= 0, 0, np.where(gain > 0, -none / np.where(gain > 0, gain, 1), np.inf))
        out['saving'] = float(need.min()) if need.min() <= 1 else None
    for share in np.arange(1, 1001) / 1000:
        o, v, w = plans(u, share, avoid, rider)
        if (w & (v + (fee - START) * o >= 0)).any():
            out['retention'] = float(share)
            break
    return out


def workload_limit(u, sites=PILOT):
    """(share of demand retained, city) above which a store plan passes the historical peak workload. Can be more than 1."""
    room = [u['peak'][i, n - 1] / u['busiest'][i, n - 1] for i, n in enumerate(sites)]
    i = int(np.argmin(room))
    return float(room[i]), CITIES[i]
