"""Stage 10 · Ask the Data.

Deterministic, rule-based reading of plain-English questions about the pinned
Night Owl summary. Every answer is looked up from existing pre-aggregated rows
through nightowl.metrics.select and nightowl.metrics.drill. Ratios such as
"rider cost per order" divide two columns of the same row. Nothing is
re-aggregated, estimated, forecast or simulated here, and questions that need
those are routed to the dashboard page that owns them.
"""
import re
from dataclasses import dataclass, field

import pandas as pd

from .data import KEY
from .filters import week
from .metrics import drill, select
from .ui import money

DEFAULT = {'city': 'All', 'band': 'Night', 'wk': 0, 'arm': 'All'}
DIM_LABEL = {'city': 'City', 'band': 'Hour band', 'wk': 'Week', 'arm': 'Experiment group'}
PLURAL = {'city': 'cities', 'band': 'hour bands', 'wk': 'weeks', 'arm': 'experiment groups'}
BAND_LABEL = {'Night': 'Night · 00–04', 'Day': 'Day · 04–24', 'All': 'All hours'}
ARM_LABEL = {'All': 'All groups', 'control': 'Control · paid delivery', 'free_delivery': 'Free delivery'}
CITIES = ['Bengaluru', 'Gurugram', 'Hyderabad', 'Mumbai']
WEEKS = range(1, 9)

# name: (label, format, higher is better)
METRICS = {
    'orders': ('Delivered orders', 'count', True),
    'gmv': ('Gross GMV', 'money0', True),
    'discounts': ('Discounts', 'money0', False),
    'fees': ('Delivery fees collected', 'money0', True),
    'riders': ('Rider cost', 'money0', False),
    'packaging': ('Packaging cost', 'money0', False),
    'fixed': ('Night store cost', 'money0', False),
    'revenue': ('Platform revenue', 'money0', True),
    'cm': ('Contribution', 'money0', True),
    'unit': ('Contribution per order', 'money2', True),
    'aov': ('Average order value', 'money2', True),
    'service': ('On-time rate', 'pct', True),
    'ontime': ('On-time deliveries', 'count', True),
    'late': ('Late deliveries', 'count', False),
    'late_rate': ('Late rate', 'pct', False),
    'active': ('Active customers', 'count', True),
    'repeaters': ('Repeat buyers', 'count', True),
    'repeat_rate': ('Repeat-buyer rate', 'pct', True),
    'freq': ('Orders per active customer', 'ratio', True),
    'share': ('Share of all-hours orders', 'pct', True),
}
PER_ORDER = ['fees', 'revenue', 'discounts', 'riders', 'packaging', 'fixed']
for _m in PER_ORDER:
    METRICS[_m + '_po'] = (METRICS[_m][0] + ' per order', 'money2', METRICS[_m][2])
PER_ORDER_MAP = {'gmv': 'aov', 'cm': 'unit', **{m: m + '_po' for m in PER_ORDER}}
HEADLINE_SET = ['orders', 'aov', 'unit', 'service', 'repeat_rate']

CITY_ALIASES = {'bengaluru': 'Bengaluru', 'bangalore': 'Bengaluru', 'blr': 'Bengaluru',
                'gurugram': 'Gurugram', 'gurgaon': 'Gurugram', 'hyderabad': 'Hyderabad',
                'hyd': 'Hyderabad', 'mumbai': 'Mumbai', 'bombay': 'Mumbai'}
OTHER_CITIES = r'\b(new delhi|delhi|ncr|noida|pune|chennai|kolkata|ahmedabad|jaipur|lucknow|chandigarh|kochi|indore)\b'
MONTHS = (r'\b(january|february|march|april|june|july|august|september|october|november|december'
          r'|jan|feb|aug|sept?|oct|nov|dec|monthly|month|months|year|yearly|annual)\b')

UNSUPPORTED = [
    (r'\b(except|excluding|exclude|other than|apart from|besides|but not)\b',
     'Exclusions are not supported. Name the cities, weeks, hour bands or groups to include.'),
    (r'\b(forecast\w*|predict\w*|projection\w*|future|next\s*(week|month|quarter|year)|2027)\b',
     'Ask the Data reads observed history only (28 Sep – 22 Nov 2026). '
     'For the 23 Nov – 20 Dec planning range, open Demand Forecasting.'),
    (r'\b(what\s*if|simulat\w*|scenarios?|if\s*we|should\s*(we|i|zippto)|clos(e|ing|ure)\s*(a\s*|\w+\s*)?stores?)\b',
     'Ask the Data does not run scenarios or recommend decisions. Use the Interactive Decision '
     'Simulator to change stores, fees, demand and costs.'),
    (r'\b(significan\w*|p[\s-]*values?|confidence|intervals?|statistic\w*|lift|uplift|effects?|causal\w*|impact\w*)\b',
     'Statistical effects, intervals and p-values are on the Experiment Analysis page. Here you can '
     "compare observed group totals, e.g. 'orders for free delivery vs control'."),
    (r'\b\d{1,2}\s*(am|pm)\b|\b\d{1,2}:\d{2}\b|\b(hourly|per\s*hour|each\s*hour|by\s*hour|which\s*hour|what\s*hour|peak\s*hour)\b',
     'The summary holds hour bands only: Night 00–04 and Day 04–24. Hour-by-hour figures are not available here.'),
    (r'\b(products?|items?|skus?|categor(y|ies)|brands?|(which|each|per|by|individual)\s*stores?|store[\s-]*(level|wise)|store\s*id)\b',
     'Product, category, store and rider-level detail is not in the summary. It holds totals by city, '
     'hour band, week and experiment group.'),
    (OTHER_CITIES, '{0} is not in the data. Cities available: ' + ', '.join(CITIES) + '.'),
    (MONTHS, 'The summary is weekly over 28 Sep – 22 Nov 2026. Ask by week 1–8 '
             '(W1 starts 28 Sep, W8 starts 16 Nov), or leave the week out for the full period.'),
]

TOTAL = (r'\b(all|whole|entire)\s*(the\s*)?(cities|network|markets?)\b|\bnetwork(\s*wide)?\b|\bnationwide\b'
         r'|\boverall\b|\bin\s*total\b|\bcombined\b|\baltogether\b')
DAILY = r'\b(per|a|each|every|by)\s*day\b|\bdaily\b|\bper\s*night\b|\bnightly\b|\beach\s*night\b'
ORDINALS = {'first': 1, '1st': 1, 'opening': 1, 'second': 2, '2nd': 2, 'third': 3, '3rd': 3,
            'fourth': 4, '4th': 4, 'fifth': 5, '5th': 5, 'sixth': 6, '6th': 6, 'seventh': 7,
            '7th': 7, 'eighth': 8, '8th': 8, 'last': 8, 'latest': 8, 'final': 8, 'most recent': 8}
DIMENSIONS = [
    ('band', 'All', r'\b(all|any|every)\s*(hours?|times?|day\s*long)\b|\b24\s*(hours?|h|x\s*7)\b'
                    r'|\b(whole|entire|full)\s*day\b|\bround\s*the\s*clock\b'),
    ('band', 'Night', r'\b(late[\s-]*)?night(s|time)?\b|\bnight[\s-]*time\b|\bovernight\b|\bmidnight\b'),
    ('band', 'Day', r'\bday[\s-]*time\b|\bdaytime\b|(?<!of )\bday\b|\bdaylight\b'),
    ('arm', 'free_delivery', r'\bfree[\s-]*(delivery|shipping)(\s*(group|arm|cohort))?\b'
                             r'|\btreatment(\s*(group|arm))?\b|\b(fee\s*)?waiver\b'),
    ('arm', 'control', r'\bcontrol(\s*(group|arm|cohort))?\b|\bpaid[\s-]*delivery(\s*(group|arm))?\b|\bpaid\s*(group|arm)\b'),
]
NOUNS = [
    ('wk', r'\bweek[\s-]*(by|on|over)[\s-]*week\b|\bweek(s|ly)?\b|\bover\s*time\b|\btrends?\b|\bwow\b'),
    ('city', r'\bcit(y|ies)\b|\bmarkets?\b|\blocations?\b|\bregions?\b'),
    ('arm', r'\b(experiment(al)?\s*)?(groups?|arms?|cohorts?|variants?)\b|\bexperiment\b|\ba/?b\b'),
    ('band', r'\b(hour\s*)?bands?\b|\btime\s*of\s*day\b|\bshifts?\b'),
]
RANKS = [
    ('max', r'\b(highest|most|max(imum)?|top|largest|biggest|greatest|peak|leads?|leading|more|higher|larger|bigger)\b'),
    ('min', r'\b(lowest|least|fewest|min(imum)?|smallest|bottom|weakest|less|lower|fewer|smaller)\b'),
    ('best', r'\b(best|strongest|better)\b'),
    ('worst', r'\b(worst|poorest|worse)\b'),
]
FIRST_METRICS = [
    ('freq', r'\b(orders?|deliveries|purchases)\s*(per|/|an?)\s*(customer|buyer|user|shopper)\b'
             r'|\b(order|purchase)\s*frequency\b|\bfrequency\b'),
    ('unit', r'\b(contribution(\s*margin)?|cm|margin|profit)\s*(per|/|for\s*each)\s*(order|delivery)\b'
             r'|\bunit\s*(economics|cm|contribution|margin)\b'),
]
PER_ORDER_PATTERN = r'\b(per|/|for\s*each|each)\s*(order|delivery)\b'
METRIC_PATTERNS = [
    ('late_rate', r'\blate[\s-]*(rate|share|percent(age)?|ratio)\b|\b(share|percent(age)?|proportion|%)\s*(of\s*)?'
                  r'(orders\s*|deliveries\s*)?(that\s*(are|were|arrived|arrive)\s*|delivered\s*|arriving\s*)?late\b'),
    ('ontime', r'\b(number|count)\s*of\s*on[\s-]*time(\s*(orders|deliveries))?\b|\bhow\s*many\s*on[\s-]*time(\s*(orders|deliveries))?\b'
               r'|\bon[\s-]*time\s*(orders|deliveries|count)\b|\bwithin\s*(the\s*)?promise\b'),
    ('service', r'\bon[\s-]*time(\s*(rate|share|percent(age)?|ratio|performance|%))?\b|\bpunctual(ity)?\b'
                r'|\bservice(\s*level)?\b|\bsla\b'),
    ('late', r'\b(late|delayed)(\s*(orders|deliveries))?\b|\bdelays?\b'),
    ('repeaters', r'\b(number|count)\s*of\s*repeat[\s-]*(buyers|customers)\b|\bhow\s*many\s*repeat[\s-]*(buyers|customers)\b'
                  r'|\brepeaters\b'),
    ('repeat_rate', r'\brepeat[\s-]*(buyers?|customers?|purchases?|orders?)?(\s*(rate|share|percent(age)?|ratio))?\b'
                    r'|\bretention(\s*rate)?\b|\bloyalty\b'),
    ('active', r'\b(active\s*|unique\s*|distinct\s*)?(customers|buyers|users|shoppers)\b|\bactive\b'),
    ('aov', r'\baov\b|\baverage\s*(order|basket)(\s*(value|size))?\b|\bbasket(\s*(value|size))?\b|\bticket\s*size\b'),
    ('share', r'\b(order\s*)?share(\s*of\s*(orders|deliveries))?\b|\b(proportion|percent(age)?|fraction)\s*of\s*(orders|deliveries)\b'
              r'|\b(order\s*)?mix\b'),
    ('fees', r'\b(delivery\s*)?fees?(\s*(revenue|income|collected))?\b'),
    ('revenue', r'\b(platform\s*|net\s*)?revenue\b|\bnet\s*take\b|\btake[\s-]*rate\b|\bcommission\b'),
    ('gmv', r'\bgmv\b|\bgross\s*(merchandise\s*value|sales|value)\b|\bsales\b|\bturnover\b'),
    ('discounts', r'\bdiscounts?\b|\bcoupons?\b|\bpromo(tion)?s?\b'),
    ('riders', r'\brider(s|\s*(costs?|pay(ments?|outs?)?|spend|expenses?))?\b|\bdelivery\s*costs?\b'),
    ('packaging', r'\bpackag(ing|e)(\s*costs?)?\b|\bpacking(\s*costs?)?\b'),
    ('fixed', r'\b(dark\s*)?stores?\s*(costs?|expenses?|rent|overheads?)\b|\bfixed\s*costs?\b|\boverheads?\b'),
    ('__costs', r'\b(total\s*)?(costs?|expenses?|spend(ing)?)\b'),
    ('cm', r'\bcontribution(\s*margin)?\b|\bcm\b|\bmargins?\b|\bprofit(s|ability|able)?\b|\blos(s|ses|ing)\b'
           r'|\bbreak[\s-]*even\b|\bearnings?\b'),
    ('orders', r'\b(delivered\s*)?(orders?|deliver(y|ies)|volumes?|demand)\b'),
]
COST_SET = ['riders', 'packaging', 'fixed']


class _Text:
    """Lower-cased question; matched phrases are blanked so later rules cannot reuse them."""

    def __init__(self, text):
        self.s = text

    def take(self, pattern):
        hits = []

        def blank(m):
            hits.append((m.start(), m))
            return ' ' * len(m.group(0))

        self.s = re.sub(pattern, blank, self.s)
        return hits


def _norm(text):
    t = ' ' + str(text).lower() + ' '
    for a, b in (('–', '-'), ('—', '-'), ('’', "'"), ('₹', ' '), ('?', ' '), ('!', ' '), (';', ' ')):
        t = t.replace(a, b)
    return t


@dataclass
class Query:
    text: str
    metrics: list = field(default_factory=list)
    values: dict = field(default_factory=lambda: {k: [] for k in KEY})
    key: str = None
    rank: str = None
    highlight: object = None
    notes: list = field(default_factory=list)
    problem: str = None

    @property
    def filters(self):
        return {k: DEFAULT[k] if k == self.key or not self.values[k] else self.values[k][0] for k in KEY}


@dataclass
class Answer:
    ok: bool
    headline: str
    query: Query
    scope: str = ''
    table: pd.DataFrame = None
    notes: list = field(default_factory=list)
    reading: dict = field(default_factory=dict)

    @property
    def metrics(self):
        return self.query.metrics

    @property
    def key(self):
        return self.query.key


def parse(question):
    """Read a question into metrics, filters, a breakdown and a ranking direction."""
    q = Query(str(question or '').strip())
    raw = _norm(q.text)
    if not q.text:
        q.problem = 'Type a question about orders, revenue, costs, service or customers.'
        return q
    for pattern, message in UNSUPPORTED:
        m = re.search(pattern, raw)
        if m:
            q.problem = message.format(m.group(0).strip().title())
            return q
    t = _Text(raw)
    found = {k: [] for k in KEY}

    for alias, name in CITY_ALIASES.items():
        found['city'] += [(pos, name) for pos, _ in t.take(rf'\b{alias}\b')]
    totals = t.take(TOTAL)

    for pos, m in t.take(r'\bweeks?\s*(\d{1,2})\s*(?:-|to|through|until|till)\s*(?:weeks?\s*|w)?(\d{1,2})\b'):
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        found['wk'] += [(pos + i / 100, w) for i, w in enumerate(range(a, b + 1))]
    for pos, m in t.take(r'\bweeks?\s*(\d{1,2}(?:\s*(?:,|and|&|or|vs\.?|versus)\s*(?:weeks?\s*|w)?\d{1,2})+)\b'):
        found['wk'] += [(pos + i / 100, int(w)) for i, w in enumerate(re.findall(r'\d{1,2}', m.group(1)))]
    found['wk'] += [(pos, int(m.group(1))) for pos, m in t.take(r'\b(?:week|wk|w)\s*#?\s*(\d{1,2})\b')]
    ordinal = r'\b(' + '|'.join(k.replace(' ', r'\s*') for k in ORDINALS) + r')\s*week\b'
    found['wk'] += [(pos, ORDINALS[re.sub(r'\s+', ' ', m.group(1))]) for pos, m in t.take(ordinal)]
    bad = sorted({w for _, w in found['wk'] if w not in WEEKS})
    if bad:
        q.problem = (f"Week {', '.join(map(str, bad))} is outside the data. Weeks run 1–8: "
                     'W1 starts 28 Sep 2026 and W8 ends 22 Nov 2026.')
        return q

    if t.take(DAILY):
        q.notes.append('Per-day or per-night averages are not in the summary. Totals for the period are shown.')
    for dim, value, pattern in DIMENSIONS:
        found[dim] += [(pos, value) for pos, _ in t.take(pattern)]
    for k in KEY:
        q.values[k] = list(dict.fromkeys(v for _, v in sorted(found[k], key=lambda x: x[0])))

    nouns = sorted((pos, dim) for dim, pattern in NOUNS for pos, _ in t.take(pattern))
    ranks = sorted((pos, name) for name, pattern in RANKS for pos, _ in t.take(pattern))
    q.rank = ranks[0][1] if ranks else None

    metrics = [(pos, name) for name, pattern in FIRST_METRICS for pos, _ in t.take(pattern)]
    per_order = bool(t.take(PER_ORDER_PATTERN))
    metrics += [(pos, name) for name, pattern in METRIC_PATTERNS for pos, _ in t.take(pattern)]
    names = []
    for _, name in sorted(metrics):
        names += COST_SET if name == '__costs' else [name]
    if per_order:
        mapped = [PER_ORDER_MAP.get(m, m) for m in names if m != 'orders']
        names = mapped or ['unit']
    names = list(dict.fromkeys(names))
    if not names and re.search(r'\bhow\s*many\b|\bnumber\s*of\b|\bcount\b', raw):
        names = ['orders']

    multi = [k for k in KEY if len(q.values[k]) > 1]
    if len(multi) > 1:
        q.problem = ('Compare one dimension at a time, for example two cities or two weeks, '
                     f"not {' and '.join(PLURAL[k] for k in multi)} together.")
        return q
    noun_keys = list(dict.fromkeys(k for _, k in nouns))
    q.key = multi[0] if multi else (noun_keys[0] if noun_keys else None)
    ignored = [k for k in noun_keys if k != q.key]
    if ignored:
        q.notes.append(f'One breakdown at a time: showing {DIM_LABEL[q.key].lower()}. '
                       f"Ask again for {', '.join(DIM_LABEL[k].lower() for k in ignored)}.")
    if q.rank and q.key is None:
        q.key = 'wk' if q.values['city'] else 'city'
        q.notes.append(f"Ranked across {'weeks' if q.key == 'wk' else 'cities'}.")
    if q.key and len(q.values[q.key]) == 1:
        q.highlight = q.values[q.key][0]
        q.values[q.key] = []
    if totals and len(q.values['city']) > 1:
        q.notes.append('Combined totals of selected cities are not calculated. Each city is shown separately.')

    if not names:
        if q.rank:
            q.problem = "Name a metric to rank by, e.g. 'Which city has the highest on-time rate?'"
            return q
        if not (q.key or totals or any(q.values.values())):
            q.problem = 'No metric, city, hour band, week or experiment group was recognised in that question.'
            return q
        names = HEADLINE_SET
        q.notes.append('No metric was named, so the headline set is shown.')
    q.metrics = names
    if not q.values['band'] and q.key != 'band':
        q.notes.append("Hour band not stated, so Night · 00–04 is used. Say 'day' or 'all hours' to change it.")
    return q


def enrich(df):
    """Add same-row ratios used by questions. Input is the output of metrics.calculate."""
    d = df.copy()
    d['late'] = d.orders - d.ontime
    d['late_rate'] = d.late / d.orders
    d['freq'] = d.orders / d.active
    every = d.loc[d.band == 'All', ['city', 'wk', 'arm', 'orders']].rename(columns={'orders': '_all'})
    d = d.merge(every, on=['city', 'wk', 'arm'], how='left')
    d['share'] = d.orders / d['_all']
    for m in PER_ORDER:
        d[m + '_po'] = d[m] / d.orders
    return d.drop(columns='_all')


def fmt(metric, v):
    if pd.isna(v):
        return '—'
    kind = METRICS[metric][1]
    return {'count': f'{v:,.0f}', 'money0': money(v, 0), 'money2': money(v),
            'pct': f'{v:.2%}', 'ratio': f'{v:,.2f}'}[kind]


def fmt_diff(metric, d):
    kind = METRICS[metric][1]
    if kind == 'pct':
        s = f'{100 * d:+.2f} pp'
    elif kind.startswith('money'):
        s = ('+' if d >= 0 else '') + money(d, 0 if kind == 'money0' else 2)
    elif kind == 'count':
        s = f'{d:+,.0f}'
    else:
        s = f'{d:+,.2f}'
    return s.replace('-', '−')


def name(key, value):
    if key == 'wk':
        return ' '.join(week(value).split()) if value else 'All weeks'
    if key == 'band':
        return BAND_LABEL[value]
    if key == 'arm':
        return ARM_LABEL[value]
    return 'All cities' if value == 'All' else value


def _lc(label):
    return label if len(label) > 1 and label[1].isupper() else label[0].lower() + label[1:]


def answer(df, question):
    """Answer a question from the calculated summary frame (metrics.calculate output)."""
    q = parse(question)
    if q.problem:
        return Answer(False, q.problem, q)
    d = enrich(df)
    f, key, first = q.filters, q.key, q.metrics[0]
    label, _, higher = METRICS[first]
    if key and q.values[key]:
        rows = pd.concat([select(d, **{**f, key: v}) for v in q.values[key]])
    elif key:
        rows = drill(d, f, key)
    else:
        rows = select(d, **f)
    if rows.empty:
        return Answer(False, 'No matching rows in the summary. Broaden the question.', q)
    table = rows[KEY + q.metrics].reset_index(drop=True)
    scope = ' · '.join(name(k, f[k]) for k in KEY if k != key)
    notes = list(q.notes)
    reading = {'Metric': ', '.join(METRICS[m][0] for m in q.metrics)}
    for k in KEY:
        if k == key:
            shown = q.values[k] or list(table[k])
            reading[DIM_LABEL[k]] = 'Compared: ' + ', '.join(name(k, v) for v in shown)
        else:
            reading[DIM_LABEL[k]] = name(k, f[k])

    if not key:
        r = table.iloc[0]
        if len(q.metrics) == 1:
            headline = f'{label}: {fmt(first, r[first])}'
        else:
            headline = ' · '.join(f'{METRICS[m][0]} {fmt(m, r[m])}' for m in q.metrics)
    else:
        direction = None
        if q.rank:
            direction = {'max': 'max', 'min': 'min', 'best': 'max' if higher else 'min',
                         'worst': 'min' if higher else 'max'}[q.rank]
            table = table.sort_values(first, ascending=direction == 'min', kind='stable').reset_index(drop=True)
            reading['Ranking'] = ('Highest' if direction == 'max' else 'Lowest') + ' ' + _lc(label)
        elif not q.values[key]:
            table = table.sort_values(key, kind='stable').reset_index(drop=True)
        top, low = table.loc[table[first].idxmax()], table.loc[table[first].idxmin()]
        if direction:
            r = top if direction == 'max' else low
            headline = (f"{name(key, r[key])} has the {'highest' if direction == 'max' else 'lowest'} "
                        f'{_lc(label)}: {fmt(first, r[first])}')
        elif len(table) == 2:
            a, b = table.iloc[0], table.iloc[1]
            headline = (f'{label}: {name(key, a[key])} {fmt(first, a[first])} vs {name(key, b[key])} '
                        f'{fmt(first, b[first])} · difference {fmt_diff(first, a[first] - b[first])}')
        else:
            headline = (f'{label} by {DIM_LABEL[key].lower()}: highest {name(key, top[key])} '
                        f'({fmt(first, top[first])}), lowest {name(key, low[key])} ({fmt(first, low[first])})')
        if q.highlight is not None and q.highlight in set(table[key]):
            order = table.sort_values(first, ascending=not higher, kind='stable')[key].tolist()
            notes.append(f'{name(key, q.highlight)} ranks {order.index(q.highlight) + 1} of {len(order)} '
                         f'on {_lc(label)}, where rank 1 is the strongest.')

    kinds = {METRICS[m][1] for m in q.metrics}
    if (key == 'arm' or f['arm'] != 'All') and kinds & {'count', 'money0'}:
        notes.append('Group totals are not normalised by assigned customers (free delivery 21,098, control 20,902). '
                     'See Experiment Analysis for per-customer effects and intervals.')
    if set(q.metrics) & {'fixed', 'fixed_po', 'cm', 'unit'}:
        if key == 'arm' or f['arm'] != 'All':
            notes.append('Night store costs are allocated to experiment groups by city-week night order share.')
        if 'Day' in set(table.band):
            notes.append('Night store costs apply to the Night band only, so Day rows carry no store cost.')
    if set(q.metrics) & {'active', 'repeaters', 'repeat_rate', 'freq'} and (key == 'wk' or f['wk']):
        notes.append('Customer counts are measured within each selection, so a single week shows fewer '
                     'repeat buyers than the full period.')
    if 'share' in q.metrics and 'All' in set(table.band):
        notes.append('Share compares a band with all-hours orders, so the all-hours band is always 100%.')
    if 'revenue' in q.metrics or 'revenue_po' in q.metrics:
        notes.append('Platform revenue is 22% of GMV less discounts, plus delivery fees.')
    return Answer(True, headline, q, scope, table, notes, reading)
