"""One-variable sensitivity of the plan on screen, for every setting that can change its result.

Every plotted value is a full run of nightowl.scenario (the shared Stage 8 calculation): one variable moves, all other settings
stay exactly as selected. Nothing is fitted or interpolated, and no customer response is assumed for a fee nobody has tested.
Money and delivery times stay apart: no data links rider pay or closures to minutes, or minutes to orders.
"""
import math

from . import resilience as R
from . import scenario as S
from .model import CITIES

LINE, BARS = 'line', 'bars'
STORE = 'stores '                                  # key of a city's store number: 'stores Mumbai'
# key: (name on screen, lowest value, highest value, smallest width of the chart). Values are in the units of the control.
CONTINUOUS = {
    'rider': ('Rider expenditure per order', -30, 50, 10),
    'response': ('Demand retained at the fee', 0, 100, 40),
    'demand': ('Night demand', None, None, None),
    'keep': ('Demand retained after closures', 0, 100, 30),
    'avoid': ('Closed-store cost saved', 0, 100, 60),
    'basket': ('Average order value', -40, 50, 20),
    'discount': ('Extra discount per order', 0, 150, 10),
    'loss': ('Further orders lost to poor service', 0, 20, 20),
    'cost': ('Further operating cost per order', 0, 20, 10),
}
DISCRETE = {'fee': 'Delivery fee', **{STORE + c: f'Night stores in {c}' for c in CITIES}, 'hours': 'Hours open from midnight'}
DELAY = 'delay'
NAMES = {**{k: v[0] for k, v in CONTINUOUS.items()}, **DISCRETE, DELAY: 'Delivery delay (on-time share)'}
ORDER = ('rider', 'fee', 'response', *(STORE + c for c in CITIES), 'keep', 'avoid', 'demand', 'basket', 'discount', 'hours', 'loss', 'cost', DELAY)
RUPEES, SHARES = ('rider', 'discount', 'cost'), ('response', 'keep', 'avoid', 'basket', 'loss')


class Setting:
    """The plan on screen with everything the Simulator applies to it."""

    def __init__(self, base, plan, outlook='Expected', forecast=True, keep=None, avoid=None, loss=0, cost=0):
        """keep: share kept where a store closes, also used when a variant closes a store the plan keeps open.
        loss (%), cost (₹): further service risk. They move only their own two charts: the main result does not include them."""
        a = S.assumptions(outlook)
        self.base, self.plan, self.outlook, self.forecast = base, plan, outlook, forecast
        self.demand = float(a.demand if forecast else base.orders.sum())
        self.keep, self.avoid = (float(a.retention) if keep is None else keep), (float(a.avoidable) if avoid is None else avoid)
        self.loss, self.cost = loss, cost
        self.closes = any(n < 4 for n in plan['sites'])

    def value(self, key):
        """The selected value, in the units of its control (percent, rupees, stores, hours or orders)."""
        if key.startswith(STORE):
            return self.plan['sites'][CITIES.index(key[len(STORE):])]
        return {'demand': self.demand, 'keep': round(100 * self.keep), 'avoid': round(100 * self.avoid), 'loss': self.loss, 'cost': self.cost,
                'basket': round(100 * (self.plan['basket'] - 1)), DELAY: 0,
                'response': None if self.plan['response'] is None else S.number(100 * self.plan['response'], 4)}.get(key, self.plan.get(key))

    def run(self, key=None, v=None):
        """Totals with one variable at v and everything else as selected."""
        plan, k = self.plan, dict(volume=self.demand, forecast=self.forecast, keep=self.keep, avoid=self.avoid)
        if key in ('loss', 'cost'):                # the two further risks belong together, so the other one stays at its own value
            k.update(loss=self.loss / 100, cost=self.cost)
            k[key] = v / 100 if key == 'loss' else v
        elif key in ('keep', 'avoid'):
            k[key] = v / 100
        elif key == 'demand':
            k['volume'] = v
        elif key == 'fee':
            plan = dict(plan, fee=v, response=plan['response'] if v == plan['fee'] else None)
        elif key == 'response':
            plan = dict(plan, response=v / 100)
        elif key == 'basket':
            plan = dict(plan, basket=1 + v / 100)
        elif key and key.startswith(STORE):
            i = CITIES.index(key[len(STORE):])
            plan = dict(plan, sites=[v if j == i else n for j, n in enumerate(plan['sites'])])
        elif key:
            plan = dict(plan, **{key: v})
        return S.totals(S.run(self.base, plan, self.outlook, **k))


def options(x):
    """Variables that can change this plan's result, in a fixed order."""
    out = [k for k in ORDER if not (k == 'response' and x.plan['response'] is None or k in ('keep', 'avoid') and not x.closes)]
    return out


def choices(x, key):
    """Values of a discrete variable that have evidence, plus the selected one. A fee without a tested or stated response is never added."""
    if key == 'fee':
        fees = [f for f in S.config()['validated_fees']]
        if x.plan['fee'] is not None and x.plan['fee'] not in fees:
            fees.append(x.plan['fee'])             # it always comes with a stated share of orders kept
        return [None, *sorted(fees)]
    return [1, 2, 3, 4]


def bounds(x, key):
    _, low, high, width = CONTINUOUS[key]
    return (.4 * x.demand, 1.8 * x.demand, .4 * x.demand) if key == 'demand' else (low, high, width)


def crossing(x, key, gap):
    """Where gap(totals) is zero inside the control's range, or None. Contribution is a straight line in each of these variables,
    so two runs give the point; a third run confirms it."""
    low, high, _ = bounds(x, key)
    a, b = gap(x.run(key, low)), gap(x.run(key, high))
    if abs(b - a) < .01 or (a > 0) == (b > 0) and a and b:
        return None
    v = low - a * (high - low) / (b - a)
    return float(v) if low <= v <= high and abs(gap(x.run(key, v))) < .5 else None


def _step(width):
    return next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 2000, 5000, 10000) if width / s <= 11)


def line(x, key):
    """A continuous variable: points around the selected value and, where they exist, break-even and the switch to the current operation."""
    low, high, width = bounds(x, key)
    now = x.value(key)
    even = crossing(x, key, lambda t: t['scenario'])
    level = crossing(x, key, lambda t: t['improvement'])
    near = [now, 0] if key in RUPEES + ('basket',) and abs(now) <= 2 * width else [now]
    if even is not None and abs(even - now) <= 2.5 * width:
        near.append(even)
    a, b = min(near), max(near)
    short = max(0, width - (b - a))
    a, b = a - short / 2 - .05 * (b - a), b + short / 2 + .05 * (b - a)
    if a < low:
        a, b = low, max(b, low + width)
    if b > high:
        a, b = max(low, min(a, high - width)), high
    if key in RUPEES and min(near) >= 0 and a < 0:      # nothing below today unless it matters
        a, b = 0, max(b, width)
    step = _step(b - a)
    first, last = max(low, step * math.floor(a / step)), min(high, step * math.ceil(b / step))
    at = sorted({now, *(v for v in (step * i for i in range(math.ceil(first / step), math.floor(last / step) + 1)))})
    if key != 'demand':
        at = [S.number(v, 4) for v in at]      # whole steps, plus the selected value exactly as entered
    y = [x.run(key, v)['scenario'] for v in at]
    return {'kind': LINE, 'key': key, 'x': at, 'y': y, 'now': now, 'even': even, 'level': level,
            'per_unit': (y[-1] - y[0]) / (at[-1] - at[0]), 'result': y[at.index(now)]}


def bars(x, key):
    """A discrete variable: one full result per option. There is nothing between two options, so no line joins them."""
    at = choices(x, key)
    runs = [x.run(key, v) for v in at]
    now = x.value(key)
    return {'kind': BARS, 'key': key, 'x': at, 'y': [t['scenario'] for t in runs], 'now': now, 'result': runs[at.index(now)]['scenario'],
            'above': [t['above_peak'] for t in runs]}


def delay(minutes=0):
    """On-time share if every recorded night order had arrived later. Hypothetical, and kept apart from the money."""
    at = list(range(0, 11))
    return {'kind': DELAY, 'key': DELAY, 'x': at, 'y': [R.on_time(m) for m in at], 'now': minutes, 'result': R.on_time(minutes)}


def result(x, key, minutes=0):
    return delay(minutes) if key == DELAY else bars(x, key) if key in DISCRETE else line(x, key)
