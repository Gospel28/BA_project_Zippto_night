"""Ask the Data: lookups of recorded results.

Deterministic, rule-based reading of plain-English questions about the pinned
Night Owl summary. Answers are looked up from pre-aggregated rows through
nightowl.metrics.select and nightowl.metrics.drill. Ratios such as "rider cost
per order" divide two columns of the same row.

When a question leaves something out ("without Mumbai") or asks for selected
cities or weeks together, only totals that can be added are added, from rows
that do not overlap, and every ratio is worked out again from those totals.
Percentages are never averaged. Customers are never added across weeks.

Nothing is estimated, forecast or simulated here. nightowl.assistant answers
those questions and calls this module for the recorded ones.
"""
import re
from dataclasses import dataclass, field

import pandas as pd

from . import delivery as D
from .data import KEY
from .filters import week
from .metrics import calculate, drill, select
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
    'before': ('Contribution before store costs', 'money0', True),
    'costs': ('Rider, packaging and store costs', 'money0', False),
    'per_day': ('Average orders per night or day', 'ratio', True),
    'store_night': ('Orders per store per night', 'ratio', True),
    'cm_customer': ('Contribution per active customer', 'money2', True),
    'time': ('Average delivery time', 'min', False),
    'late_by': ('Late-order delay', 'min', False),
    'p50': ('Typical delivery time', 'min', False),
    'p90': ('Nine in ten orders arrive within', 'min', False),
}
PER_ORDER = ['fees', 'revenue', 'discounts', 'riders', 'packaging', 'fixed', 'before', 'costs']
for _m in PER_ORDER:
    METRICS[_m + '_po'] = (METRICS[_m][0] + ' per order', 'money2', METRICS[_m][2])
PER_ORDER_MAP = {'gmv': 'aov', 'cm': 'unit', **{m: m + '_po' for m in PER_ORDER}}
HEADLINE_SET = ['orders', 'aov', 'unit', 'service', 'repeat_rate']
# Totals that can be added over rows that do not overlap. Everything else is a ratio of these, or cannot be combined.
ADDITIVE = ['orders', 'gmv', 'discounts', 'fees', 'riders', 'ontime', 'fixed', 'minutes', 'late_minutes']
CUSTOMERS = ['active', 'repeaters']                # each customer belongs to one city and one test group, but orders in many weeks
CUSTOMER_METRICS = {'active', 'repeaters', 'repeat_rate', 'freq', 'cm_customer'}
CONTRIBUTION = {'cm', 'unit', 'cm_customer'}

CITY_ALIASES = {'bengaluru': 'Bengaluru', 'bangalore': 'Bengaluru', 'blr': 'Bengaluru',
                'gurugram': 'Gurugram', 'gurgaon': 'Gurugram', 'hyderabad': 'Hyderabad',
                'hyd': 'Hyderabad', 'mumbai': 'Mumbai', 'bombay': 'Mumbai'}
OTHER_CITIES = r'\b(new delhi|delhi|ncr|noida|pune|chennai|kolkata|ahmedabad|jaipur|lucknow|chandigarh|kochi|indore)\b'
MONTHS = (r'\b(january|february|march|april|june|july|august|september|october|november|december'
          r'|jan|feb|aug|sept?|oct|nov|dec|monthly|month|months|year|yearly|annual)\b')

UNSUPPORTED = [
    (r'\b(forecast\w*|predict\w*|projection\w*|future|next\s*(week|month|quarter|year)|2027)\b',
     'Ask the Data reads recorded history only (28 Sep – 22 Nov 2026). '
     'For the 23 Nov – 20 Dec planning range, open Demand Forecasting.'),
    (r'\b(what\s*if|simulat\w*|scenarios?|if\s*we|should\s*(we|i|zippto)|clos(e|ing|ure)\s*(a\s*|\w+\s*)?stores?)\b',
     'Ask the Data does not run scenarios or recommend decisions. Use the Interactive Decision '
     'Simulator to change stores, fees, demand and costs.'),
    (r'\b(significan\w*|p[\s-]*values?|confidence|intervals?|statistic\w*|lift|uplift|effects?|causal\w*|impact\w*)\b',
     'Statistical effects, intervals and p-values are on the Experiment Analysis page. Here you can '
     "compare recorded group totals, e.g. 'orders for free delivery vs control'."),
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
         r'|\boverall\b|\bin\s*total\b|\bcombined\b|\baltogether\b|\btogether\b')
NOT = (r'\b(except(\s+for)?|excluding|exclude|excl|other\s+than|apart\s+from|besides|but\s+not|without|minus|ignoring|leaving\s+out|leave\s+out'
       r'|(all|every)(\s+(the\s+)?(cit(y|ies)|weeks?))?\s+but|not(\s+(in|for|at|during|from|including|counting))?)\s*(the\s+)?$')
LINK = r'\s*(,|and|or|&|nor|,\s*and)\s*(the\s+)?'
LOSS = r'\blos(s|ses|ing|es?|t)\b|\bunprofitable\b|\bnegative\s+(contribution|margin)\b'
GAIN = r'\bprofitable\b|\b(make|makes|made|making|earn|earns|earned)\s*(any\s*|a\s*)?(money|profit)\b|\bin\s*profit\b|\bcover(s|ed)?\s*(its|their)?\s*costs?\b'
CHANGE = (r'\b(growth|grew|grow(s|n|ing)?|chang(e|ed|es|ing)|increas(e|es|ed|ing)|decreas(e|es|ed|ing)|declin(e|es|ed|ing)|fell|fall(s|en|ing)?'
          r'|drop(s|ped|ping)?|rose|ris(e|es|en|ing)|went\s+(up|down))\b')
NUMBER = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8}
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
    ('time', r'\bhow\s*(fast|quick(ly)?|long|slow(ly)?)\b(\s*(do|does|did|are|is|was|were))?(\s*(the|our))?(\s*(orders?|deliver(y|ies)))?'
             r'(\s*(take|arrive|delivered))?|\b(average\s*|mean\s*)?(delivery|deliveries|order)\s*(times?|speeds?|duration|minutes)\b'),
    ('late_by', r'\bhow\s*late\b(\s*(are|is|were|was))?(\s*the)?(\s*late)?(\s*(orders?|deliveries))?'
                r'|\b(average|typical|mean)\s*(delays?|lateness)\b(\s*when\s*late)?|\bdelay\s*when\s*late\b|\bminutes\s*late\b'),
]
PER_ORDER_PATTERN = r'\b(per|/|for\s*each|each)\s*(order|delivery)\b'
METRIC_PATTERNS = [
    ('p90', r'\bnine\s*in\s*ten\b|\b(90th\s*percentile|p90)\b'),
    ('p50', r'\b(median|p50)\b'),
    ('before', r'\bbeforestorecosts\b'),
    ('costs', r'\btotal\s*(recorded\s*|night\s*)?(costs?|expenses?|spend(ing)?)\b'),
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
           r'|\bbreak[\s-]*even\b|\bearnings?\b|\blos(es?|t)\b(\s*money)?|\bunprofitable\b|\b(make|makes|made|making)\s*(any\s*)?money\b'),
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
    second: str = None                                    # second breakdown, always weeks: "Mumbai and Hyderabad by week"
    only: dict = field(default_factory=dict)              # rows left in a breakdown after an exclusion
    add: dict = field(default_factory=dict)               # {dimension: values} to add up into one selection
    limit: int = None                                     # "top 2"
    loss: bool = False
    gain: bool = False
    change: bool = False
    percent: bool = False
    named: set = field(default_factory=set)               # what the question itself stated
    kept: list = field(default_factory=list)              # what was carried over from the earlier question
    rest: str = ''                                        # words that matched nothing

    @property
    def filters(self):
        f = {k: DEFAULT[k] if k in (self.key, self.second) or not self.values[k] else self.values[k][0] for k in KEY}
        return {**f, **{k: part(k, v) for k, v in self.add.items()}}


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


def everything(dim):
    return {'city': CITIES, 'wk': list(WEEKS), 'band': ['Night', 'Day'], 'arm': ['control', 'free_delivery']}[dim]


def part(dim, values):
    """Name of several cities or weeks taken together. Also used as their value in the combined rows."""
    left = [v for v in everything(dim) if v not in values]
    short = (lambda v: f'week {v}') if dim == 'wk' else str
    if len(left) < len(values):
        return f"{'All weeks' if dim == 'wk' else 'All cities'} except {' and '.join(short(v) for v in left)}"
    if dim == 'wk' and len(values) > 2 and list(values) == list(range(min(values), max(values) + 1)):
        return f'Weeks {min(values)} to {max(values)} together'
    return ' + '.join(short(v) for v in values) + ' together'


def _excluded(raw, spans):
    """Positions of the entities that a "not", "except" or "without" applies to, including lists: "except Mumbai and week 8"."""
    out, last = set(), None
    for start, end, _ in sorted(spans, key=lambda x: x[:2]):
        chained = last is not None and re.fullmatch(LINK, raw[last:start])
        if chained or re.search(NOT, raw[:start]):
            out.add(start)
            last = end
        else:
            last = None
    return out


def parse(question, prior=None, strict=True):
    """Read a question into metrics, filters, a breakdown and a ranking direction.

    prior: the Query of the earlier question when this one is a follow-up. What the follow-up does not state is carried over
    and listed in Query.kept.
    strict: False reads only the scope of a question about plans, forecasts or the experiment, which nightowl.assistant answers.
    """
    q = Query(str(question or '').strip())
    raw = _norm(q.text)
    if not q.text:
        q.problem = 'Type a question about orders, revenue, costs, service or customers.'
        return q
    raw = re.sub(r'\bnight\s+(service|operations?|business|network|delivery(?!\s*(times?|fees?|costs?|speed|minutes|duration)))\b', ' night ', raw)
    raw = re.sub(r'\bnot\s+(delivered\s+|arriv\w+\s+)?on[\s-]*time\b', ' late ', raw)
    raw = re.sub(r'\b(contribution\s*(margin)?|cm|margin)\s*(before|excluding|without)\s*(the\s*)?(night\s*)?(store|fixed)\s*costs?\b', ' beforestorecosts ', raw)
    raw = re.sub(r'\b(orders?\s*)?(per|each|every|by|a)\s*(dark\s*|open\s*|night\s*)?stores?[\s-]*(per|a|each|/|and|every)\s*(night|day)\b', ' storenight ', raw)
    lose_each = (r'\b(contribution|cm|margin|profit|los(s|ses|e|t|ing)|earn(ed|ings?)?|mak(e|ing)|made)\b(?=[^.]{0,24}\b(per|for\s*each|each|an?)\s*'
                 r'(active\s*)?(customer|buyer|user|shopper)\b)')
    q.loss, q.change = bool(re.search(LOSS, raw)), bool(re.search(CHANGE, raw))
    q.gain = bool(re.search(GAIN, raw)) and not q.loss
    q.percent = bool(re.search(r'\bpercent(age)?\s*(difference|change|gap|growth|higher|lower|more|less)\b|%\s*(difference|change|gap|growth)|\bin\s*(percent(age)?|%)(\s*terms)?\b|\bas\s*a\s*percent(age)?\b', raw))
    if re.search(lose_each, raw):
        raw = re.sub(r'\b(per|for\s*each|each|an?)\s*(active\s*)?(customer|buyer|user|shopper)\b', ' percustomer ', raw)
    for pattern, message in UNSUPPORTED if strict else ():
        m = re.search(pattern, raw)
        if m:
            q.problem = message.format(m.group(0).strip().title())
            return q
    t = _Text(raw)
    found, spans = {k: [] for k in KEY}, []

    def add(dim, hits):
        for start, m, values in hits:
            spans.append((start, m.end(), dim))
            found[dim] += [(start, v) for v in values]

    add('city', [(pos, m, [name]) for alias, name in CITY_ALIASES.items() for pos, m in t.take(rf'\b{alias}\b')])
    totals = t.take(TOTAL)
    if any(re.search(NOT, raw[:pos]) for pos, _ in totals):
        q.problem = 'Nothing is left after that exclusion. Name the cities or weeks to include.'
        return q

    for pos, m in t.take(r'\bweeks?\s*(\d{1,2})\s*(?:-|to|through|until|till)\s*(?:weeks?\s*|w)?(\d{1,2})\b'):
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        ends = q.change and (a, b) != (b, a)
        add('wk', [(pos, m, [a, b] if ends else list(range(a, b + 1)))])
    add('wk', [(pos, m, [int(w) for w in re.findall(r'\d{1,2}', m.group(1))]) for pos, m in
               t.take(r'\bweeks?\s*(\d{1,2}(?:\s*(?:,|and|&|or|vs\.?|versus)\s*(?:weeks?\s*|w)?\d{1,2})+)\b')])
    add('wk', [(pos, m, [int(m.group(1))]) for pos, m in t.take(r'\b(?:week|wk|w)\s*#?\s*(\d{1,2})\b')])
    ordinal = r'\b(' + '|'.join(k.replace(' ', r'\s*') for k in ORDINALS) + r')\s*week\b'
    add('wk', [(pos, m, [ORDINALS[re.sub(r'\s+', ' ', m.group(1))]]) for pos, m in t.take(ordinal)])
    bad = sorted({w for _, w in found['wk'] if w not in WEEKS})
    if bad:
        q.problem = (f"Week {', '.join(map(str, bad))} is outside the data. Weeks run 1–8: "
                     'W1 starts 28 Sep 2026 and W8 ends 22 Nov 2026.')
        return q

    daily = bool(t.take(DAILY))
    for dim, value, pattern in DIMENSIONS:
        add(dim, [(pos, m, [value]) for pos, m in t.take(pattern)])
    gone = _excluded(raw, spans)
    for k in KEY:
        q.values[k] = list(dict.fromkeys(v for pos, v in sorted(found[k], key=lambda x: x[0]) if pos not in gone))
    left_out = {k: list(dict.fromkeys(v for pos, v in sorted(found[k], key=lambda x: x[0]) if pos in gone)) for k in KEY}
    q.named = {k for k in KEY if found[k]}

    for pos, m in t.take(r'\b(top|bottom|best|worst|highest|lowest)\s*(\d|' + '|'.join(NUMBER) + r')\b'):
        q.limit = NUMBER.get(m.group(2)) or int(m.group(2))
        q.rank = {'top': 'max', 'highest': 'max', 'bottom': 'min', 'lowest': 'min'}.get(m.group(1), m.group(1))
    nouns = sorted((pos, dim) for dim, pattern in NOUNS for pos, _ in t.take(pattern))
    ranks = sorted((pos, name) for name, pattern in RANKS for pos, _ in t.take(pattern))
    q.rank = q.rank or (ranks[0][1] if ranks else None)
    if q.rank:
        q.named.add('rank')

    metrics = [(pos, 'store_night') for pos, _ in t.take(r'\bstorenight\b')]
    if t.take(r'\bpercustomer\b'):
        metrics += [(pos, 'cm_customer') for pos, _ in t.take(lose_each.split('(?=')[0])]
    metrics += [(pos, name) for name, pattern in FIRST_METRICS for pos, _ in t.take(pattern)]
    per_order = bool(t.take(PER_ORDER_PATTERN))
    metrics += [(pos, name) for name, pattern in METRIC_PATTERNS for pos, _ in t.take(pattern)]
    names = []
    if {'riders', 'packaging', 'fixed', 'fees', 'discounts'} & {m for _, m in metrics}:
        metrics = [x for x in metrics if x[1] != '__costs']       # "spend on riders" means riders, not every cost
    for _, m in sorted(metrics):
        names += (['costs', *COST_SET] if q.rank else COST_SET) if m == '__costs' else ['costs', *COST_SET] if m == 'costs' else [m]
    if per_order:
        mapped = [PER_ORDER_MAP.get(m, m) for m in names if m != 'orders']
        if mapped[:3] == [m + '_po' for m in COST_SET]:
            mapped = ['costs_po', *mapped]
        names = mapped or ['unit']
    names = list(dict.fromkeys(names))
    if not names and re.search(r'\bhow\s*many\b|\bnumber\s*of\b|\bcount\b', raw):
        names = ['orders']
    if daily:
        if 'orders' in names:
            names[names.index('orders')] = 'per_day'
        q.notes.append('Per-day and per-night averages divide the total by the recorded days: 56, or 7 in one week.' if 'per_day' in names else
                       'Per-day or per-night averages are given for orders only. Totals for the period are shown.')
    q.rest = t.s
    q.named |= {'metric'} if names else set()

    noun_keys = list(dict.fromkeys(k for _, k in nouns))
    q.named |= {'key'} if noun_keys else set()
    if prior is not None:
        names, noun_keys = _carry(q, prior, names, noun_keys, left_out)

    # Exclusions. With two choices, leaving one out names the other. Otherwise the rest is listed, or added up.
    for k, away in left_out.items():
        if not away:
            continue
        pool = q.values[k] or everything(k)
        keep = [v for v in pool if v not in away]
        if not keep or 'All' in away:
            q.problem = f'Nothing is left after that exclusion. Name the {PLURAL[k]} to include.'
            return q
        if q.values[k] or len(keep) == 1:
            q.values[k] = keep
        elif k in noun_keys or (q.rank and not noun_keys and k == ('wk' if q.values['city'] else 'city')):
            q.only[k] = keep
        else:
            q.add[k] = keep
        q.notes.append(f"Left out: {', '.join(name(k, v) for v in away)}.")
    if totals:
        for k in ('city', 'wk'):
            if len(q.values[k]) > 1:
                q.add[k], q.values[k] = q.values[k], []

    multi = [k for k in KEY if len(q.values[k]) > 1]
    if len(multi) > 1:
        q.problem = ('Compare one dimension at a time, for example two cities or two weeks, '
                     f"not {' and '.join(PLURAL[k] for k in multi)} together.")
        return q
    q.key = multi[0] if multi else (noun_keys[0] if noun_keys else None)
    if q.key in q.add:
        q.only[q.key] = q.add.pop(q.key)
    ignored = [k for k in noun_keys if k != q.key]
    if ignored and 'wk' in (q.key, ignored[0]) and not q.rank and not q.values[ignored[0]]:
        q.key, q.second = (q.key if q.key != 'wk' else ignored[0]), 'wk'
        ignored = ignored[1:]
    if ignored:
        q.notes.append(f'One breakdown at a time: showing {DIM_LABEL[q.key].lower()}. '
                       f"Ask again for {', '.join(DIM_LABEL[k].lower() for k in ignored)}.")
    if q.rank and q.key is None:
        q.key = 'wk' if q.values['city'] else 'city'
        q.notes.append(f"Ranked across {'weeks' if q.key == 'wk' else 'cities'}.")
    if q.change and q.key is None and not q.values['wk'] and 'wk' not in q.add:
        q.key = 'wk'
    q.change = q.change and q.key == 'wk' and not q.rank and not q.second
    if q.key and len(q.values[q.key]) == 1:
        q.highlight = q.values[q.key][0]
        q.values[q.key] = []

    if not names:
        if q.rank:
            q.problem = "Name a metric to rank by, e.g. 'Which city has the highest on-time rate?'"
            return q
        if not (q.key or totals or any(q.values.values()) or q.add):
            q.problem = 'No metric, city, hour band, week or experiment group was recognised in that question.'
            return q
        names = HEADLINE_SET
        q.notes.append('No metric was named, so the headline set is shown.')
    q.metrics = names
    if 'wk' in q.add and set(names) & CUSTOMER_METRICS:
        q.problem = ('Customer figures cannot be added across weeks, because the same customer can order in several weeks. '
                     'Ask for one week, or for the full period.')
        return q
    if q.add and set(names) & {'p50', 'p90'}:
        q.problem = ('This figure cannot be worked out for several cities or weeks together from the summary. '
                     'Ask for the average delivery time instead, or for one city or week.')
        return q
    if not q.values['band'] and q.key != 'band':
        q.notes.append("Hour band not stated, so Night · 00–04 is used. Say 'day' or 'all hours' to change it.")
    return q


def _carry(q, prior, names, noun_keys, left_out):
    """Fill in what a follow-up does not state from the earlier question. Returns its metrics and breakdowns."""
    if not names and prior.metrics:
        names = list(prior.metrics)
        q.kept.append(', '.join(METRICS[m][0] for m in names[:3]) + (' and more' if len(names) > 3 else ''))
    for k in KEY:
        if q.values[k] or left_out[k] or k in noun_keys:
            continue
        if prior.values[k]:
            q.values[k] = list(prior.values[k])
            q.kept.append(', '.join(name(k, v) for v in q.values[k]))
        elif k in prior.add or k in prior.only:
            values = list(prior.add.get(k) or prior.only[k])
            (q.add if k in prior.add else q.only)[k] = values
            q.kept.append(part(k, values))
        elif prior.highlight is not None and prior.key == k and not noun_keys:
            q.values[k] = [prior.highlight]
            q.kept.append(name(k, prior.highlight))
    replaced = prior.key and (q.values[prior.key] or left_out[prior.key]) and not prior.values[prior.key]
    if not noun_keys and prior.key and not replaced and not any(len(q.values[k]) > 1 for k in KEY) and prior.highlight is None:
        noun_keys = [k for k in (prior.key, prior.second) if k]
        q.kept.append('by ' + DIM_LABEL[noun_keys[0]].lower())
        if prior.rank and not q.rank:
            q.rank, q.loss, q.limit = prior.rank, q.loss or prior.loss, q.limit or prior.limit
    return names, noun_keys


def enrich(df):
    """Add delivery minutes and same-row ratios. Input is the output of metrics.calculate."""
    d = df.copy()
    if 'minutes' not in d:
        t = D._read('summary').assign(minutes=lambda x: x.average * x.orders)
        d = d.merge(t[KEY + ['minutes', 'late_minutes', 'p50', 'p90']], on=KEY, how='left', validate='one_to_one')
    d['late'] = d.orders - d.ontime
    d['late_rate'] = d.late / d.orders
    d['time'] = d.minutes / d.orders
    d['late_by'] = d.late_minutes / d.late
    d['before'] = d.cm + d.fixed
    d['costs'] = d.riders + d.packaging + d.fixed
    if 'days' not in d:
        d['days'] = [7 if w else 56 for w in d.wk]
        d['store_nights'] = [4 * (len(CITIES) if c == 'All' else 1) * n if b == 'Night' and a == 'All' else float('nan')
                             for c, b, a, n in zip(d.city, d.band, d.arm, d.days)]
    d['per_day'] = d.orders / d.days
    d['store_night'] = d.orders / d.store_nights
    if 'active' in d:
        d['freq'] = d.orders / d.active
        d['cm_customer'] = d.cm / d.active
    every = d.loc[d.band == 'All', ['city', 'wk', 'arm', 'orders']].rename(columns={'orders': '_all'})
    d = d.merge(every, on=['city', 'wk', 'arm'], how='left')
    d['share'] = d.orders / d['_all']
    for m in PER_ORDER:
        d[m + '_po'] = d[m] / d.orders
    return d.drop(columns='_all')


def together(d, groups):
    """Rows for several cities or weeks taken together. d = enrich output, groups = {dimension: values}.

    Adds only totals that can be added, over rows that do not overlap (no "All" row is ever added), then works out every ratio
    again. Night store costs are in each city-week row once, so they are counted once.
    """
    for dim, values in groups.items():
        rows = d[d[dim].isin(values)]
        other = [k for k in KEY if k != dim]
        cols = ADDITIVE + [c for c in CUSTOMERS if c in d and dim == 'city']
        plus = ['store_nights'] + (['days'] if dim == 'wk' else [])
        t = rows.groupby(other, as_index=False).agg({**{c: 'sum' for c in cols}, 'store_nights': lambda x: x.sum(min_count=len(x)),
                                                     'days': 'sum' if 'days' in plus else 'first'})
        t[dim] = part(dim, values)
        d = enrich(calculate(t))
    return d


def fmt(metric, v):
    if pd.isna(v):
        return '—'
    kind = METRICS[metric][1]
    return {'count': f'{v:,.0f}', 'money0': money(v, 0), 'money2': money(v),
            'pct': f'{v:.2%}', 'ratio': f'{v:,.2f}', 'min': f'{v:.1f} minutes'}[kind]


def fmt_diff(metric, d):
    kind = METRICS[metric][1]
    if kind == 'pct':
        s = f'{100 * d:+.2f} pp'
    elif kind.startswith('money'):
        s = ('+' if d >= 0 else '') + money(d, 0 if kind == 'money0' else 2)
    elif kind == 'count':
        s = f'{d:+,.0f}'
    elif kind == 'min':
        s = f'{d:+.1f} minutes'
    else:
        s = f'{d:+,.2f}'
    return s.replace('-', '−')


def fmt_percent(metric, first, second):
    """Percentage difference of first against second, where that is meaningful: positive amounts, not shares."""
    if METRICS[metric][1] == 'pct' or not (first > 0 and second > 0):
        return None
    return f'{100 * (first / second - 1):+.1f}%'.replace('-', '−')


def name(key, value):
    if isinstance(value, str) and key in ('city', 'wk') and value != 'All':
        return value
    if key == 'wk':
        return ' '.join(week(value).split()) if value else 'All weeks'
    if key == 'band':
        return BAND_LABEL[value]
    if key == 'arm':
        return ARM_LABEL[value]
    return 'All cities' if value == 'All' else value


def _lc(label):
    return label if len(label) > 1 and label[1].isupper() else label[0].lower() + label[1:]


def answer(df, question, prior=None):
    """Answer a question from the calculated summary frame (metrics.calculate output)."""
    return run(df, parse(question, prior))


def _shares(rows, only, key):
    return rows[rows[key].isin(only)] if only else rows


def run(df, q):
    """Look up what a Query asks for."""
    if q.problem:
        return Answer(False, q.problem, q)
    d = enrich(df)
    if q.add:
        d = together(d, q.add)
    f, key, first = q.filters, q.key, q.metrics[0]
    label, _, higher = METRICS[first]
    if q.second:
        top = q.values[key] or q.only.get(key) or everything(key)
        rows = pd.concat([drill(d, {**f, key: v}, q.second) for v in top])
        rows = _shares(rows, q.values[q.second] or q.only.get(q.second), q.second)
    elif key and q.values[key]:
        rows = pd.concat([select(d, **{**f, key: v}) for v in q.values[key]])
    elif key:
        rows = _shares(drill(d, f, key), q.only.get(key), key)
    else:
        rows = select(d, **f)
    if rows.empty:
        return Answer(False, 'No matching rows in the summary. Broaden the question.', q)
    table = rows[KEY + q.metrics].reset_index(drop=True)
    empty = [m for m in q.metrics if table[m].isna().all()]
    if empty:
        why = ('Orders per store per night exist for the night service only, for both test groups together: the data has no daytime store count.'
               if 'store_night' in empty else 'There were no orders to work this out from in that selection.')
        return Answer(False, f'{METRICS[empty[0]][0]} is not available here. {why}', q)
    scope = ' · '.join(name(k, f[k]) for k in KEY if k not in (key, q.second))
    notes = list(q.notes)
    reading = {'Metric': ', '.join(METRICS[m][0] for m in q.metrics)}
    for k in KEY:
        if k in (key, q.second):
            shown = q.values[k] or list(dict.fromkeys(table[k]))
            reading[DIM_LABEL[k]] = 'Compared: ' + ', '.join(name(k, v) for v in shown)
        else:
            reading[DIM_LABEL[k]] = name(k, f[k])

    if not key:
        r = table.iloc[0]
        if len(q.metrics) == 1:
            headline = f'{label}: {fmt(first, r[first])}'
        else:
            headline = ' · '.join(f'{METRICS[m][0]} {fmt(m, r[m])}' for m in q.metrics)
    elif q.second:
        table = table.sort_values([key, q.second], key=lambda c: c.map(order_of(q, key)) if c.name == key else c, kind='stable').reset_index(drop=True)
        hi, lo = table.loc[table[first].idxmax()], table.loc[table[first].idxmin()]
        at = lambda r: f'{name(key, r[key])}, week {int(r.wk)}'
        headline = f'{label} by week: highest in {at(hi)} ({fmt(first, hi[first])}), lowest in {at(lo)} ({fmt(first, lo[first])})'
    else:
        direction, worst = None, q.loss and first in CONTRIBUTION
        if q.rank:
            direction = {'max': 'max', 'min': 'min', 'best': 'max' if higher else 'min',
                         'worst': 'min' if higher else 'max'}[q.rank]
            if worst:                                     # "biggest loss" is the lowest contribution, "smallest loss" the highest
                direction = {'max': 'min', 'worst': 'min', 'min': 'max', 'best': 'max'}[q.rank]
            table = table.sort_values(first, ascending=direction == 'min', kind='stable').reset_index(drop=True)
            reading['Ranking'] = ('Highest' if direction == 'max' else 'Lowest') + ' ' + _lc(label)
            if worst:
                reading['Ranking'] += ', read from the word “loss”: the lowest contribution is the biggest loss'
        elif not q.values[key] or q.change:
            table = table.sort_values(key, kind='stable').reset_index(drop=True)
        top, low = table.loc[table[first].idxmax()], table.loc[table[first].idxmin()]
        if direction and q.limit and 1 < q.limit < len(table):
            table = table.head(q.limit)
            word = ('largest losses' if direction == 'min' else 'smallest losses') if worst else 'highest' if direction == 'max' else 'lowest'
            headline = (f"{q.limit} {word}, {_lc(label)}: " +
                        ', '.join(f'{name(key, r[key])} {fmt(first, r[first])}' for _, r in table.iterrows()))
        elif direction and worst:
            r = low if direction == 'min' else top
            of = {'unit': ' per order', 'cm_customer': ' per active customer'}.get(first, '')
            headline = (f"{name(key, r[key])} has the {'largest' if direction == 'min' else 'smallest'} loss{of}: {fmt(first, abs(r[first]))}"
                        if r[first] < 0 else f'{name(key, r[key])} did not make a loss: {_lc(label)} is {fmt(first, r[first])}')
        elif direction:
            r = top if direction == 'max' else low
            headline = (f"{name(key, r[key])} has the {'highest' if direction == 'max' else 'lowest'} "
                        f'{_lc(label)}: {fmt(first, r[first])}')
        elif (q.loss or q.gain) and first in CONTRIBUTION and not q.values[key]:
            lost = [name(key, v) for v in table.loc[table[first] < 0, key]]
            made = [name(key, v) for v in table.loc[table[first] >= 0, key]]
            what = {'wk': 'week', 'city': 'city', 'band': 'hour band', 'arm': 'experiment group'}[key]
            headline = (f'Every {what} made a loss' if not made else f'No {what} made a loss' if not lost else
                        f'{len(lost)} of {len(table)} {PLURAL[key]} made a loss. Not a loss: {", ".join(made)}')
            headline += f'. Largest loss: {name(key, low[key])}, {fmt(first, abs(low[first]))}' if lost else ''
        elif q.change and len(table) > 1:
            a, b = table.iloc[0], table.iloc[-1]
            move = b[first] - a[first]
            pct = fmt_percent(first, b[first], a[first])
            headline = (f"{label} {'rose' if move > 0 else 'fell' if move < 0 else 'did not change'} from {fmt(first, a[first])} in week {int(a.wk)} "
                        f'to {fmt(first, b[first])} in week {int(b.wk)}: {pct or fmt_diff(first, move)}')
            notes.append('This compares two single weeks. It shows what changed, not why.')
        elif len(table) == 2:
            a, b = table.iloc[0], table.iloc[1]
            headline = (f'{label}: {name(key, a[key])} {fmt(first, a[first])} vs {name(key, b[key])} '
                        f'{fmt(first, b[first])} · difference {fmt_diff(first, a[first] - b[first])}')
            pct = fmt_percent(first, a[first], b[first])
            if pct and q.percent:
                headline += f' ({pct})'
            elif pct:
                notes.append(f'{name(key, a[key])} is {pct} against {name(key, b[key])}.')
            elif q.percent:
                notes.append('A percentage difference is not meaningful here: '
                             + ('shares are compared in percentage points.' if METRICS[first][1] == 'pct' else 'at least one of the values is not above zero.'))
        else:
            headline = (f'{label} by {DIM_LABEL[key].lower()}: highest {name(key, top[key])} '
                        f'({fmt(first, top[first])}), lowest {name(key, low[key])} ({fmt(first, low[first])})')
        if q.highlight is not None and q.highlight in set(table[key]):
            order = table.sort_values(first, ascending=not higher, kind='stable')[key].tolist()
            notes.append(f'{name(key, q.highlight)} ranks {order.index(q.highlight) + 1} of {len(order)} '
                         f'on {_lc(label)}, where rank 1 is the strongest.')

    kinds = {METRICS[m][1] for m in q.metrics}
    if q.add:
        notes.append(f"{' and '.join(part(k, v) for k, v in q.add.items())}: totals are added first, then every average and share is worked out from them.")
    if (key == 'arm' or f['arm'] != 'All') and kinds & {'count', 'money0'}:
        notes.append('Group totals are not normalised by assigned customers (free delivery 21,098, control 20,902). '
                     'See Experiment Analysis for per-customer effects and intervals.')
    if set(q.metrics) & {'fixed', 'fixed_po', 'cm', 'unit', 'cm_customer', 'costs', 'costs_po'}:
        if key == 'arm' or f['arm'] != 'All':
            notes.append('Night store costs are allocated to experiment groups by city-week night order share.')
        if 'Day' in set(table.band):
            notes.append('Night store costs apply to the Night band only, so Day rows carry no store cost.')
    if set(q.metrics) & CUSTOMER_METRICS and (key == 'wk' or q.second or f['wk']):
        notes.append('Customer counts are measured within each selection, so a single week shows fewer '
                     'repeat buyers than the full period.')
    if 'share' in q.metrics and 'All' in set(table.band):
        notes.append('Share compares a band with all-hours orders, so the all-hours band is always 100%.')
    if 'revenue' in q.metrics or 'revenue_po' in q.metrics:
        notes.append('Platform revenue is 22% of GMV less discounts, plus delivery fees.')
    if kinds & {'min'}:
        notes.append('Promised time: 15 minutes at night, 10 minutes by day.')
    return Answer(True, headline, q, scope, table, notes, reading)


def order_of(q, key):
    """Position of each value of the first breakdown: the order in the question, otherwise the usual order."""
    values = q.values[key] or everything(key)
    return {v: i for i, v in enumerate(values)}
