"""Risk-aware decision support: downside cases, extra rider cost, delays, combined stress, screening and trade-offs.

All money comes from nightowl.scenario (the Stage 8 engine). Nothing here averages results or scores plans.

- Moderate is a hypothetical planning case: the midpoint of the Expected and Cautious ASSUMPTIONS, simulated in full.
- An assumption the user states REPLACES the outlook's own value. It is never added on top, so nothing counts twice.
- "Unchanged" is today's 16 stores and fees at the same demand: the comparison Stage 8 uses. As in Stage 8, service loss
  and extra cost apply only once stores or fees change.
- Delivery delays are kept apart from money: no data links closures or rider spending to minutes, or minutes to orders.
"""
from itertools import product

import pandas as pd

from . import delivery as D
from . import feasibility as F
from . import scenario as S
from .model import CITIES

OUTLOOKS = ('Expected', S.MODERATE, 'Cautious', 'Severe')
RIDER_STEPS = (0, 2, 4, 6, 8, 10)
DELAYS = (0, 1, 2, 3, 5)


def stage8_tests():
    """Names of the seven Stage 8 stress tests."""
    return list(S.config()['stress'].index)


# ---------- Combined stress ----------

def conditions(outlook='Expected'):
    """The assumptions of an outlook, as values that can be replaced one by one. hours: None = as in the plan."""
    a = S.assumptions(outlook)
    return {'demand': float(a.demand), 'response': float(a.response35), 'keep': float(a.retention), 'avoid': float(a.avoidable),
            'loss': 1 - float(a.service), 'extra': float(a.extra), 'hours': None}


def stress(base, plan, c, outlook='Expected'):
    """A plan under stated conditions. c comes from conditions(outlook), with any value replaced.

    With nothing replaced this equals scenario.run(base, plan, outlook). The fee response applies to the ₹35 fee only:
    other fees keep the evidence, or the user's own answer, that the plan already has.
    """
    if c['hours'] is not None:
        plan = dict(plan, hours=min(int(c['hours']), plan['hours']))
    replace = {}
    if S.is_changed(plan):
        replace = {'service_retention': 1 - c['loss'], 'extra_cost': c['extra']}
        if plan['fee'] == 35:
            replace['price_response'] = c['response']
    return S.run(base, plan, outlook, volume=c['demand'], keep=c['keep'], avoid=c['avoid'], replace=replace)


def pressures(base, plan, c, outlook='Expected'):
    """Where the stressed result comes from, seen from the Expected case.

    alone: [(key, value, effect)] for each condition that differs from Expected, changed on its own.
    rest:  what remains once all apply together (they overlap, and an outlook may carry over the fee test differently).
    """
    e = conditions('Expected')
    first, last = S.totals(stress(base, plan, e)), S.totals(stress(base, plan, c, outlook))
    moved = [k for k in e if (c[k] is None) != (e[k] is None) or (c[k] is not None and abs(c[k] - e[k]) > 1e-9)]
    alone = [(k, c[k], S.totals(stress(base, plan, dict(e, **{k: c[k]})))['scenario'] - first['scenario']) for k in moved]
    alone = [x for x in alone if abs(x[2]) >= .5]
    return {'start': first, 'alone': alone, 'result': last,
            'rest': last['scenario'] - first['scenario'] - sum(x[2] for x in alone)}


# ---------- Financial resilience ----------

def outlooks(base, plan):
    """Totals under Expected, Moderate, Cautious and Severe, and the lowest of the seven Stage 8 tests.

    In each, 'baseline' is the unchanged operation at the same demand and 'improvement' the gap to it.
    """
    out = {o: S.totals(S.run(base, plan, o)) for o in OUTLOOKS}
    tests = {k: S.totals(S.run(base, plan, k))['scenario'] for k in stage8_tests()}
    out['worst_test'] = min(tests, key=tests.get)
    out['worst'] = tests[out['worst_test']]
    return out


# ---------- Extra rider cost ----------

def rider_cost(base, plan, outlook='Expected', amounts=RIDER_STEPS):
    """Results at each extra rider cost per order, on top of the ₹58 a delivery already costs.

    The amount replaces the extra cost inside the outlook (₹2.50 in Moderate, ₹5 in Cautious, ₹10 in Severe).
    room: largest total extra cost per order before contribution reaches zero; None = below zero even at ₹0.
    """
    c = conditions(outlook)
    rows = [dict(S.totals(stress(base, plan, dict(c, extra=float(x)), outlook)), extra=x) for x in amounts]
    free = S.totals(stress(base, plan, dict(c, extra=0.0), outlook))
    return pd.DataFrame(rows).set_index('extra'), F.risk_limits(free)['max_cost']


# ---------- Delivery reliability ----------

def on_time(delay=0):
    """Share of recorded night orders on time if every one had arrived `delay` whole minutes later. Not a forecast."""
    d = D.shape('All', 'Night')
    return float(d.orders[d.gap + int(delay) <= 0].sum() / d.orders.sum())


def max_delay(minimum):
    """Largest whole-minute delay that still meets a minimum on-time share; None if the recorded share already misses it."""
    met = [m for m in range(0, 31) if on_time(m) >= minimum]
    return max(met) if met else None


# ---------- Every set-up, under every case ----------

def grid(base):
    """feasibility.screen (1,024 set-ups) with Moderate, Severe and the lowest of the seven Stage 8 tests added."""
    d = F.screen(base)
    value = {}
    cases = [S.MODERATE, *stage8_tests()]
    for fee in F.FEES:
        for case in cases:
            city = F._by_city(base, fee, case)
            for sites in product((1, 2, 3, 4), repeat=4):
                value[sites, fee, case] = sum(city[k].scenario for k in zip(CITIES, sites))
    for case in cases:                    # 16 stores at today's fees is no change at all, so it has no service loss or extra cost
        value[(4,) * 4, None, case] = S.totals(S.run(base, S.TODAY_PLAN, case))['scenario']
    keys = list(zip(d.sites, d.fee))
    tests = pd.DataFrame({k: [value[s, f, k] for s, f in keys] for k in stage8_tests()})
    d['moderate'] = [value[s, f, S.MODERATE] for s, f in keys]
    d['severe'], d['worst'], d['worst_test'] = tests['Severe'], tests.min(axis=1), tests.idxmin(axis=1)
    d['room'] = d.expected / d.orders     # Expected has no extra cost of its own; negative = no room
    d['unchanged'] = [f is None and s == (4,) * 4 for s, f in keys]
    return d


def rules(d, peak=True, positive=('Expected',), max_loss=None, room=0, minimum=None, delay=0):
    """The limits management switched on, in screening order: [(name, passes, reason when it fails)].

    max_loss: largest loss accepted in the lowest Stage 8 test. room: extra cost per order the plan must absorb in Expected.
    minimum: on-time share required; the assumed delay applies to every set-up except the unchanged operation.
    """
    out = []
    if peak:
        out.append(('Within the historical peak workload in every city', d.within, 'busier than the historical peak workload'))
    for o in ('Expected', S.MODERATE, 'Cautious'):
        if o in positive:
            out.append((f'Positive contribution in {o}', d[o.lower()] > 0, f'not positive in {o}'))
    if max_loss is not None:
        out.append(('Loss in the lowest stress test within your limit', d.worst >= -max_loss, 'loses more than your limit in the lowest stress test'))
    if room:
        out.append((f'Room for ₹{room:g} extra cost per order', d.room >= room, f'cannot absorb ₹{room:g} more per order'))
    if minimum is not None:
        late, now = on_time(delay) >= minimum, on_time(0) >= minimum
        out.append((f'On time at least {100 * minimum:g}%', d.unchanged.map({True: now, False: late}), 'below your on-time minimum'))
    return out


def screen(d, limits):
    """Apply the limits in order. Returns the stages [(name, remaining, removed)], the set-ups left and d with every reason."""
    left, stages = pd.Series(True, d.index), [('All operating plans', len(d), 0)]
    reasons = pd.Series('', d.index)
    for name, passes, reason in limits:
        kept = left & passes
        stages.append((name, int(kept.sum()), int(left.sum() - kept.sum())))
        reasons = reasons.where(passes, reasons.map(lambda t: t + '; ' if t else '') + reason)
        left = kept
    return stages, d[left], d.assign(reasons=reasons)


def nearest(d, limits):
    """When nothing is left: the limit that removed the last set-ups, and the set-ups that had met every limit before it."""
    left = pd.Series(True, d.index)
    for name, passes, _ in limits:
        if not (left & passes).any():
            return name, d[left]
        left &= passes
    return None, d[left]


# ---------- Trade-offs ----------

MEASURES = ('expected', 'moderate', 'worst')


def efficient(d, by=MEASURES):
    """True where no other set-up in d is at least as good on every measure and better on one (Pareto-efficient)."""
    v = d[list(by)].round(2).to_numpy()
    return pd.Series([not ((v >= r).all(axis=1) & (v > r).any(axis=1)).any() for r in v], d.index)


def as_rows(base, plans):
    """Any plans (saved ones and untested fees included) as rows that rules() and screen() can check like the 1,024 set-ups."""
    rows = []
    for p in plans:
        x = outlooks(base, p)
        e = x['Expected']
        t = S.run(base, p)
        rows.append({'expected': e['scenario'], **{o.lower(): x[o]['scenario'] for o in OUTLOOKS[1:]}, 'worst': x['worst'],
                     'worst_test': x['worst_test'], 'within': not e['above_peak'], 'above': e['above_peak'],
                     'of_peak': (t.busiest_hour / t.p95_per_hour).max(), 'room': e['scenario'] / e['orders'] if e['orders'] else float('-inf'),
                     'unchanged': not S.is_changed(p)})
    return pd.DataFrame(rows)


def choices(d, left):
    """Named choices, each by one stated rule and no score, from the set-ups that meet management's limits (left).

    expected, moderate, worst: best result among them (None when nothing is left). pilot: best Moderate result among changed
    set-ups that meet the limits and always both standard checks: positive in Expected, within the usual peak.
    'any' = the leader when store workload is ignored, to separate financial appeal from operational risk.
    """
    top = lambda x, k: x.loc[x[k].idxmax()] if len(x) else None
    return {**{k: top(left, k) for k in MEASURES}, 'pilot': top(left[left.passes & ~left.unchanged], 'moderate'),
            'unchanged': d[d.unchanged].iloc[0], 'any': {k: top(d, k) for k in MEASURES}}


SWITCH = {'demand': (0, 30000), 'response': (0, 1), 'closure': (0, 1), 'avoid': (0, 1), 'extra': (0, 58)}


def switch_point(base, a, b, key, outlook='Expected'):
    """The value of one assumption at which plans a and b give the same contribution, all else as in the outlook.

    Contribution is a straight line in each of these assumptions, so two points give the exact crossing.
    closure: share of orders kept in the cities where a runs fewer stores than b; b and a's other cities stay at plan.
    Returns the value, or None when the order of the two plans does not change anywhere in the range.
    """
    c = conditions(outlook)
    if key == 'closure':
        fewer = [x for x, m, n in zip(CITIES, a['sites'], b['sites']) if m < n]
        if not fewer:
            return None
        other = S.totals(stress(base, b, c, outlook))['scenario']
        plan = stress(base, a, c, outlook).set_index('city').scenario

        def gap(v):
            t = stress(base, a, dict(c, keep=v), outlook).set_index('city').scenario
            return t[fewer].sum() + plan.drop(fewer).sum() - other
    else:
        def gap(v):
            return (S.totals(stress(base, a, dict(c, **{key: v}), outlook))['scenario']
                    - S.totals(stress(base, b, dict(c, **{key: v}), outlook))['scenario'])
    low, high = SWITCH[key]
    first, last = gap(low), gap(high)
    if abs(last - first) < .01:
        return None
    value = low - first * (high - low) / (last - first)
    return float(value) if low + 1e-9 < value < high - 1e-9 else None
