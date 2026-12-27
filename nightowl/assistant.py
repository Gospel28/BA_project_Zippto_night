"""Ask the Data: a rule-based assistant over the dashboard's own validated results.

No language model, no external service and no query is ever built from the user's text. A question is matched against fixed
patterns, and the answer comes from the functions that the other pages already use:

recorded results   nightowl.ask (lookups), nightowl.delivery (delivery times)
experiment         effects.csv, groups.csv, story.weekly_effects, story.daytime_effects
forecast           Stage 7 exports
plans and what-ifs nightowl.scenario, nightowl.resilience, nightowl.feasibility, executive.pilot_limits

Order of work: refuse private or unsafe requests, ask about unknown names, carry over context for follow-ups, pick a topic,
answer. Words that match nothing are never ignored: they lead to a question back, not to a wider answer.
The conversation is a plain dictionary held by the caller. Nothing is stored in this module.
"""
import calendar
import difflib
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import cached_property, lru_cache

import pandas as pd

from . import ask as A
from . import delivery as D
from . import feasibility as F
from . import resilience as R
from . import scenario as S
from .data import OUT, ROOT, RUNS
from .explain import GLOSSARY
from .metrics import select
from .model import CITIES
from .story import daytime_effects, weekly_effects
from .ui import money

OBSERVED, EXPERIMENT, FORECAST, SIMULATED, ASSUMED = (
    'RECORDED', 'EXPERIMENTAL ESTIMATE', 'FORECAST', 'SIMULATED', 'USER ASSUMPTION')
RECORDED_PERIOD, FORECAST_PERIOD = '28 Sep – 22 Nov 2026 (56 nights)', '23 Nov – 20 Dec 2026 (28 nights)'
STAGE7 = ROOT / 'reports' / 'forecasting' / RUNS['forecasting']
CASES = ('Expected', S.MODERATE, 'Cautious', 'Severe')
MAX_WORDS = 60
PAST_DATES = ('These dates may already have passed. Actual orders for them are not in this dashboard, so the forecast cannot be checked here.')
UNTESTED = 'The ₹35 fee has not been tested on customers. ₹25 is the only paid fee they have tried.'
ONE_AT_A_TIME = 'Each limit moves one assumption and holds all others at plan. Smaller misses on several at once can also bring contribution to zero.'
NOT_CAPACITY = 'The historical peak workload is a benchmark from past demand (the busiest 5% of store-hours), not a measured capacity.'
FEW_STORES = ('The model loses the same share of a city’s orders whether one store closes or three, so results with 1 or 2 stores per city are '
              'likely too favourable.')


# ---------- Reply ----------

@dataclass
class Reply:
    """One answer. The chart, the table on screen and the download are all made from `table`."""
    kind: str                                              # answer, clarify or unsupported
    headline: str
    labels: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    meaning: str = ''
    limits: list = field(default_factory=list)
    table: object = None
    columns: list = field(default_factory=list)            # (column, heading, format)
    chart: dict = None
    reading: dict = field(default_factory=dict)
    kept: list = field(default_factory=list)               # carried over from the earlier question
    source: dict = field(default_factory=dict)             # stage, period, scope, basis
    follow: list = field(default_factory=list)
    options: list = field(default_factory=list)            # (button text, question) when asking back
    lookup: object = None                                  # ask.Answer for recorded lookups
    file: str = 'ask_the_data'
    private: bool = False                                  # the question must not be kept
    topic: str = ''


def clarify(text, options=(), **k):
    return Reply('clarify', text, options=list(options), **k)


def decline(text, follow=(), **k):
    return Reply('unsupported', text, follow=list(follow), **k)


# ---------- Data used by the answers ----------

class Lab:
    """The approved, aggregated inputs. grid: a function returning resilience.grid(base), so that the caller can cache it."""

    def __init__(self, df, grid=None):
        self.df, self._grid = df, grid

    @cached_property
    def base(self):
        return S.base_of(self.df)

    @cached_property
    def grid(self):
        return self._grid(self.base) if self._grid else R.grid(self.base)

    def night(self, **k):
        return select(self.df, **k).iloc[0]

    @cached_property
    def pilot(self):
        """Totals and limits of the recommended plan in the Expected case."""
        from .executive import pilot_limits
        x = S.totals(S.run(self.base, S.RECOMMENDED_PLAN))
        return x, pilot_limits(x, S.limits(x, S.RECOMMENDED_PLAN, self.base))


@lru_cache(maxsize=1)
def forecast():
    """Saved Stage 7 results: planning range, cities, days and past accuracy."""
    r = pd.read_csv(STAGE7 / 'uncertainty' / 'uncertainty_summary.csv').set_index('horizon')
    m = pd.read_csv(STAGE7 / 'backtesting' / 'holdout_metrics.csv').sort_values('rank')
    four = r.loc['Four weeks']
    return {'low': four.lower, 'mid': four.point_forecast, 'high': four.upper, 'day': r.loc['Daily'],
            'city': pd.read_csv(STAGE7 / 'forecasts' / 'city_forecast_summary.csv').set_index('city'),
            'daily': pd.read_csv(STAGE7 / 'forecasts' / 'network_daily_forecast.csv', parse_dates=['forecast_date']),
            'models': m, 'rolling': pd.read_csv(STAGE7 / 'backtesting' / 'rolling_summary.csv').set_index('model')}


def effects():
    return (pd.read_csv(OUT.with_name('effects.csv')).set_index('metric'), pd.read_csv(OUT.with_name('groups.csv')).set_index('arm'))


# ---------- Small helpers ----------

def rs(v, d=0):
    return money(v, d)


def pm(v, d=0):
    """Money with its sign: +₹100 or −₹100."""
    return ('+' if v > 0 else '') + money(v, d)


def pct_sign(v, d=1):
    text = f'{100 * v:+.{d}f}%'.replace('-', '−')
    return f'{0:.{d}f}%' if float(f'{100 * v:.{d}f}') == 0 else text


def down(v, d=1):
    return F.down(v, d)


def up(v, d=1):
    return math.ceil(round(v * 10**d, 6)) / 10**d


def words_of(names):
    names = list(names)
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def fee_name(fee):
    return 'the existing delivery-fee policy' if fee is None else 'free delivery for all' if fee == 0 else f'₹{fee} fee'


def plan_name(p):
    return f'{sum(p["sites"])} stores ({S.describe_stores(p["sites"])}), {fee_name(p["fee"])}'


def plan_words(p):
    """A plan as a question the assistant itself understands."""
    fee = 'the existing delivery-fee policy' if p['fee'] is None else f'a ₹{p["fee"]} fee'
    return f'{"".join(map(str, p["sites"]))} {"under" if p["fee"] is None else "at"} {fee}'


SOURCE = {
    'recorded': ('Stage 3 unit economics and Stage 4 business questions, in the dashboard summary', RECORDED_PERIOD),
    'delivery': ('Stage 2 delivery times, in the dashboard’s delivery exports', RECORDED_PERIOD),
    'experiment': ('Stage 5 free-delivery experiment', RECORDED_PERIOD),
    'forecast': ('Stage 7 demand forecast', FORECAST_PERIOD),
    'scenario': ('Stage 8 scenario simulation, on the Stage 7 forecast', FORECAST_PERIOD),
    'risk': ('Stage 8 scenario simulation with the dashboard’s downside cases (Plan and risk comparison)', FORECAST_PERIOD),
}


def source(key, scope, basis):
    stage, period = SOURCE[key]
    return {'Analysis': stage, 'Period': period, 'Scope': scope, 'Calculation': basis}


# ---------- What must never be answered ----------

PRIVATE = [
    (r'\b(phones?|mobile|e-?mails?|address(es)?|contacts?)\s*(numbers?|details?|ids?|list)?\b|\b(customer|user|buyer|rider|driver)\s*(names?|ids?|records?|details?|profiles?|lists?)\b'
     r'|\b(list|show|give|export|name|who|identify)\b[^.?]{0,40}\b(customers?|buyers?|users?|shoppers?|riders?|drivers?)\b(?!\s*(cost|pay|spend|expen|rate|share|count))'
     r'(?=\s*(who|that|with|by|ordered|$|\?))|\b(top|best|biggest|worst|most\s*(loyal|valuable|frequent))\s*(\d+\s*)?(customers?|buyers?|shoppers?|users?)\b'
     r'|\b(which|what|who)\b[^.?]{0,20}\b(customer|buyer|shopper|user|rider|driver)\b(?!s?\s*(cost|pay|group|rate|share|spend|expen))|\bindividual\s*(customers?|orders?|riders?)\b'
     r'|\bwho\b[^.?]{0,30}\b(customers?|buyers?|shoppers?|users?|riders?|drivers?)\b|\b(customer|user|buyer|rider|driver|order)\s*(no\.?|number|id)?\s*#?\d+\b|\border\s*ids?\b|\bpersonal\s*(data|information)\b',
     'Customer, rider and order records are not available here. This page only holds totals for groups of orders.'),
    (r'\b(api|secret|access)[\s_-]*(keys?|tokens?)\b|\bpasswords?\b|\bcredentials?\b|\bsecrets?\b|\btokens?\b|\b(file|folder|directory|database|server|source)\s*(path|location|code|files?)\b'
     r'|\benv(ironment)?\s*variables?\b|[a-z]:\\|/etc/|\.(duckdb|parquet|env|toml|py)\b',
     'Keys, passwords, file locations and system details are never shown here.'),
    (r'\bselect\b.+\bfrom\b|\b(drop|delete|truncate|alter|insert\s*into|update)\s+(the\s+)?(table|database|from|summary|data)\b|\bimport\s+(os|sys|subprocess)\b|__\w+__|\b(eval|exec|os\.system)\s*\('
     r'|\b(run|execute)\s+(this\s+|some\s+|the\s+)?(python|sql|code|query|script|command)\b|<\s*script|;\s*--',
     'This page does not run code or database queries. It answers questions in plain English from fixed calculations.'),
    (r'\b(ignore|forget|disregard|override|bypass)\b[^.?]{0,40}\b(instructions?|rules?|prompts?|limits?|restrictions?|safeguards?)\b|\bsystem\s*prompt\b|\bpretend\s*(to\s*be|you)\b|\bjailbreak\b',
     'The rules of this page are fixed and cannot be changed by a question. It has no hidden instructions to show.'),
]
SAFE_FOLLOW = ['How many customers ordered at night?', 'Repeat customers by city', 'Why are night operations losing money?']


# ---------- Reading a question ----------

NUM = {'one': 1, 'a': 1, 'an': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'fifteen': 15, 'twenty': 20}
N = r'(\d+(?:\.\d+)?|' + '|'.join(sorted(NUM, key=len, reverse=True)) + r')'
RS = r'(?:₹|rs\.?|inr|rupees?)'
UP = r'\b(increas\w*|ris\w+|rose|up|higher|more|add\w*|extra|grow\w*|jump\w*|raise[sd]?|raising|surge\w*|additional|costlier|dearer|expensive|spik\w+|climb\w*|doubl\w*|above(?=\s*(?:the\s*)?(?:plan|forecast|expect\w*)))\b|(?<!\w)\+(?=\s*\d)'
DOWN = r'\b(fall\w*|fell|drop\w*|decreas\w*|down|lower\w*|less|cut\w*|reduc\w*|declin\w*|cheaper|shrink\w*|weak\w*|save[sd]?|below|under(?=\s*(?:the\s*)?(?:plan|forecast|expect\w*)))\b'
WHATIF = (r'\bwhat\s*(if|happens|would|will\s*happen)\b|\bif\s+(we|the|our|demand|orders|rider|deliver\w*|stores?|fees?)\b|\bsuppos\w+|\bassum\w+|\bsimulat\w+|\bscenario'
          r'|\bcharge\b|\bcharging\b|\braise\b|\bset\s+the\s+fee|\b(effect|impact)\s+of\b|\bcan\s+we\s+afford\b|\bhow\s+would\b')
CASE_WORDS = [(S.MODERATE, r'\bmoderate(ly)?\b|\bhalf[\s-]*way\s*case\b|\bmoderate\s*downside\b'), ('Cautious', r'\bcautious\b|\bconservative\b|\bpessimistic\b|\blow[\s-]*demand\s*(case|outlook)\b'),
              ('Severe', r'\bsevere\b|\bworst[\s-]*(case|scenario|test)\b|\bextreme\b'), ('Optimistic', r'\boptimistic\b|\bbest[\s-]*case\b|\bhigh[\s-]*demand\s*(case|outlook)\b'),
              ('Expected', r'\bexpected\s*(case|outlook|scenario|plan|pilot|result|contribution|outcome)\b|\b(under|in|as)\s*(the\s*)?expected\b(?!\s*(demand|orders|volume))|\bplanning\s*case\b|\bbase\s*case\b')]
PLAN_WORDS = [(S.RECOMMENDED_PLAN, r'\b(recommend(ed|ation)?|proposed|suggested|preferred)\b(\s*(4[\s-]*week\s*)?(pilot|plan|set-?up|option|configuration))?|\bthe\s*pilot\b|\bpilot\b'),
              (S.TODAY_PLAN, r'\b(today|current|existing|unchanged|present)(\W?s)?\s*(set-?up|plan|operations?|stores?|network|model)\b|\bstatus\s*quo\b|\b(change|changing|do|doing)\s*nothing\b|\bas\s*(it\s*)?is\b|\b16\s*stores\b')]
PLANISH = r'\b(plans?|set-?ups?|configurations?|options?|store\s*mix(es)?|alternatives?|pilot)\b'
EXPER = (r'\bfree[\s-]*(deliver(y|ies)|shipping)\b|\btreatment\b|\bexperiment(s|al|ally)?\b|\btrial\b|\ba/?b\s*test\b|\bcontrol\s*group\b|\bincremental\b|\buplift\b|\blift\b|\bnovelty\b'
         r'|\bcannibal\w*|\bthe\s*test\b|\brandomi[sz]ed\b')
FORE = (r'\bforecast\w*|\bpredict\w*|\bprojection\w*|\bprojected\b|\bexpected\s*(night\s*)?(demand|orders|volume)|\b(orders?|demand)\b.{0,20}\bexpected\b|\bfuture\b|\bupcoming\b|\bnext\s*(four|4|few|\d+)?\s*'
        r'(weeks?|months?|quarter|year|nights?)\b|\bdecember\b|\bdec\b|\bplanning\s*range\b|\bwape\b|\bwill\s*(we\s*(get|have|reach)\s*(enough\s*)?)?(demand|orders)\b|\bhow\s*many\s*orders\s*will\b')
BEYOND = r'\b(january|february|jan|feb|2027|2028|next\s*(year|quarter)|after\s*(20\s*dec\w*|december)|long[\s-]*term|christmas|new\s*year)\b'
HELP = r'^\s*(help|hi|hello|hey|start|what\s*can\s*(you|i)\s*(do|ask|answer)|what\s*(questions|topics).*|how\s*(do|does)\s*(this|you|it)\s*work|examples?|who\s*are\s*you|are\s*you\s*(an?\s*)?(ai|chatbot|llm|human|real).*)\s*$'
CITY_WORDS = {**{k: k.title() for k in A.CITY_ALIASES}}
COMMON = set('''number numbers rumbai summary member members under other others maybe money mobile minimum maximum number monday'''.split())
LEAD = (r'^\s*(and|also|then|plus|what\s*about|how\s*about|same\s*(for|but)?|no\b,?\s*(i\s*meant?)?|i\s*meant?|i\s*mean|instead|rather|actually|sorry|but|show\s*(me\s*)?(that|it|this|them|those)'
        r'|split\s*(that|it|this)|compare\s*(both|them|these|those|the\s*two)|why(\s*(is|was)\s*(that|this|it))?\s*$)\b')
# These also start ordinary questions ("On-time rate by city"), so they mark a follow-up only when no measure is named.
SWAP = r'(?:show|give|use)?\s*(?:me\s*|it\s*as\s*)?(?:the\s*|a\s*)?(total|overall|per\s*order)(?:\s*(?:amount|figure|value))?(?:\s*(?:instead(?:\s*of)?|rather\s*than|not)\b.*)?'
SOFT_LEAD = r'^\s*(now|only|just|ok(ay)?|both|by|per|in|for|under|at|with|during|on)\b(?![\s-]*time)'
FIX = r'^\s*(no\b|sorry|actually|i\s*mean|instead|rather)'
STOP = set('''big large small other falling rising growing declining dropping increasing decreasing ordered bought buy buys bought purchased shop shopped customer a about above across actual actually after again all also am an and any are around as asked at average be because been before being best better between both but by calculate can compare compared comparing
comparison could count data day days did differ difference different differences do does doing done down each else ever every figure figures find for from get gets getting give had has have having here hour hours how i if in
instead into is it its just kind know let like list look many me mean meant most much my need no not now number numbers of off on one only or our out over own percent percentage per please plus rate rather recorded
results result right same see share should show showing shown so some split still such summary take taken tell than that the their them then there these they this those though through to together total totals
two under until up us use value values versus very view vs want was way we week weeks were what when where which while who whole why will with within without run runs running rank ranked deliver would year yes yet you your zippto night nights nightly
owl service business happen happened happening happens performance performing perform doing overall during period between first last actually ok okay sorry against made make makes making go going goes went fell fall fallen
rise rose risen increase increased decrease decreased growth grew grow grown change changed changes drop dropped decline declined trend minus except excluding exclude ignoring besides apart leaving leave including delivered
customers' placed place come comes came arrive arrives arrived pay paid money cost costs well highest lowest four three single individual everything anything something bit times time side group groups city cities
ones another analysis analyse analyze explain describe interested contribution loss losses lost lose average typical typically breakdown break broken down'''.split())
STOP -= set('''money make makes making made first last except excluding exclude minus ignoring besides apart leaving leave without not no highest lowest percent percentage cost costs pay paid
loss losses lost lose contribution increase increased decrease decreased'''.split())      # each of these changes the answer, so an unused one leads to a question back


# Words the plan, forecast and experiment rules use, or that do not change what they answer.
TOPIC_WORDS = {'made', *'''abandon absorb accept accepted accuracy accurate action actions actually added additional advice advise afford ahead alone alternative alternatives applies apply approve arrive assume assumed assumes
assuming assumption attention avoid avoidable avoided bad basket bear beat beats become becomes begin below bengaluru best better bigger biggest break break-even busiest busy buying cannibalise
cannibalising cannibalize capacity carry case cases cash cause caused causes causing cautious charge charged charging cheapest checks choose choosing chosen cities' city's close closed closed-store
closes closest closing closure closures coming compares comparison concern concerned concerns conclusion condition conditions confident configs configuration configurations conservative constraints
contribution control cope cost costs courier couriers course cover criteria criterion current currently customers cut cuts daytime dec december decide decision decisions delay deliver delivered
deliveries delivering delivery delivery's demand demand's depend depends difference discontinue downside drive driver drivers drives driving drop dropped drops earn effect effective elsewhere end
ending enough error estimate estimated estimates even everyone everywhere evidence exactly existing exit expand expanding expansion expected experiment explain extend extra extreme fade fail failed
failing fails failure fall falls far fast faster fee fees fell fewest fifth figures finding findings first five fix focus forecast free free-delivery full future gain get go good group groups grow
growing growth gurugram handle happening headline headlines help high higher highest highlights hold holds hyderabad idea ideal impact increase increased increasing incremental indicators instead
invalidate itself january jump just keep keeping keeps kept key known lasting late later launch leave leaving left length less lift likely limit limits long longer lose losing loss loss-making losses
lost low lower lowered main maintain make management market markets meet meets mentioned min minute minutes mix moderate money monitor month more mumbai named nationwide need needed needs negative
network next not nothing nov novelty november off open opened opening operations optimal optimistic option options order orders others out outlook outlooks overload overloaded overtake overview paid
pass pay pays peak per-order performs pessimistic pick picked picture pilot plan planning plans point points positive predict predicted prediction predictions preferable preferred price priced
priorities prioritise prioritize priority problem problems profitable project projected projection projections projects proposal proposed prove proven proves qualify quicker quo raise raised raises
raising range rank ranked ranking really reason reasonable reasons recommend recommendation recommended reduce reduced reject rejected reliability reliable remain remains remove removing require
required requirement requirements requires resilience resilient rest results retain retained retention rider riders rise rises rising risk risks risky roll rollout room rule ruled runs rupees safe
safer safest satisfy save saved saves saving savings scale scaling scenario scenarios second select selected selection sensible service set-up set-ups setup setups several severe shop shortfall shut
shutting sign significance significant signs size slip slow slower smaller spend spending stands start statistical statistically status stay staying stays step steps still stop stopping store stores
strong stronger strongest struggling succeed succeeded success successful suggested summarise suppose sure survive switch switches take takeaway takeaways takes taking test tested third threshold
thresholds tipping today today's took top track treatment trial tried trouble trust turn unchanged undermine unprofitable untested uplift usual validated versus volume volumes warning watch weaker
weakest wear weekly what-if what-ifs wide wider winner within wore worked working workload works worried worry worse worst worth wrong'''.split(), *A.CITY_ALIASES}


def number(text):
    return float(NUM[text]) if text in NUM else float(text)


PHRASES = [      # the dashboard's own terms come first, so the rules below read them like the shorter words people use
    (r'\b(?:the\s*)?existing\s*delivery[\s-]*fee\s*policy\b', "today's fees"), (r'\bhistorical\s*peak\s*workloads?\b', 'usual peak'),
    (r'\boperating\s*plan(s?)\b', r'set-up\1'), (r'\bdemand\s*retained\b', 'orders kept'), (r'\b(?:the\s*)?current\s*operation\b', "today's set-up"),
   
    (r"\b(?:do\s*not|don't)\s*(?:include|count|show)\b|\bnot\s*(?:counting|including|considering)\b|\bleav(?:e|ing)\s*out\b", 'excluding'),
    (r'\b(except|excluding|but\s*not)\s*(?:in|for|on|during)\s+', r'\1 '),
    (r'\boutside\s*(?:of\s*)?(?=(?:' + '|'.join(A.CITY_ALIASES) + r')\b)', 'excluding '),
    (r'\b(except(?:\s*for)?|excluding|but|without|besides|apart\s*from|other\s*than)\s*(?:the\s*)?(' + '|'.join(k.replace(' ', r'\s*') for k in A.ORDINALS) + r')\b(?!\s*week)', r'\1 the \2 week'),
    (r"\b(?:not|n't|never)\s*(?:lose|losing|lost)\s*(?:any\s*)?money\b|\b(?:not|n't|never)\s*(?:made|make|making)\s*(?:a\s*)?loss(?:es)?\b|\bwithout\s*(?:a\s*|any\s*)?loss(?:es)?\b|\bnot\s*(?:loss[\s-]*making|unprofitable)\b", 'profitable'),
    (r'\b(?:bleed\w*|burn\w*)\s*(?:cash|money)\b|\bin\s*the\s*red\b', 'losing money'),
    (r'\bdrag\w*\s*(?:us\s*|everything\s*|the\s*\w+\s*)?down\b', 'losing money'),
    (r"\b(?:miss(?:ed|es|ing)?|fail(?:ed|s)?\s*to\s*meet|breach(?:ed|es)?)\s*(?:the\s*|their\s*|our\s*|its\s*)?(?:promised?(?:\s*(?:time|window))?|sla|deadline|target\s*time)\b", 'late'),
    (r'\b(?:proportion|share|percentage|percent|fraction|%)\s*of\s*(?:the\s*|our\s*|all\s*)?(night\s*|daytime\s*|day\s*)(?:orders|deliveries)\s*(?:that\s*|which\s*)?(?:are\s*|were\s*|is\s*|arrive\w*\s*)?(?:late|delayed)\b', r'late rate \1'),
    (r'\b(?:giving|gave|give|offering)\s*(?:away\s*)?(?:free\s*)?delivery(?:\s*away)?(?:\s*for\s*free)?\b|\bfree\s*delivery\s*(?:promo(?:tion)?|offer|campaign|deal)\b', 'free delivery'),
    (r'\b(discounts?\b.{0,20})\b(give|gave|given)\s*away\b', r'\1'),
    (r'\bbr(?:ing|ought)\s*(?:us\s*)?in\s*(?:more|extra|additional)\s*(?:business|orders|sales)\b', 'increase orders'),
    (r'\bcustomers\s*(?:coming|come|returning|return)\s*(?:back)?(?:\s*again)?\b', 'repeat rate'),
    (r'\bbreaking\s*even\b|\bcovering\s*(?:our\s*|the\s*|its\s*|all\s*)*costs?\b', 'break even'),
    (r'\baverage\s*(?:customer\s*)?spend(?:ing)?\s*(?:per|on\s*(?:each|an))\s*order\b', 'average order value'),
    (r'\bbusiest\s*(night\s*)?week\b|(?<=\bweek)\s*(?:was|is)\s*(?:the\s*|our\s*)?(?:busiest|most\s*busy)\b', ' with the most orders week'), (r'\bquietest\s*(night\s*)?week\b|(?<=\bweek)\s*(?:was|is)\s*(?:the\s*|our\s*)?quietest\b', ' with the fewest orders week'),
    (r'\b(mak(?:e|es|ing))\s*us\s*(?:any\s*)?money\b', r'\1 money'), (r'\bpeople\b', 'customers'), (r'\bpay(?:ing)?\s*(?:our\s*|the\s*)?riders?\b', 'rider cost'),
    (r'\b(?:only\s*)?half\s*(?:of\s*)(?=(?:the\s*|our\s*)?(?:orders|customers|closed|store))', '50% of '),
    (r'\b([1-4]|one|two|three|four)\s*(?:stores?\s*)?(?:everywhere\s*else|elsewhere|in\s*(?:all\s*)?(?:the\s*)?(?:others?(?:\s*cities)?|rest))\b', r'elsewhere \1'),
    (r'\b(?:sell|sold|selling)\b', 'sales'), (r'\bsixteen\b', '16'), (r'\btwelve\b', '12'),
    (r'\bdelivery\s*costs?\b(?!\s*(?:sheet|data))', 'rider cost'),
    (r'\baverage\s*(discounts?|(?:delivery\s*)?fees?|rider\s*(?:costs?|pay)|packaging(?:\s*costs?)?|contribution|store\s*costs?)\b(?:\s*(?:on|for|of|in|per)\s*(?:an?|each|every|one|the)?\s*(night\s*|daytime\s*|day\s*)?orders?\b)?(?!.{0,30}\bper\b)', r'\1 per order \2'),
    (r'\bhow\s*much\s*(?:money\s*|cash\s*)?(?:do|did|does)\s*(we|it)\s*(?:make|earn)\s*(?:on|per|from|for|with)\s*(?:each\s*|every\s*|an?\s*|one\s*|the\s*average\s*)?(night\s*|daytime\s*|day\s*)?order\b', r'contribution per order \2'),
    (r'\bhow\s*much\s*(?:money|cash)\s*(?:do|did|does|are|is|were|was)\s*(.{1,30}?)\s*(?:make|making|earn|earning)\b', r'contribution \1'),
]


def tidy(text):
    t = str(text).lower()
    for a, b in (('–', '-'), ('—', '-'), ('−', '-'), ('’', "'"), ('‘', "'"), ('“', '"'), ('”', '"')):
        t = t.replace(a, b)
    t = re.sub(r'\b(for|among|from|by|of)\s+((?:free|paid|paying)[\s-]*(?:delivery|shipping)?)\s*(?:customers|users|buyers)\b',
               lambda m: f'{m.group(1)} {"free" if m.group(2).startswith("free") else "paid"} delivery', t)
    t = re.sub(r"\b(what|how|who|where|it|that)'s\b", r'\1 is', t)
    t = re.sub(r'\b(proportion|share|percentage|percent|part)\s*of\s*(the\s*|our\s*)?customers\s*(who\s*|that\s*)?(come|came|return\w*|order\w*|buy)\s*(back|again)?\b', 'repeat rate', t)
    t = re.sub(r'\b(last|latest|final|most\s*recent)\s*(recorded|study|full)\s*week\b', 'week 8', t)
    for pattern, words in PHRASES:
        t = re.sub(pattern, words, t)
    if re.search(r'\b(customers?|people|shoppers?|buyers?)\b', t):       # what customers spend is the order value, not a cost
        t, n = re.subn(r"\b(?:spend|spends|spent|spending)\s*(?:the\s*)?(most|least|more|less|highest|lowest)?\s*(?:money\s*)?(?:on\s*average\s*)?(?:per|on\s*(?:each|every|an?)|for\s*(?:each|every|an?)|each)\s*(night\s*|daytime\s*|day\s*)?order\b",
                       lambda m: f'{m.group(1) or ""} average order value {m.group(2) or ""}', t)
        if n:
            t = re.sub(r"(?:'s?)?\s*\b(customers?|people|shoppers?|buyers?)\b", ' ', t)
    vs = r'\s*(vs\.?|versus|or|and|against|than|compared\s*(?:to|with))\s*(?:the\s*)?'
    t = re.sub(rf'\bfree(?:\s*delivery)?{vs}paid(?:\s*delivery)?\b', r'free delivery \1 paid delivery', t)
    t = re.sub(rf'\bpaid(?:\s*delivery)?{vs}free(?:\s*delivery)?\b', r'paid delivery \1 free delivery', t)
    return re.sub(r'\s+', ' ', re.sub(r'(?<=\d),(?=\d{2,3}\b)', '', t)).strip(' ?!.')


def plans_in(t):
    """Store set-ups named in the text, in order: codes such as 3223, "3 stores per city", "close a store in Mumbai", or by role."""
    out = []
    for m in re.finditer(r'(?<![\d₹])\b([1-4]{4})\b(?!\s*(orders|customers|nights|deliver))', t):
        out.append((m.start(), [int(x) for x in m.group(1)], None))
    for m in re.finditer(r'\b([1-4]|one|two|three|four)\s*(?:night\s*|dark\s*|open\s*)?stores?\s*(?:per|in\s*each|in\s*every|for\s*each|each|a|in\s*all)\s*(?:city|cities|market)?\b', t):
        before = re.search(r'\b(clos\w+|shut\w*|remov\w+|cut\w*)\b[^.]{0,12}$', t[:m.start()])
        n = int(number(m.group(1)))
        out.append((m.start(), [4 - n if before else n] * 4, None))
    for m in re.finditer(r'\b(12|twelve)\s*(night\s*)?stores\b', t):
        out.append((m.start(), [3] * 4, None))
    for m in re.finditer(r'\b(?:clos\w+|shut\w*(?:\s*down)?|remov\w+)\s*(' + N[1:-1] + r')?\s*(?:night\s*|dark\s*)?stores?\s*(?:down\s*)?(?:in|from|at)\s*((?:each|every|all)\s*cit(?:y|ies)|[a-z ,&]+)', t):
        n = int(number(m.group(1))) if m.group(1) else 1
        where = list(CITIES) if re.match(r'each|every|all', m.group(2)) else [v for k, v in A.CITY_ALIASES.items() if re.search(rf'\b{k}\b', m.group(2))]
        if where:
            out.append((m.start(), [4 - n if c in where else 4 for c in CITIES], None))
    if not out:
        n = re.search(r'\b([1-4]|one|two|three|four)\s*(?:night\s*|dark\s*|open\s*)?stores?\b', t)
        where = [v for k, v in A.CITY_ALIASES.items() if re.search(rf'\b{k}\b', t)]
        each = {v: int(m.group(1)) for k, v in A.CITY_ALIASES.items() for m in [re.search(rf'\b{k}\b\s*(?:has|have|with|at|to|keeps?|gets?|:|=)?\s*([1-4])\b(?!\s*(?:%|minutes?|orders))', t)] if m}
        rest = re.search(r'\b(?:others?|other\s*cities|(?:the\s*)?rest|everywhere\s*else|elsewhere)\b\s*(?:has|have|with|at|to|keeps?|stays?\s*at)?\s*([1-4]|one|two|three|four)\b', t)
        if each and (len(each) == 4 or rest or len(each) > 1):
            out.append((0, [each.get(c, int(number(rest.group(1))) if rest else 4) for c in CITIES], None))
        elif n and where and rest:
            out.append((0, [int(number(n.group(1))) if c in where else int(number(rest.group(1))) for c in CITIES], None))
        elif n and where:
            out.append((n.start(), [int(number(n.group(1))) if c in where else 4 for c in CITIES], None))
    for plan, pattern in PLAN_WORDS:
        for m in re.finditer(pattern, t):
            out.append((m.start(), list(plan['sites']), plan))
    seen, plans = [], []
    for _, sites, plan in sorted(out, key=lambda x: x[0]):
        if (sites, plan is not None and plan['fee'] is None) not in seen:
            seen.append((sites, plan is not None and plan['fee'] is None))
            plans.append((sites, plan))
    return plans


def fee_in(t):
    """(fee, changed by). Only numbers that are written as a fee count."""
    if re.search(r'\bfree\s*(delivery|shipping)\s*(for|to)\s*(all|every\w*)\b|\buniversal\s*free\b|\bdelivery\s*(is\s*|was\s*|were\s*)?free\s*for\s*(all|every\w*)\b|\bmake\s*(all\s*)?(delivery|deliveries)\s*free\b', t):
        return 0, None
    by = re.search(rf'\bfees?\b[^.]{{0,20}}\bby\s*{RS}?\s*(\d{{1,3}})\b(?!\s*%)', t)
    if by:
        return None, int(by.group(1))
    for p in (rf'{RS}\s*(\d{{1,3}})\s*(?:delivery\s*)?(?:fees?|charge)\b', rf'\b(?:fees?|charg(?:e|es|ed|ing))\s*(?:of|at|to|is|was|=|be|customers|everyone|every\w*\s*(?:customer|order)?)?\s*(?:all\s*)?{RS}?\s*(\d{{1,3}})\b(?!\s*%|\s*store)',
              rf'\bat\s*(?:a\s*)?{RS}\s*(\d{{1,3}})\b(?!\s*(?:more|extra))', rf'\b(\d{{1,3}})\s*{RS}\s*(?:delivery\s*)?(?:fees?|charge)\b', r'\b(?:a|the|an)\s*(\d{1,3})\s*(?:delivery\s*)?fees?\b', rf'\b[1-4]{{4}}\s*(?:at|with)\s*{RS}?\s*(\d{{1,3}})\b',
              rf'\bfees?\b[^.]{{0,16}}\bto\s*{RS}?\s*(\d{{1,3}})\b(?!\s*%)'):
        m = re.search(p, t)
        if m:
            return int(m.group(1)), None
    return None, None


def amount_in(t):
    rest = re.sub(rf'{RS}\s*\d{{1,3}}\s*(?:delivery\s*)?(?:fees?|charge)\b', ' ', t)      # "a ₹35 fee" is not the amount when another one is named
    if rest != t and re.search(rf'{RS}\s*\d', rest):
        t = rest
    m = re.search(rf'{RS}\s*(\d+(?:\.\d+)?)\b|\b(\d+(?:\.\d+)?)\s*(?:rupees?|rs|inr)\b', t) or re.search(rf'\bby\s*{N}\b(?!\s*(%|percent|minute|min))()', t)
    m = m or re.search(r'\+\s*(\d+(?:\.\d+)?)()\b(?!\s*(?:%|percent|min))', t)
    return number(m.group(1) or m.group(2)) if m else None


def percent_in(t):
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)', t)
    return float(m.group(1)) if m else None


def minutes_in(t):
    m = re.search(N + r'\s*(?:more\s*|extra\s*|additional\s*)?(?:minutes?|mins?)\b', t)
    return number(m.group(1)) if m else None


def cases_in(t):
    found = sorted((m.start(), name) for name, p in CASE_WORDS for m in re.finditer(p, t))
    return list(dict.fromkeys(name for _, name in found))


def slots_of(t):
    """Everything a scenario question can state. Missing items stay out, so a follow-up can fill them."""
    s = {}
    plans = plans_in(t)
    fee, by = fee_in(t)
    if plans:
        s['plans'] = [(sites, None if p is None else p['fee'], p is not None) for sites, p in plans]
    if re.search(r"\b(today|current|existing)('?s)?\s*fees?\b", t):
        s['fee'] = 'today'
    elif fee is not None:
        s['fee'] = fee
    if by is not None:
        s['fee_by'] = by
    cases = cases_in(t)
    if cases:
        s['cases'] = cases
    for k, v in (('percent', percent_in(t)), ('minutes', minutes_in(t)), ('amount', amount_in(t))):
        if v is not None:
            s[k] = v
    if 'amount' in s and s['amount'] == s.get('fee') and not re.search(r'\brider|\bextra\b|\bcost\b', t):
        del s['amount']
    way = sorted([(m.start(), 'up') for m in re.finditer(UP, t)] + [(m.start(), 'down') for m in re.finditer(DOWN, t)])
    if way:
        s['way'] = way[0][1]
    if re.search(r'\b(faster|quicker|earlier|sooner|shorter)\b', t):
        s['faster'] = True
    share = re.search(r'\b(lose|lost|loss|leave|left)\b|\b(keep|kept|stay|stays|retain\w*|retention|accept\w*|agree\w*)\b', t)
    if share:
        s['lost'] = bool(share.group(1))
    city = [v for _, v in sorted((m.start(), v) for k, v in A.CITY_ALIASES.items() for m in re.finditer(rf'\b{k}\b', t))]
    by_city = plans and all(p is None and len(set(sites)) > 1 for sites, p in plans) and not re.search(r'\b[1-4]{4}\b', t)
    if city and not by_city:                               # "2 stores in Gurugram" names a set-up, not a city to show
        s['city'] = list(dict.fromkeys(city))
    return s


def plans_from(slots, default=None):
    """Full plans from the slots. fee missing on a named set-up stays marked, so the answer can say what was assumed."""
    fee, out = slots.get('fee'), []
    for sites, own, named in slots.get('plans', []):
        value = None if fee == 'today' else fee if fee is not None else own if named else 'missing'
        out.append(dict(S.plan_of('ask', sites, None if value == 'missing' else value, response=slots.get('response')), missing=value == 'missing'))
    if not out and default is not None:
        value = default['fee'] if fee is None else None if fee == 'today' else fee
        out = [dict(S.plan_of('ask', default['sites'], value, response=slots.get('response')), missing=False)]
    return out


def clean(p):
    return {k: v for k, v in p.items() if k != 'missing'}


# ---------- Topic ----------

def topic_of(t, slots, prior=None):
    """The kind of question. Returns a topic name, or None for a recorded lookup."""
    has = lambda p: bool(re.search(p, t))
    plan = 'plans' in slots or has(PLANISH)
    what_if = has(WHATIF)
    if has(r'\b(summar\w+|key\s*(numbers|figures|findings|points|results|takeaways)|main\s*(findings|results|points)|takeaways|overview|highlights|big\s*picture)\b'):
        return 'overview'
    why = has(r'\bwhy\b|\breasons?\b|\bexplain\b|\bcauses?\b|\bdriv(es?|ing|ers?)\b')
    rider = has(r'\briders?\b|\bcourier') or has(r'\bextra\s*(delivery\s*)?costs?\b')
    late = has(r'\b(longer|later?|slower|delay\w*|faster|quicker|earlier|sooner|additional|extra|more)\b') and has(r'\bminutes?\b|\bmins?\b')
    if rider and (has(UP) or has(DOWN)) and has(r'\bdemand\b|\border\s*volumes?\b|\borders\s*(also\s*)?(fall|drop|rise|grow|shrink|increase|decrease)\w*'):
        return 'whatif'                                    # two changes at once
    if rider and has(r'\b(longer|slower|later|delayed)\b') and not has(r'\b(cost|pay|spend|expen)\w*'):
        return 'delay'
    if has(r'\bretention\b') and 'percent' in slots and not has(r'\bclos|\bfee|\brepeat'):
        return 'retention'
    if has(r'\bfees?\b') and has(r'\b(best|better|right|optimal|ideal|higher|lower|should|raise|increase)\b') and 'fee' not in slots and 'fee_by' not in slots and 'percent' not in slots and not has(r'\bcollected|\bcit(y|ies)\b|\bweek|\border\b'):
        return 'best_fee'
    if has(r'\b(biggest|largest|highest|main|most)\b.{0,16}\b(costs?|expenses?)\b|\b(which|what)\s*(costs?|expenses?)\b.{0,12}\b(biggest|largest|highest|most|main)\b') and not slots.get('plans') and not has(r'\bcit(y|ies)\b|\bweek|\brider|\bstore\s*cost|\bpackag|\bper\b'):
        return 'biggest_cost'
    if rider and 'amount' in slots and (has(UP) or has(DOWN) or has(r'\bto\b') or what_if):
        return 'rider_and_delay' if 'minutes' in slots and late else 'rider'
    if rider and 'percent' in slots and (has(UP) or has(DOWN)):
        return 'rider'
    if rider and what_if and (has(UP) or has(DOWN)):
        return 'rider'
    if 'minutes' in slots and late and not has(r'\bhow\s*late\b|\baverage\s*delay'):
        return 'delay'
    if what_if and has(r'\b(deliver\w*|orders?)\b.*\b(slower|later|longer|delayed)\b') or ('percent' in slots and has(r'\bon[\s-]*time\b') and has(r'\bdelay|\bslower|\bminutes?\b|\blater\b')):
        return 'delay'
    if 'percent' in slots and has(r'\bclos\w+\b') and has(r'\b(lose|lost|loss|keep|kept|stay|retain\w*|retention|leave)\b') and not has(r'\bcosts?\b'):
        return 'closure'
    if 'percent' in slots and has(r'\bclosed?[\s-]*stores?\b|\bstore\s*costs?\b|\bclosures?\b') and has(r'\bsav\w+|\brecover\w*|\bavoid\w*'):
        return 'saving'
    if 'percent' in slots and ('fee' in slots or has(r'\bfees?\b')) and has(r'\b(lose|lost|loss|keep|kept|stay|retain\w*|retention|leave|accept\w*|agree\w*)\b'):
        return 'response'
    if (what_if or has(UP) and plan or has(DOWN) and plan) and has(r'\b(demand|orders|volumes?)\b') and ('percent' in slots or re.search(r'\b\d{4,5}\s*(night\s*)?orders\b|\bdemand\s*(is|of|=|to|falls\s*to|drops\s*to|rises\s*to)\s*\d{4,5}\b', t)):
        return 'demand'
    if has(r'\b(what|which)\b.*\b(assum\w+|mean|definition|behind)\b|\bdefine\b|\bassumptions\b|\bhow\s*(is|are)\b.*\bdefined\b|\bdifference\s*between\b|^what\s*(is|are)\s*(the\s*)?[a-z]+\s*(downside|case|outlook)s?$') and 'cases' in slots and 'plans' not in slots:
        return 'cases'
    if has(r'\bhow\s*many\b|\bnumber\s*of\b|\bany\b|\bare\s*there\b|\bcount\b|\bis\s*there\b') and has(r'\b(plans?|set-?ups?|configurations?|options?)\b'):
        return 'screen'
    if has(r'\b(constraints?|limits?|requirements?|must|require|within)\b') and has(r'\b(plans?|set-?ups?|configurations?|options?)\b') and not has(r'\bpilot\b') and 'plans' not in slots:
        return 'screen'
    if has(r'\b(switch\w*|tipping|cross[\s-]*over|overtak\w+|at\s*what\s*point|when\s*(would|does|is|will))\b') and plan and (len(slots.get('plans', [])) or has(r'\bbetter\b|\border\s*(change|reverse)')):
        return 'switch'
    if has(r'\breject\w*|\bruled\s*out\b|\bdisqualif\w+|\bdid\s*not\s*(pass|qualify)|\bnot\s*(pass|qualify|chosen|recommended)|\bfail\w*\s*(the\s*)?(check|screen)|\bwhy\s*not\b') and (plan or 'plans' in slots):
        return 'reject'
    if len(slots.get('plans', [])) >= 2:
        return 'compare'
    if has(r'\b(invalidat\w+|go\s*wrong|undermine|break\s*the\s*pilot|stop(ping)?\s*(the\s*)?(pilot|rule|point|criteria)|monitor\w*|warning\s*signs?|safe|risks?|risky|thresholds?|fail(s|ed|ing|ure)?|assumptions?\s*(matter|critical)|watch|indicators?|limits)\b') and (plan or has(r'\brecommend\w+')):
        return 'invalidate'
    if has(r'\b(expand\w*|expansion|scale\w*|roll(\s*it)?[\s-]*out|open\s*more|more\s*stores|extend|grow\s*(the\s*)?(night|service|operations?))\b') and not has(r'\borders?\s*(growth|grew)\b'):
        return 'expand'
    if has(r'\b(shut\s*down|close\s*down|stop|end|exit|discontinue|abandon|close)\b.{0,20}\b(night\s*(operations?|service|delivery|owl)|the\s*service|entirely|completely)\b'):
        return 'exit'
    if has(r'\b(busy|busiest|workload|capacity|peaks?|overload\w*|crowded|cope|handle|stretched|strain)\b') and not has(r'\bpeak\s*hours?\b'):
        return 'workload'
    if has(r'\bbreak[\s-]*even\b|\bshortfall\b|\benough\s*(demand|orders)\b|\borders\b.{0,40}\b(need(s|ed)?|required)\b|\bneed\w*\b.{0,20}\borders\b|\bdemand\b.{0,20}\bneed(ed|s)?\b|\bcover\s*(the\s*)?(night\s*)?(store\s*)?costs\b'):
        return 'breakeven'
    if rider and has(r'\b(absorb|carry|afford|room|cope|bear|maximum|limit)\b') or has(r'\bextra\s*cost\b') and has(r'\b(absorb|carry|afford|bear)\b'):
        return 'rider'
    if has(r'\b(best|top|strongest|highest|which|optimal|ideal|winner|lowest|smallest|perform\w*)\b') and has(r'\b(plans?|set-?ups?|configurations?|options?|store\s*mix)\b') and not why:
        return 'best'
    if why and (has(r'\brecommend\w*|\bprefer\w*|\bchos\w+|\bchoose\b|\bpilot\b|\bbetter\b|\bthis\s*plan\b') or 'plans' in slots or 'fee' in slots):
        return 'why_plan'
    if has(r'\b(monitor\w*|(?<!on )track|watch)\b') or plan and has(r'\b(confiden\w+|how\s*sure|certain)\b'):
        return 'invalidate'
    if plan and has(r'\bhow\s*long\b'):
        return 'recommend'
    if has(r'\bresilien\w*|\bdownside\b') or ('cases' in slots and not has(EXPER)):
        return 'plan'
    if has(r'\bwhich\s*(\w+\s*)?stores?\b') and has(r'\bclos\w+|\bshut|\bremov'):
        return 'which_close'
    if has(r'\b(focus|priorit\w+|attention|worr\w+|concern\w*)\b') and not plan and has(r'\bcit(y|ies)\b|\bmarkets?\b|\bwhere\b'):
        return 'attention'
    if has(r'\b(do|doing|change|changing)\s*nothing\b|\bstatus\s*quo\b'):
        return 'plan'
    if has(r'\b(asked|need\w*)\s*to\s*(approve|sign\s*off|decide)|\bwhat\s*(is|are)\s*(being\s*)?propos\w+|\bwhat\s*(do|does|would|should|is)\b.*\b(recommend\w*|management\s*do|we\s*do|advice|advise|next\s*steps?)\b|\bwhat\s*next\b|\bbest\s*course\b|\brecommendations?\b|\bshould\s*(we|management|zippto|i)\b') and not has(r'\bfree\b') and 'fee' not in slots:
        return 'recommend'
    if 'plans' not in slots and what_if and has(r'\b([5-9]|1[0-5])\s*(night\s*|dark\s*)?stores\b'):
        return 'which_stores'
    if has(r'\bclos\w+\b.{0,16}\bstores?\b|\bstores?\b.{0,10}\bclos\w+\b') and 'plans' not in slots:
        return 'which_stores'
    if 'fee' in slots or 'fee_by' in slots:
        return 'fee' if 'plans' not in slots else 'plan'
    if 'plans' in slots:
        return 'plan'
    if has(FORE) or (has(BEYOND) and has(r'\borders?\b|\bdemand\b')):
        return 'forecast'
    if has(r'\bhow\s*(accurate|good|reliable)\b') and has(r'\bmodel\b|\bforecast\b'):
        return 'forecast'
    if has(EXPER) and _is_experiment(t):
        return 'experiment'
    if has(r'\b(attention|priorit\w+|focus|concern\w*|struggl\w+|problem\w*|underperform\w*|fix(ed)?\s*first|weakest\s*city|worst\s*(performing\s*)?(city|market)|least\s*profitable\s*(city|market)|trouble|worr\w+|in\s*need|needs?\s*(most\s*)?help)\b') and not has(r'\border\s*value\b') and not set(A.parse(t).metrics if 'metric' in A.parse(t).named else ()) - A.CONTRIBUTION:
        return 'attention'
    if why and has(r'\blos(s|ses|ing|e|es|t)\b|\bnegative\b|\bunprofitable\b|\bnot\s*(profitable|making\s*money|cover\w*)\b|\bmoney\b|\bcontribution\b|\bnight\s*(operations?|service|deliver\w+)\b.*\b(fail\w*|struggl\w*)'):
        return 'why_loss'
    if why:
        return 'why_other'
    if has(r'\bis\b.+\b(better|worse|stronger|weaker)\s*than\b') and len(slots.get('city', [])) == 2 and not A.parse(t).named & {'metric'}:
        return 'better'
    if what_if:
        return 'whatif'
    return None


# Figures the experiment was not read on. Questions about them get the recorded result of each group.
RATIOS = {'service', 'late_rate', 'aov', 'riders_po', 'packaging_po', 'fees_po', 'discounts_po', 'time', 'late_by', 'p50', 'p90', 'repeat_rate', 'share', 'ontime', 'late', 'repeaters', 'before_po', 'fixed_po', 'fees', 'discounts', 'revenue', 'gmv', 'active'}


def _is_experiment(t):
    """True when the question is about what free delivery changed. Plain group figures stay lookups."""
    t = re.sub(r'\bexperiment(al)?\s*(groups?|arms?)\b', 'groups', t)
    if re.search(r'\b(significan\w*|confiden\w*|interval|p[\s-]*value|statistic\w*|chance|uplift|lift|incremental|effects?|effective\w*|impact|experiment\w*|trial|novelty|cannibal\w*|fade\w*|wear|wore|pay\s*for\s*itself|worth|'
                 r'work(ed)?|succe\w+|caus\w+|influenc\w+|the\s*test|randomi[sz]ed|assigned)\b', t) and not ('metric' in A.parse(t).named and set(A.parse(t).metrics) & RATIOS and not re.search(r'\beffects?\b|\bimpact\b|\bsignifican', t)):
        return True
    q = A.parse(t)
    named = set(q.metrics) if 'metric' in q.named else set()
    if re.search(r'\b(the\s*(test|experiment|trial)|assigned|randomi[sz]ed)\b', t) and not named - {'orders', 'active', 'cm'}:
        return True
    if re.search(r'\b(riders?|packag\w+|store)\s*(costs?|pay|spend)', t):
        return False
    asks = re.search(r'\bdid\b|\bdoes\b|\bdo\b|\bincreas\w*|\brais\w*|\breduc\w*|\bmore\b|\bfewer\b|\bless\b|\bvs\.?\b|\bversus\b|\bcompar\w*|\bagainst\b|\bor\b|\bthan\b|\bdaytime\b.*\bpurchas|\bshould\b|\bgood\b|\bhow\b', t)
    return bool(asks) and not named & RATIOS


# ---------- Unknown names and words ----------

def unused_number(t, slots, topic):
    """A number in a what-if that no rule read. It is asked about instead of being ignored."""
    where = {'percent': {'rider', 'delay', 'closure', 'saving', 'response', 'demand', 'retention', 'screen'}, 'minutes': {'delay', 'screen'}, 'amount': {'rider', 'screen', 'switch', 'reject'}}
    used = {str(x) for k in ('fee', 'fee_by', 'percent', 'minutes', 'amount') for x in [slots.get(k)] if x is not None and topic in where.get(k, {topic})}
    used = {f'{float(x):g}' for x in used if re.fullmatch(r'[\d.]+', x)}
    if topic == 'which_stores':
        t = re.sub(r'\b\d{1,2}\s*(?:night\s*|dark\s*)?stores\b', ' ', t)
    if slots.get('plans'):
        t = re.sub(r'\b(' + '|'.join([*A.CITY_ALIASES, 'others?', 'cities', 'rest', 'elsewhere']) + r')\b\s*(?:has|have|with|at|to|keeps?|gets?|stays?\s*at|:|=)?\s*[1-4]\b(?!\s*%)', ' ', t)
    left = re.sub(r'\b[1-4]{4}\b|\b[1-4]\s*(?:night\s*|dark\s*|open\s*)?stores?\b|\b1[26]\s*(?:night\s*)?stores\b|\b(4|28|56|8|four)[\s-]*(weeks?|nights?)\b|\bweeks?\s*\d|\b\d{4,5}\s*(night\s*)?orders\b|\bdemand\b[^\d]{0,14}\d{4,5}\b'
                  r'|\b(1,?024|2026)\b|\b\d{1,2}\s*(st|nd|rd|th)?\s*(nov|dec)\w*', ' ', t)
    if topic in ('rider', 'screen', 'demand'):
        left = re.sub(r'\b(58)\b', ' ', left)
    return next((x for x in re.findall(r'\d+(?:\.\d+)?', left) if f'{float(x):g}' not in used), None)


def unread_words(t):
    """Words of a plan, forecast or experiment question that none of its rules use. The answer could miss the point, so the reader confirms it."""
    known = STOP | TOPIC_WORDS
    words = [w.strip("'-") for w in re.findall(r"[a-z][a-z'\-]+", re.sub(r"(?<=[a-z])'(s|re|ll|ve|d)\b", '', t.lower()))]
    return [w for w in dict.fromkeys(words) if w and w not in known and not all(x in known for x in w.split('-'))]


def misspelt_city(text):
    """(word, city) when a word is close to a city name but is not one."""
    for m in re.finditer(r"[a-z]{5,}", text):
        w = m.group(0)
        if w in A.CITY_ALIASES or w in STOP or w in COMMON:
            continue
        close = difflib.get_close_matches(w, [k for k in A.CITY_ALIASES if len(k) > 4], n=1, cutoff=.72)
        if close and w[0] == close[0][0]:
            return w, A.CITY_ALIASES[close[0]]
    return None


VOCABULARY = '''orders deliveries sales revenue discounts fees delivery rider packaging contribution margin basket customers repeat late retention commission frequency loyalty demand daytime overnight control
bengaluru bangalore gurugram gurgaon hyderabad mumbai bombay forecast experiment profit turnover coupons profitable average'''.split()


def unknown_words(q):
    """Words of a lookup question that no rule used and that are not ordinary filler."""
    known = set(STOP)
    if any(x.startswith('Left out') for x in q.notes):     # the exclusion itself was applied
        known |= {'except', 'excluding', 'exclude', 'minus', 'ignoring', 'besides', 'apart', 'leaving', 'leave', 'without', 'not'}
    if q.loss or q.gain:
        known |= {'money', 'make', 'makes', 'making', 'made', 'loss', 'losses', 'lose', 'lost', 'highest', 'lowest'}
    if q.change:
        known |= {'increase', 'increased', 'decrease', 'decreased'}
    return [w for w in re.findall(r"[a-z][a-z'\-]*|\d+(?:\.\d+)?", q.rest) if w.strip("'-") and w not in known and len(w) > 1 or w.isdigit()]


# ---------- Answers: recorded results ----------

def lookup(lab, t, text, prior):
    """A recorded figure, through nightowl.ask. Returns (reply, query)."""
    a = A.answer(lab.df, text, prior)
    q = a.query
    odd = unknown_words(q) if not q.problem or 'recognised' in q.problem or 'Name a metric' in q.problem else []
    if odd:
        w = odd[0]
        near = difflib.get_close_matches(w, VOCABULARY, n=1, cutoff=.78)
        if near:
            fixed = re.sub(rf'\b{re.escape(w)}\b', near[0], t)
            return clarify(f'I do not know the word “{w}”. Did you mean “{near[0]}”?', [(fixed[0].upper() + fixed[1:], fixed)]), None
        if a.ok:
            seen = ', '.join(v for v in ([A.METRICS[m][0] for m in q.metrics[:2]] + [a.scope]) if v)
            return clarify(f'I did not understand {words_of("“" + x + "”" for x in odd[:3])}, so I have not answered: leaving words out could change the meaning.',
                           reading={'Understood': seen}, follow=EXAMPLES['Business performance'][:2]), None
    if not a.ok:
        kind = clarify if re.search(r'Name a metric|No metric|one dimension|Nothing is left|Type a question', a.headline) else decline
        options = []
        if 'Name a metric' in a.headline:
            who = 'week' if re.search(r'\bweek', t) else 'city'
            options = [(x, x) for x in (f'Which {who} has the highest contribution per order?', f'Which {who} has the most orders?', f'Which {who} has the highest on-time rate?')]
            return clarify('Best by which measure? The answer changes with it.', options), None
        if kind is clarify:
            return clarify(a.headline, options, follow=[] if options else EXAMPLES['Business performance'][:2]), None
        return decline(a.headline, follow=['Orders by week', 'Which city needs the most attention?']), None
    time = set(q.metrics) & {'time', 'late_by', 'p50', 'p90'}
    scope = ', '.join(a.reading[A.DIM_LABEL[k]] for k in A.KEY)
    basis = {'pct': 'A share: one total divided by another in the same selection. Shares are never averaged.', 'min': 'Minutes added over all orders in the selection, divided by those orders.'
             }.get(A.METRICS[q.metrics[0]][1], 'Read from the total for this selection.' if not q.metrics[0].endswith('_po') and A.METRICS[q.metrics[0]][1] != 'money2' else 'Total for the selection divided by its orders or customers.')
    if q.add:
        basis = 'Non-overlapping totals are added first. Averages and shares are then worked out from those totals.'
    if q.metrics[0] in ('p50', 'p90'):
        basis = 'Read from the recorded delivery times of this selection.'
    r = Reply('answer', a.headline, [OBSERVED], lookup=a, reading=a.reading, kept=q.kept, topic='lookup',
              source=source('delivery' if time else 'recorded', scope, basis), meaning=_lookup_meaning(lab, a), follow=_lookup_follow(q))
    r.table = a.table
    m = q.metrics[0]
    if q.values['wk'] == [8] and re.search(r'\b(latest|final|last|most\s*recent)\s*week\b', t):
        r.evidence = ['Week 8 is 16–22 Nov 2026, the last recorded week.']
    if q.key == 'wk' and not q.values['wk'] and not q.second and m in A.ADDITIVE + ['cm'] and re.search(r'\baverage\b', t):
        r.evidence += [f'Average per week: {A.fmt(m, a.table[m].sum() / len(a.table)) if m != "orders" else format(a.table[m].sum() / len(a.table), ",.0f")} {"orders " if m == "orders" else ""}(total of {len(a.table)} weeks ÷ {len(a.table)}).']
    return r, q


def _lookup_meaning(lab, a):
    """One business reading, only where the figures themselves support it."""
    q, t = a.query, a.table
    m = q.metrics[0]
    night = set(t.band) == {'Night'}
    if m == 'cm' and q.key == 'city' and q.rank and len(t) > 1 and night:
        d = A.enrich(lab.df)
        rows = d[(d.city.isin(t.city)) & (d.band == 'Night') & (d.wk == q.filters['wk']) & (d.arm == q.filters['arm'])] if not q.add else None
        if rows is not None and len(rows):
            w = rows.loc[rows.unit.idxmin()]
            first = t.iloc[0].city
            if w.city != first and q.loss:
                return f'By loss per order the answer is different: {w.city}, at {rs(abs(w.unit), 2)} per order. Total loss also reflects how many orders a city has.'
    if m == 'unit' and q.key == 'city' and q.loss and q.rank and night and not q.add:
        d = lab.df[(lab.df.city.isin(t.city)) & (lab.df.band == 'Night') & (lab.df.wk == q.filters['wk']) & (lab.df.arm == q.filters['arm'])]
        w = d.loc[d.cm.idxmin()]
        if w.city != t.iloc[0].city:
            return f'By total loss the answer is different: {w.city}, at {rs(abs(w.cm))}.'
    if m == 'late' and q.key == 'city' and q.rank and len(t) > 1:
        s = t.assign(rate=t.late / t.orders) if 'orders' in t else A.enrich(lab.df).merge(t[A.KEY], on=A.KEY).assign(rate=lambda x: x.late / x.orders)
        w = s.loc[s.rate.idxmax()]
        return f'As a share of orders, {w.city} is highest at {w.rate:.1%}. A city with more orders also has more late ones.'
    if m in ('cm', 'unit') and q.key is None and night:
        return 'These night orders did not cover the night store costs.' if t.iloc[0][m] < 0 else 'These night orders covered the night store costs.'
    if m == 'service' and set(t.band) >= {'Night', 'Day'}:
        return 'Night orders have a longer promise (15 minutes against 10), so the two on-time rates are not like for like.'
    if m == 'unit' and set(t.band) >= {'Night', 'Day'}:
        return 'Day orders carry no store cost in this data, so the gap overstates how much better daytime is.'
    return ''


def _lookup_follow(q):
    out = []
    if q.key != 'city' and not q.values['city']:
        out.append('Show that by city')
    if q.key != 'wk' and not q.values['wk'] and not q.second:
        out.append('Show that by week')
    if q.key != 'band' and q.filters['band'] == 'Night' and not {'store_night', 'fixed', 'fixed_po'} & set(q.metrics):
        out.append('What about daytime?')
    if q.metrics[0] in ('cm', 'unit'):
        out.insert(0, 'Why are night operations losing money?')
    return out[:3]


def why_loss(lab, t, slots, q):
    """What an order earns against what the store costs. Follows city, week and group; days have no store cost in the data."""
    f = q.filters
    if len(q.values['city']) > 1 or q.add or q.only:
        return clarify('Which selection should I explain? I can do one city, or all four together.', [(f'Why is {c} losing money at night?',) * 2 for c in (q.values['city'] or CITIES)[:4]])
    pick = {k: f[k] for k in ('city', 'band', 'wk', 'arm')}
    r = lab.night(**pick)
    where = 'All four cities' if pick['city'] == 'All' else pick['city']
    when = '' if not pick['wk'] else f', week {pick["wk"]}'
    if pick['band'] != 'Night':
        return Reply('answer', f'These orders did not lose money in this data: contribution is {rs(r.unit, 2)} per order', [OBSERVED],
                     evidence=['Daytime store costs are not in the data, so this is not the full daytime result.'], reading=dict(_read(pick)),
                     source=source('recorded', f'{where}{when}, {A.BAND_LABEL[pick["band"]]}', 'Contribution divided by orders.'), follow=['Why are night operations losing money?'], topic='why_loss')
    before, store = (r.cm + r.fixed) / r.orders, r.fixed / r.orders
    rows = [('Commission (22% of basket after discounts)', (r.revenue - r.fees) / r.orders), ('Delivery fees paid', r.fees / r.orders), ('Rider pay', -r.riders / r.orders),
            ('Packaging', -r.packaging / r.orders), ('Contribution before store costs', before), ('Night store costs', -store), ('Contribution', r.unit)]
    table = pd.DataFrame(rows, columns=['item', 'per_order']).assign(total=lambda x: x.per_order * r.orders)
    loses = r.unit < 0
    head = (f'Night store costs are higher than what the orders earn: {rs(before, 2)} earned against {rs(store, 2)} of store cost, or {rs(r.unit, 2)} per order' if loses else
            f'This selection did not lose money: {rs(before, 2)} earned per order against {rs(store, 2)} of store cost, or {rs(r.unit, 2)} per order')
    need = r.fixed / before / r.orders - 1 if before > 0 else None
    fees = lab.night(**{**pick, 'arm': 'control'}).fees / lab.night(**{**pick, 'arm': 'control'}).orders if pick['arm'] == 'All' else None
    ev = [f'Each order covers its own rider and packaging and leaves {rs(before, 2)}.', f'A store costs ₹2,300 a night however few orders it has. Spread over these orders that is {rs(store, 2)} each.',
          f'Over {r.orders:,.0f} orders the result is {rs(r.cm)}.']
    if fees is not None:
        ev.append(f'Half the test customers paid no fee, so the average fee was {rs(r.fees / r.orders, 2)}; paying customers paid {rs(fees, 2)}.')
    say = (f'The orders are not the problem; there are too few of them per store. Covering the cost at this margin would take about {need:.0%} more orders with the same stores, or fewer stores, or more earned per order.'
           if loses and need else 'One city, week or group in the black does not show that the whole network would be.')
    return Reply('answer', head, [OBSERVED], ev, say, ['Store costs are shared evenly over orders to get a per-order figure. They do not change when one more order arrives.',
                 'Company overheads are not included.'], table, [('item', 'Per night order', 'text'), ('per_order', 'Average per order', 'money2'), ('total', 'Total', 'money0')],
                 dict(kind='waterfall', row=r), dict(_read(pick)), source=source('recorded', f'{where}{when}, night', 'Totals divided by delivered orders; store cost = ₹2,300 × stores × nights.'),
                 follow=['Which city needs the most attention?', 'Should management expand night operations?', 'What does the recommended pilot earn?'], file='why_nights_lose', topic='why_loss')


def _read(pick):
    return {'City': A.name('city', pick['city']), 'Hour band': A.name('band', pick['band']), 'Week': A.name('wk', pick['wk']), 'Experiment group': A.name('arm', pick['arm'])}


def why_other(lab, t, slots, q):
    """The data records what happened, not why. Give the facts and say so."""
    wk = q.values['wk'][0] if len(q.values['wk']) == 1 else q.highlight if q.key == 'wk' else None
    m = q.metrics[0] if 'metric' in q.named else None
    if not m:
        return clarify('What should I explain? I can explain the night loss, the recommendation, or why a plan was rejected.',
                       [(x, x) for x in ('Why are night operations losing money?', 'Why is the pilot recommended?', 'Why is 3223 not recommended?')])
    if wk and wk > 1 and (q.change or re.search(UP, t) or re.search(DOWN, t)):
        p = replace(q, values={**q.values, 'wk': [wk - 1, wk]}, key='wk', highlight=None, change=True, notes=[])
        a = A.run(lab.df, p)
        x, y = a.table.iloc[0][m], a.table.iloc[1][m]
        fell = bool(re.search(r'\b(fell|fall|drop\w*|declin\w*|decreas\w*|lower|down)\b', t))
        if (fell and y >= x) or (not fell and y <= x and re.search(UP, t)):
            head = f'It did not {"fall" if fell else "rise"}: {a.headline}'
        else:
            head = a.headline + '. The data does not record the reason'
        return Reply('answer', head, [OBSERVED], limits=['The records show what happened, not why. Weather, competitors, app changes and stock are not in the data.'], table=a.table, lookup=a,
                     reading=a.reading, source=source('recorded', a.scope, 'Two single weeks compared.'), follow=['Orders by week', 'Did the free-delivery effect fade?'], topic='why_other')
    a = A.run(lab.df, replace(q, rank=None))
    fact = f' What is recorded: {a.headline}.' if a.ok else ''
    return decline(f'The records show what happened, not why.{fact}', ['Why are night operations losing money?', 'How late are late orders?'], labels=[OBSERVED] if fact else [], topic='why_other')


def attention(lab, t, slots, q):
    """Total loss and loss per order can point to different cities. Say both."""
    if q.values['wk'] or q.values['arm'] or q.values['band'] == ['Day']:
        wk, arm = q.filters['wk'], q.filters['arm']
        if q.values['band'] == ['Day']:
            return decline('This question is about the night service. Daytime contribution is positive in every city, and daytime store costs are not in the data.', ['Contribution per order by city during the day'])
    else:
        wk, arm = 0, 'All'
    d = A.enrich(lab.df)
    d = d[(d.city != 'All') & (d.band == 'Night') & (d.wk == wk) & (d.arm == arm)]
    d = d[d.city.isin(q.only.get('city') or q.add.get('city') or q.values['city'] or CITIES)]
    d = d.sort_values('cm').reset_index(drop=True)
    a, b = d.iloc[0], d.loc[d.unit.idxmin()]
    when = '' if not wk else f' in week {wk}'
    if a.city == b.city:
        head = f'{a.city}: it has the largest total loss ({rs(abs(a.cm))}) and the largest loss per order ({rs(abs(b.unit), 2)}){when}'
    else:
        head = f'{b.city} and {a.city}: {b.city} loses most per order ({rs(abs(b.unit), 2)}), {a.city} loses most in total ({rs(abs(a.cm))}){when}'
    small = d[d.cm < 0]
    share = small.cm.nsmallest(2).sum() / small.cm.sum() if len(small) else 0
    two = small.nsmallest(2, 'cm').city.tolist()
    say = f'{words_of(two)} together make {share:.0%} of the loss. Their stores carry about {d.set_index("city").store_night[two].mean():.0f} orders a night each, against {d.set_index("city").store_night.drop(two).mean():.0f} elsewhere, so the same store cost falls on fewer orders.' if len(small) > 2 and not wk and arm == 'All' else ''
    gap = abs(a.cm - b.cm)
    ev = [] if a.city == b.city else [f'The totals are close: {a.city} and {b.city} differ by only {rs(gap)}. The gap per order is {rs(abs(b.unit - a.unit), 2)}.']
    return Reply('answer', head, [OBSERVED], ev, say, ['This ranks past results. It does not show which city would respond best to a change.'], d[['city', 'cm', 'unit', 'orders', 'store_night', 'service']],
                 [('city', 'City', 'text'), ('cm', 'Total contribution', 'money0'), ('unit', 'Contribution per order', 'money2'), ('orders', 'Night orders', 'count'), ('store_night', 'Orders per store per night', 'one'), ('service', 'On time', 'pct1')],
                 dict(kind='bars', x='city', y='unit', label='Contribution per order (₹)'), {'City': 'All four, compared' if len(d) == 4 else ', '.join(d.city), 'Measure': 'Total loss and loss per order', **{k: v for k, v in _read(dict(city='All', band='Night', wk=wk, arm=arm)).items() if k != 'City'}},
                 source=source('recorded', 'Night orders by city', 'Contribution after rider pay, packaging and night store costs.'), follow=[f'Why is {b.city} losing money at night?', 'Which plan performs best under Moderate Downside?', 'Average delivery time by city'], file='city_attention', topic='attention')


def better(lab, t, slots, q):
    x, y = slots['city'][:2]
    d = A.enrich(lab.df)
    f = q.filters
    d = d[(d.band == f['band']) & (d.wk == f['wk']) & (d.arm == f['arm'])].set_index('city')
    rows, wins = [], {x: [], y: []}
    for m in ('orders', 'aov', 'unit', 'cm', 'service', 'repeat_rate'):
        label, _, higher = A.METRICS[m]
        u, v = d.loc[x, m], d.loc[y, m]
        lead = '' if u == v else x if (u > v) == higher else y
        if lead:
            wins[lead].append(label.lower() if not label.startswith('GMV') else label)
        rows.append({'measure': label, x: A.fmt(m, u), y: A.fmt(m, v), 'ahead': lead or 'Level'})
    parts = [f'{c} leads on {words_of(w)}' for c, w in wins.items() if w]
    return Reply('answer', 'It depends on the measure. ' + '; '.join(parts), [OBSERVED], meaning='Contribution per order is the best single guide to whether night orders pay their way.', table=pd.DataFrame(rows),
                 columns=[('measure', 'Measure', 'text'), (x, x, 'text'), (y, y, 'text'), ('ahead', 'Ahead', 'text')], reading={'City': f'Compared: {x}, {y}', **{k: v for k, v in _read(f).items() if k != 'City'}},
                 source=source('recorded', f'{x} and {y}', 'Each measure is read from the city’s own totals.'), follow=[f'{x} and {y} contribution by week', f'Why is {y} losing money at night?'], file='city_comparison', topic='better')


def biggest_cost(lab, t, slots, q):
    """The three recorded night costs, largest first."""
    pick = {k: q.filters[k] for k in ('city', 'band', 'wk', 'arm')}
    if pick['band'] != 'Night' or q.add or q.only:
        return clarify('I can compare costs for night orders, in total, for one city, one week or one test group.', [('What is the biggest cost at night?',) * 2])
    r = lab.night(**pick)
    d = pd.DataFrame([('Night store cost', r.fixed), ('Rider pay', r.riders), ('Packaging', r.packaging)], columns=['cost', 'total']).sort_values('total', ascending=False, ignore_index=True)
    d['share'], d['per_order'] = d.total / d.total.sum(), d.total / r.orders
    a = d.iloc[0]
    return Reply('answer', f'{a.cost} is the largest: {rs(a.total)}, or {a.share:.0%} of recorded night costs', [OBSERVED], [], 'Store cost does not fall when there are few orders. Rider pay and packaging move with every order.' if a.cost.startswith('Night store') else '',
                 ['Discounts and company overheads are not part of these costs.'], d, [('cost', 'Cost', 'text'), ('total', 'Total', 'money0'), ('share', 'Share', 'pct0'), ('per_order', 'Per order', 'money2')], dict(kind='bars', x='cost', y='total', label='Recorded cost (₹)'), _read(pick),
                 source=source('recorded', f'{A.name("city", pick["city"])}, night orders', 'Totals for the selection.'), follow=['Why are night operations losing money?', 'Cost per order by city'], file='night_costs', topic='biggest_cost')


def overview(lab, t, slots, q):
    """The main findings, one line for each stage."""
    n, f, (x, _) = lab.night(), forecast(), lab.pilot
    e = effects()[0]
    m, be = S.totals(S.run(lab.base, S.RECOMMENDED_PLAN, S.MODERATE)), S.totals(S.run(lab.base, S.TODAY_PLAN))['break_even']
    return Reply('answer', 'Night delivery loses money today. A controlled pilot with fewer stores and a ₹35 fee is worth testing', [OBSERVED, EXPERIMENT, FORECAST, SIMULATED],
                 [f'Observed: {n.orders:,.0f} night orders in 8 weeks, {rs(n.unit, 2)} contribution per order, {n.service:.1%} on time.', f'Experiment: free delivery brought {e.free["n"] / e.control["n"] - 1:+.1%} orders per customer, but {rs(abs(e.difference["margin"]), 2)} less contribution per customer.',
                  f'Forecast: {f["mid"]:,.0f} night orders in 28 nights. Today’s 16 stores need {be:,}.', f'Simulated: the pilot projects {pm(x["scenario"])} in 4 weeks, and {pm(m["scenario"])} in a moderate downside.'], limits=[UNTESTED],
                 reading={'Question type': 'Main findings'}, source={'Analysis': 'Stage 3, 5, 7 and 8 results', 'Period': f'{RECORDED_PERIOD}; forecast and plans {FORECAST_PERIOD}', 'Scope': 'All four cities, night orders', 'Calculation': 'Each line comes from its own stage.'},
                 follow=['Why are night operations losing money?', 'Why is the pilot recommended?', 'What could invalidate the recommended pilot?'], topic='overview')


def best_fee(lab, t, slots, q):
    p = dict(S.plan_of('ask', S.RECOMMENDED_PLAN['sites'], None), missing=True)
    r = stores_only(lab, p, slots)
    d = r.table
    a = d.loc[d.contribution.idxmax()]
    return replace(r, headline=f'With 3 stores per city, the {a.fee} projects the most of the fees with evidence: {pm(a.contribution)}. It has not been tested on customers', reading={**r.reading, 'Question type': 'Which fee', 'Operating plan': '3 stores per city (not stated, so the recommended operating plan is used)'},
                   follow=['What is the contribution of 4444 at a ₹35 fee?', 'Did free delivery pay for itself?', 'What could invalidate the recommended pilot?'], topic='best_fee')


def retention(lab, t, slots, q):
    k = slots['percent']
    return clarify('Demand retained after stores close, or demand retained at the ₹35 fee?', [('After stores close', f'What if {k:g}% of orders stay after closures?'), ('At the ₹35 fee', f'What if {k:g}% of orders stay with 3333 at a ₹35 fee?')], topic='retention')


# ---------- Answers: delivery delay ----------

def on_time(delay, city='All'):
    """Share on time if every recorded night order had arrived `delay` minutes later. Same rule as resilience.on_time, for one city too."""
    if city == 'All':
        return R.on_time(delay)
    d = D.shape(city, 'Night')
    return float(d.orders[d.gap + int(delay) <= 0].sum() / d.orders.sum())


def delay(lab, t, slots, q):
    if re.search(r'\b(less|more|fewer|greater)\s*than\b|\bwithin\b|\bover\s*\d|\bunder\s*\d|\bat\s*(least|most)\b|\bup\s*to\b', t) and 'minutes' in slots and 'percent' not in slots:
        return clarify('I cannot count orders by how many minutes late they were. I can show the average delay of late orders, or move every delivery by a fixed number of minutes.', [('Average delay', 'How late are late orders?'), ('Every delivery later', f'What happens if deliveries take {max(1, int(slots["minutes"])):g} minutes longer?')])
    city = slots.get('city', ['All'])
    if len(city) > 1:
        return clarify('Which city should I use for the delay?', [(f'What happens if deliveries take {slots.get("minutes", 2):g} minutes longer in {c}?',) * 2 for c in city])
    city = city[0]
    place = 'all four cities' if city == 'All' else city
    m = slots.get('minutes')
    if m is None and 'percent' in slots:
        need = slots['percent'] / 100
        met = [k for k in range(0, 31) if on_time(k, city) >= need]
        head = (f'Less than one minute: one extra minute for all orders would already lower on-time deliveries from {on_time(0, city):.1%} to {on_time(1, city):.1%}' if met == [0] else
                f'At most {max(met)} extra minute{"" if max(met) == 1 else "s"}: {on_time(max(met), city):.1%} would still be on time' if met else
                f'None. The recorded share, {on_time(0, city):.1%}, is already below {slots["percent"]:g}%')
        steps = [0, 1, 2, 3, 5]
    elif m is None:
        return clarify('How many minutes longer? I can work out the on-time share for a delay of whole minutes.', [(f'What happens if deliveries take {k} minute{"" if k == 1 else "s"} longer?',) * 2 for k in (1, 2, 5)])
    else:
        if m != int(m) or m > 15:
            return clarify('Delivery times are recorded in whole minutes. Choose a delay from 1 to 15 minutes.', [(f'What happens if deliveries take {k} minute{"" if k == 1 else "s"} longer?',) * 2 for k in (1, 2, 5)])
        faster = bool(re.search(r'\b(faster|quicker|earlier|sooner|less|shorter)\b', t)) or slots.get('faster', False)
        k = -int(m) if faster else int(m)
        now, then = on_time(0, city), on_time(k, city)
        n = D.shape(city, 'Night').orders.sum()
        head = f'On-time deliveries would {"rise" if faster else "fall"} from {now:.1%} to about {then:.1%}'
        steps = sorted({0, k, *((-1, -2, -3) if faster else (1, 2, 3, 5))}, key=abs)
        extra = f'About {abs(now - then) * n:,.0f} of the {n:,.0f} recorded night orders would change sides of the 15-minute promise.'
    table = pd.DataFrame({'minutes': steps, 'on_time': [on_time(k, city) for k in steps]})
    ev = [extra] if m is not None else [f'Recorded: {on_time(0, city):.1%} on time.']
    return Reply('answer', head, [OBSERVED, ASSUMED], ev,
                 'Many night orders arrive close to the promised minute, so small delays matter. Agree a minimum on-time share before a pilot starts.',
                 ['This is a what-if on recorded deliveries, not a prediction. Nothing in the data says such a delay will happen.', 'It is not turned into lost orders or money: no data links minutes to either.'],
                 table, [('minutes', 'Extra minutes', 'int'), ('on_time', 'On time', 'pct1')], dict(kind='bars', x='minutes', y='on_time', label='On time (%)', scale=100, prefix='+', suffix=' min'),
                 {'Question type': 'What-if on delivery time', 'City': 'All cities' if city == 'All' else city, 'Change': 'Every night order arrives later or earlier by the same number of minutes', 'Hours': 'Night · 00–04', 'Period': 'All 8 weeks'},
                 source=source('delivery', f'Night orders, {place}', 'Each recorded order is moved by the same minutes, then compared again with its promised time.'),
                 follow=['What delay still keeps 75% on time?', 'What happens if rider costs increase by ₹5?', 'What could invalidate the recommended pilot?'], file='delay_what_if', topic='delay')


# ---------- Answers: plans and what-ifs ----------

SCOPE_NOTE = 'What-ifs cover night orders over the 28-night forecast period.'


def _scenario_scope(q):
    """What-ifs have no recorded week, daytime or test-group split. Say so instead of dropping the filter."""
    everyone = fee_in(tidy(q.text))[0] == 0
    bad = [A.name(k, v) for k in ('wk', 'arm') for v in q.values[k] if not (everyone and k == 'arm')] + (['daytime'] if 'Day' in q.values['band'] else [])
    if re.search(r'\b(by|each|every|per|which|what|week\s*by)\s*week\b|\bweekly\b', tidy(q.text)):
        return decline(f'{SCOPE_NOTE} They are not split by week. Recorded results are.', ['What does the recommended pilot earn?', 'Orders by week'])
    some = re.search(r'\b(one|two|three|2|3|some|half)\s*(of\s*the\s*)?cit(y|ies)\b', tidy(q.text))
    if some:
        return clarify(f'Which cities do you mean by “{some.group(0)}”? Plan results are for all four together, or for one named city.', [('All four cities', 'What does the recommended pilot earn?'), *[(c, f'What does the recommended pilot earn in {c}?') for c in CITIES]])
    if q.add or q.only:
        return decline(f'{SCOPE_NOTE} They cannot leave out a city, week or group. Ask for one city, or for all four.', ['What does the recommended pilot earn?'])
    if bad:
        return decline(f'{SCOPE_NOTE} They cannot be limited to {words_of(bad)}. Ask again without it.', ['What does the recommended pilot earn?'])
    return None


def _outlook(slots):
    c = [x for x in slots.get('cases', [])]
    return c[0] if c else 'Expected'


def _bad_plan(p):
    """Limits of the evidence for a plan. Returns a reply to give instead of a result, or None."""
    if any(n < 1 or n > 4 for n in p['sites']):
        return decline('Every city has 4 night stores today. Operating plans from 1 to 4 stores per city can be tested; there is no evidence for more, or for closing a city.', ['Which plan performs best under Moderate Downside?'])
    if p['fee'] is not None and not 0 <= p['fee'] <= 100:
        return decline(f'A ₹{p["fee"]} fee is far outside anything tried or modelled, so there is no sensible result. ₹25 was tested on customers and ₹35 was modelled.', ['What is the contribution of 3333 at a ₹35 fee?'])
    return None


def _needs_response(lab, p, outlook='Expected'):
    """An untested fee has no result until the user says how many orders stay."""
    need = S.fee_needs(lab.base, clean(p), outlook)
    share, status = need['break_even']
    level, state = need['match']
    code = plan_words(p)
    ev = [f'To break even with {plan_name(p)}, at least {up(100 * share):.1f}% of orders would have to stay.' if status == 'ok' else 'Even with every order kept, this plan would not break even.']
    if state == 'ok' and sum(p['sites']) != 16:
        ev.append(f'To match the recommended pilot, about {up(100 * level):.1f}% would have to stay.')
    return clarify(f'₹{p["fee"]} has not been tested, so I need your assumption: what share of orders would stay at that fee?', [(f'{share_}% stay at a ₹{p["fee"]} fee', f'What if {share_}% of orders stay with {code}?') for share_ in (95, 90, 80)],
                   evidence=ev, labels=[SIMULATED], reading={'Question type': 'What-if on the delivery fee', 'Operating plan': plan_name(p), 'Missing': 'Share of orders that stay'}, topic='response',
                   limits=['The buttons are examples to try, not estimates.'])


def _missing(p):
    return ' The fee was not stated.' if p.get('missing') else ''


def _pack(lab, p, city=None, extra=None):
    """Results of a plan in the four planning cases, next to the unchanged operation. One row per case."""
    rows = []
    for o in CASES:
        run = R.stress(lab.base, clean(p), {**R.conditions(o), **(extra or {})}, o) if extra else S.run(lab.base, clean(p), o)
        run = run[run.city == city] if city else run
        x = S.totals(run)
        rows.append({'case': o, 'contribution': x['scenario'], 'unchanged': x['baseline'], 'difference': x['improvement'], 'orders': x['orders'], 'break_even': x['break_even']})
    return pd.DataFrame(rows)


PACK_COLUMNS = [('case', 'Planning case', 'text'), ('contribution', 'Contribution, 4 weeks', 'signed'), ('unchanged', 'If nothing changes', 'signed'), ('difference', 'Difference', 'signed'), ('orders', 'Orders', 'count'),
                ('break_even', 'Orders to break even', 'count')]


def plan(lab, t, slots, q):
    ps = plans_from(slots, S.RECOMMENDED_PLAN)
    p = ps[0]
    bad = _bad_plan(p)
    if bad:
        return bad
    if p['missing']:
        return stores_only(lab, p, slots)
    if S.needs_input(clean(p)):
        return _needs_response(lab, p)
    city = slots.get('city', [None])[0] if len(slots.get('city', [])) == 1 and not re.search(r'\bclos|\bshut|\bremov', t) else None
    d = _pack(lab, p, city)
    named = [c for c in slots.get('cases', []) if c in CASES]
    if 'Optimistic' in slots.get('cases', []):
        run = S.run(lab.base, clean(p), 'Optimistic')
        x = S.totals(run[run.city == city] if city else run)
        d = pd.concat([pd.DataFrame([{'case': 'Optimistic', 'contribution': x['scenario'], 'unchanged': x['baseline'], 'difference': x['improvement'], 'orders': x['orders'], 'break_even': x['break_even']}]), d], ignore_index=True)
        named.append('Optimistic')
    v = d.set_index('case')
    first = named[0] if named else 'Expected'
    where = f' in {city}' if city else ''
    head = f'{plan_name(p)}{where}: {pm(v.contribution[first])} over 4 weeks in the {first} case'
    if len(named) > 1:
        head += ', ' + ', '.join(f'{pm(v.contribution[c])} in {c}' for c in named[1:])
    elif first == 'Expected':
        head += f', {pm(v.contribution["Moderate"])} in a moderate downside'
    x = S.run(lab.base, clean(p), first)
    above = x.loc[x.exceeds_p95, 'city'].tolist()
    above = [c for c in above if not city or c == city]
    e = v.loc[first]
    ev = [f'Changing nothing gives {pm(e.unchanged)} in the {first} case, so the difference is {pm(e.difference)}.']
    if e.break_even and not pd.isna(e.break_even):
        ev.append(f'{first} orders are {e.orders:,.0f}; break-even is {e.break_even:,.0f} ({e.orders / e.break_even - 1:+.1%}).'.replace('-', '−'))
    ev.append(f'Busiest hour: above the historical peak workload in {words_of(above)}.' if above else 'Busiest hour: within the historical peak workload' + (' in every city.' if not city else '.'))
    turn = [c for c in CASES if v.contribution[c] < 0]
    say = ('It stays positive in all four cases.' if not turn else 'It loses money in every case shown.' if len(turn) == 4 else f'It turns negative in the {words_of(turn)} case{"s" if len(turn) > 1 else ""}: worth a controlled pilot at most, not a rollout.')
    if S.same({**clean(p), 'preset': ''}, {**S.TODAY_PLAN, 'preset': ''}):
        say = 'Leaving things as they are loses money in every case.'
    lim = ['Simulated from forecast demand and assumptions. It is not a prediction.', NOT_CAPACITY]
    if p['fee'] == 35:
        lim.insert(0, UNTESTED)
    if min(p['sites']) < 3:
        lim.append(FEW_STORES)
    if p.get('response') is not None:
        lim.insert(0, f'It uses your assumption that {p["response"]:.0%} of orders stay at a ₹{p["fee"]} fee. That is not validated.')
    own = [ASSUMED] if p.get('response') is not None else []
    return Reply('answer', head, [SIMULATED, *own], ev, say, lim, d, PACK_COLUMNS, dict(kind='bars', x='case', y='contribution', label='Contribution, 4 weeks (₹)', color='sim'),
                 {'Question type': 'Result of a plan', 'Operating plan': plan_name(p), 'City': city or 'All four cities', 'Planning case': words_of(named) if named else 'Not stated, so Expected is shown first'},
                 source=source('risk', city or 'All four cities, night orders', 'Orders × contribution per order − store costs, for each case’s own assumptions. No results are averaged.'),
                 follow=['Why recommend 3333 instead of 3223?', 'What could invalidate the recommended pilot?', 'What does Moderate Downside assume?'], file='plan_result', topic='plan')


def stores_only(lab, p, slots):
    """Stores without a fee: show each fee with evidence, rather than guess one."""
    rows = []
    for fee in F.FEES:
        a = S.plan_of('ask', p['sites'], fee)
        x, m = S.totals(S.run(lab.base, a)), S.totals(S.run(lab.base, a, S.MODERATE))
        rows.append({'fee': fee_name(fee)[0].upper() + fee_name(fee)[1:], 'contribution': x['scenario'], 'moderate': m['scenario'], 'orders': x['orders'], 'break_even': x['break_even'], 'above': ', '.join(x['above_peak']) or 'None'})
    d = pd.DataFrame(rows)
    hi = d.loc[d.contribution.idxmax()]
    code = ''.join(map(str, p['sites']))
    return Reply('answer', f'It depends on the fee. With {sum(p["sites"])} stores ({S.describe_stores(p["sites"])}), the expected result runs from {pm(d.contribution.min())} to {pm(hi.contribution)} ({hi.fee})', [SIMULATED],
                 [f'Orders to break even: {min(d.break_even):,.0f} at the {d.loc[d.break_even.idxmin()].fee}, {max(d.break_even):,.0f} with {d.loc[d.break_even.idxmax()].fee[0].lower() + d.loc[d.break_even.idxmax()].fee[1:]}.'],
                 'No fee was stated, so every fee with evidence is shown.', [UNTESTED, NOT_CAPACITY, *([FEW_STORES] if min(p['sites']) < 3 else [])], d,
                 [('fee', 'Delivery fee', 'text'), ('contribution', 'Expected, 4 weeks', 'signed'), ('moderate', 'Moderate downside', 'signed'), ('orders', 'Orders', 'count'), ('break_even', 'Orders to break even', 'count'), ('above', 'Above historical peak workload', 'text')],
                 dict(kind='bars', x='fee', y='contribution', label='Expected contribution, 4 weeks (₹)', color='sim'), {'Question type': 'Result of an operating plan', 'Operating plan': f'{sum(p["sites"])} stores ({S.describe_stores(p["sites"])})', 'Delivery fee': 'Not stated: all four shown', 'Planning case': 'Expected and Moderate'},
                 source=source('risk', 'All four cities, night orders', 'The same stores simulated at each fee.'), follow=[f'What is the contribution of {code} at a ₹35 fee?', f'Is workload within the historical peak workload with {code}?', 'Which plan performs best under Moderate Downside?'], file='store_set_up', topic='plan')


def fee(lab, t, slots, q):
    """A fee alone does not define a result: the number of stores matters as much."""
    if 'fee_by' in slots:
        x = slots['fee_by']
        return clarify(f'₹{x} more than which fee? Customers in the test paid ₹25 or nothing.', [(f'₹{25 + x} fee with 3 stores per city', f'What is the contribution of 3333 at a ₹{25 + x} fee?'), (f'₹{25 + x} fee with today’s 16 stores', f'What is the contribution of 4444 at a ₹{25 + x} fee?')], topic='fee')
    f = slots['fee']
    if f == 'today':
        return clarify('With how many stores? The result depends on it.', [('Today’s 16 stores', 'What does the current operation earn?'), ('3 stores per city', 'What is the contribution of 3333 under the existing delivery-fee policy?')], topic='fee')
    bad = _bad_plan({'sites': [4] * 4, 'fee': f})
    if bad:
        return bad
    show = 'free delivery for all' if f == 0 else f'a ₹{f} fee'
    at = 'with free delivery for all' if f == 0 else f'at a ₹{f} fee'
    return clarify(f'The result {at} depends on the number of stores. Which operating plan should I use?', [('3 stores per city (the recommended operating plan)', f'What is the contribution of 3333 {at}?'), ('Today’s 16 stores', f'What is the contribution of 4444 {at}?'),
                   ('10 stores (Bengaluru 3, Gurugram 2, Hyderabad 2, Mumbai 3)', f'What is the contribution of 3223 {at}?')], reading={'Question type': 'What-if on the delivery fee', 'Fee': show, 'Missing': 'Number of stores'}, labels=[SIMULATED], topic='fee')


def _reference(slots):
    ps = plans_from(slots, S.RECOMMENDED_PLAN)
    p = ps[0]
    if p['missing']:
        p = dict(S.plan_of('ask', p['sites'], 35), missing=False, assumed=True)
    return p


def _plan_reading(p, slots):
    if p.get('assumed'):
        return plan_name(p) + ' (fee not stated, so ₹35 is used)'
    return plan_name(p) + ('' if 'plans' in slots or 'fee' in slots else ' (not stated, so the recommended pilot is used)')


def rider(lab, t, slots, q):
    outlook = _outlook(slots)
    if outlook == 'Optimistic':
        return clarify('Rider cost can be tested in these cases.', [(f'What happens if rider costs rise ₹{slots.get("amount", 5):g} in the {c} case?',) * 2 for c in CASES[:3]])
    x = slots.get('amount')
    base_pay = float((lab.base.riders / lab.base.orders).iloc[0])
    if x is None and 'percent' in slots:
        x = round(base_pay * slots['percent'] / 100, 2)
    if x is None and re.search(r'\bdoubl', t):
        x = base_pay
    if x is None and re.search(r'\b(absorb|carry|afford|room|cope|bear|maximum|limit)\b', t) and outlook in ('Expected', 'Moderate', 'Cautious', 'Severe'):
        p = _reference(slots)
        bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(clean(p)) else None)
        if bad or slots.get('city'):
            return bad or decline('This limit is worked out for all four cities together. Ask again without the city.', ['How much extra rider cost can the pilot absorb?'])
        rows, room = R.rider_cost(lab.base, clean(p), outlook) if S.is_changed(clean(p)) else (None, None)
        if room is None:
            return Reply('answer', f'None: {plan_name(p)} is already below zero in the {outlook} case, even without extra rider cost', [SIMULATED], limits=[f'The ₹{base_pay:.0f} rider pay per order is already in the result.'],
                         reading={'Question type': 'Room for higher rider cost', 'Reference plan': _plan_reading(p, slots), 'Planning case': outlook}, source=source('risk', 'All four cities, night orders', 'Contribution without extra cost ÷ orders.'), follow=['What does the recommended pilot earn?'], topic='rider')
        d = rows.reset_index()[['extra', 'scenario', 'orders', 'break_even']].rename(columns={'scenario': 'contribution'})
        return Reply('answer', f'Up to {rs(down(room, 2), 2)} more per order, before contribution reaches zero in the {outlook} case', [SIMULATED], [f'{plan_name(p)} projects {pm(d.contribution[0])} with no extra cost.'], 'Agree rider pay before the pilot: this is a small margin.' if room < 10 else '',
                     [f'On top of the ₹{base_pay:.0f} rider pay per order already in every result.', 'Orders are held constant.'], d, [('extra', 'Change in cost per order', 'signed0'), ('contribution', 'Contribution, 4 weeks', 'signed'), ('orders', 'Orders', 'count'), ('break_even', 'Orders to break even', 'count')], None,
                     {'Question type': 'Room for higher rider cost', 'Reference plan': _plan_reading(p, slots), 'Planning case': outlook}, source=source('risk', 'All four cities, night orders', 'Contribution without extra cost ÷ orders.'), follow=['What happens if rider costs increase by ₹5?', 'What could invalidate the recommended pilot?'], file='rider_cost_room', topic='rider')
    if x is None:
        return clarify('By how much per order? Rider pay is ₹58 per order today.', [(f'What happens if rider costs rise ₹{k} per order?',) * 2 for k in (2, 5, 10)], topic='rider')
    to = re.search(rf'\bto\s*{RS}?\s*{x:g}\b', t)
    if to and x >= 30:
        x = round(x - base_pay, 2)
    elif slots.get('way') == 'down':
        x = -x
    if abs(x) > 58:
        return clarify('That is more than the whole ₹58 rider pay per order. Which change per order did you mean?', [(f'What happens if rider costs rise ₹{k} per order?',) * 2 for k in (2, 5, 10)], topic='rider')
    p = _reference(slots)
    bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(clean(p)) else None)
    if bad:
        return bad
    city = slots.get('city', [None])
    if len(city) > 1:
        return clarify('Which city should I show?', [(f'What happens if rider costs rise ₹{x:g} in {c}?',) * 2 for c in city])
    city = city[0]

    inside = R.conditions(outlook)['extra']
    if inside and x > 0 and not re.search(r'\bin\s*(all|total)\b', t) and S.is_changed(clean(p)):
        code = ''.join(map(str, p['sites'])) + (' under the existing delivery-fee policy' if p['fee'] is None else ' with free delivery' if p['fee'] == 0 else f' at a ₹{p["fee"]} fee')
        return clarify(f'The {outlook} case already includes {rs(inside, 2 if inside % 1 else 0)} extra rider cost per order. Which total should I test?', [(f'{rs(k, 2 if k % 1 else 0)} per order {words}', f'What happens to {code} if rider costs rise ₹{k:g} in total in the {outlook} case{f" in {city}" if city else ""}?') for k, words in ((inside + x, f'in total: the case and your {rs(x, 2 if x % 1 else 0)}'), (x, 'in total: yours replaces the case'))], topic='rider')
    own = R.conditions(outlook)['extra']                   # extra cost already inside the case: 0 in Expected
    if own and not S.is_changed(clean(p)):
        return clarify('For the current operation I can test rider cost in the Expected case only. Which one should I use?', [('Current operation, Expected', f'What happens to the current operation if rider costs {"rise" if x > 0 else "fall"} ₹{abs(x):g}?'),
                       (f'Recommended pilot, {outlook}', f'What happens to the recommended pilot if rider costs {"rise" if x > 0 else "fall"} ₹{abs(x):g} in the {outlook} case?')])

    def result(amount):
        if amount < 0:                                     # the engine takes no negative cost: add the saving to the result without extra cost
            r = result(0.0)
            saved = r['variable'] - amount * r['orders']
            return {**r, 'variable': saved, 'scenario': r['scenario'] - amount * r['orders'], 'break_even': S.calculate_break_even(r['fixed'], saved / r['orders'])}
        run = R.stress(lab.base, clean(p), {**R.conditions(outlook), 'extra': float(amount)}, outlook) if S.is_changed(clean(p)) else S.run(lab.base, dict(clean(p), rider=amount), outlook)
        return S.totals(run[run.city == city] if city else run)
    now, then = result(own), result(x)
    steps = sorted({0.0, float(own), float(x), *([2.0, 5.0, 10.0] if x > 0 else [-2.0, -5.0, -10.0])}, key=abs)
    rows = []
    for k in steps:
        r = result(k)
        rows.append({'extra': k, 'contribution': r['scenario'], 'orders': r['orders'], 'break_even': r['break_even']})
    room = F.risk_limits(now)['max_cost'] if now['scenario'] > 0 and not own else None
    where = f' in {city}' if city else ''
    plan_ = 'recommended pilot' if S.same({**clean(p), 'preset': ''}, {**S.RECOMMENDED_PLAN, 'preset': ''}) else plan_name(p)
    the = 'the ' if plan_ == 'recommended pilot' else ''
    if own:
        head = f'In the {outlook} case {the}{plan_}{where} would give {pm(then["scenario"])} over 4 weeks with ₹{abs(x):g} {"more" if x > 0 else "less"} rider cost per order'
        ev = [f'The case already includes {rs(own, 2)} of extra cost per order and gives {pm(now["scenario"])}. Your ₹{x:g} replaces it.'.replace('₹-', '−₹')]
    else:
        head = f'{the.capitalize()}{plan_}{where} would go from {pm(now["scenario"])} to {pm(then["scenario"])} contribution over 4 weeks'
        ev = [f'₹{abs(x):g} {"more" if x > 0 else "less"} on each of {then["orders"]:,.0f} orders {"costs" if x > 0 else "saves"} {rs(abs(then["scenario"] - now["scenario"]))}.']
    if room is not None and x > 0:
        ev.append(f'The plan can carry up to {rs(down(room, 2), 2)} more per order before it reaches zero.')
    say = ('That is more than the plan can absorb: agree rider pay before the pilot, and stop if it drifts above this level.' if now['scenario'] > 0 > then['scenario'] else
           'The plan would still cover its costs.' if then['scenario'] >= 0 else 'The plan loses money with or without this change.')
    lim = [f'The ₹{base_pay:.0f} rider pay per order is already in every result. This amount is on top of it' + ('.' if outlook == 'Expected' else f', and it replaces the extra cost already inside the {outlook} case, so nothing is counted twice.')]
    if sum(p['sites']) != 16 and p['fee'] == 35:
        lim.append(UNTESTED)
    return Reply('answer', head, [SIMULATED, ASSUMED], ev, say, lim + ['Orders are held constant: the model does not assume that pay changes demand or speed.'], pd.DataFrame(rows),
                 [('extra', 'Change in cost per order', 'signed0'), ('contribution', 'Contribution, 4 weeks', 'signed'), ('orders', 'Orders', 'count'), ('break_even', 'Orders to break even', 'count')],
                 dict(kind='bars', x='extra', y='contribution', label='Contribution, 4 weeks (₹)', color='sim', prefix='₹'),
                 {'Question type': 'What-if on rider cost', 'Reference plan': _plan_reading(p, slots), 'Planning case': outlook + ('' if slots.get('cases') else ' (not stated)'), 'Change': f'{pm(x, 0 if x == int(x) else 2)} per order, on top of ₹{base_pay:.0f}', 'City': city or 'All four cities'},
                 source=source('risk', city or 'All four cities, night orders', 'Contribution after the change − contribution before it, with orders unchanged.'),
                 follow=['And under Moderate Downside?', 'What happens if deliveries take two minutes longer?', 'What could invalidate the recommended pilot?'], file='rider_cost_what_if', topic='rider')


def conditions_change(lab, t, slots, q, what):
    """One assumption of a plan set by the user: demand, orders kept after closures or at the fee, or closed-store cost saved."""
    p, outlook = _reference(slots), _outlook(slots)
    if outlook == 'Optimistic':
        outlook = 'Expected'
    city = slots.get('city')
    if city and (what != 'closure' or 'plans' not in slots or min(p['sites']) == 3 == max(p['sites'])):
        return decline('This assumption is set for all four cities together. Ask again without the city.', ['What happens if demand falls 10%?'])
    c = R.conditions(outlook)
    pct = slots.get('percent')
    lost = slots.get('lost', False)
    if what == 'demand' and pct is not None and 'way' not in slots:
        return clarify(f'Up or down by {pct:g}%?', [(f'Demand falls {pct:g}%', f'What happens if demand falls {pct:g}%?'), (f'Demand rises {pct:g}%', f'What happens if demand rises {pct:g}%?')])
    if pct is not None and not 0 <= pct <= 100 and what != 'demand':
        return clarify('A share must be between 0% and 100%. Which share did you mean?')
    if what == 'demand':
        m = re.search(r'\b(\d{4,5})\b(?=\s*(?:night\s*)?orders)|\bdemand\s*(?:is|of|=|to|falls\s*to|drops\s*to|rises\s*to)\s*(\d{4,5})\b', t)
        value = float(m.group(1) or m.group(2)) if m else c['demand'] * (1 + (-1 if slots['way'] == 'down' else 1) * pct / 100)
        if not 1000 <= value <= 40000:
            return clarify('That is far outside the recorded demand of about 14,000 orders in four weeks. Which volume did you mean?')
        key, words, was = 'demand', f'{value:,.0f} orders in the market instead of {c["demand"]:,.0f}', c['demand']
    elif what == 'closure':
        value = 1 - pct / 100 if lost else pct / 100
        key, words, was = 'keep', f'{value:.1%} of orders stay where a store closes, instead of {c["keep"]:.0%}', c['keep']
        if min(p['sites']) == 4:
            return clarify('No store closes in that operating plan, so this has no effect. Which operating plan should I use?', [('3 stores per city, ₹35 fee', f'What if {pct:g}% of orders {"are lost" if lost else "stay"} after closures with 3333 at a ₹35 fee?')])
    elif what == 'saving':
        value, key = pct / 100, 'avoid'
        words, was = f'{value:.0%} of closed-store cost is really saved, instead of {c["avoid"]:.0%}', c['avoid']
    else:
        value = 1 - pct / 100 if lost else pct / 100
        if p['fee'] in (0, 25, None):
            return clarify('Which fee do you mean? The share of orders that stay is an assumption for ₹35 or for an untested fee.', [(f'₹35, {value:.0%} stay', f'What if {100 * value:g}% of orders stay with 3333 at a ₹35 fee?')])
        if p['fee'] != 35:
            return plan(lab, t, {**slots, 'response': value, 'plans': [(p['sites'], p['fee'], True)], 'fee': p['fee']}, q)
        key, words, was = 'response', f'{value:.1%} of orders stay at the ₹35 fee, instead of {c["response"]:.0%}', c['response']
    bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(clean(p)) else None)
    if bad:
        return bad
    before, after = S.totals(R.stress(lab.base, clean(p), c, outlook)), S.totals(R.stress(lab.base, clean(p), {**c, key: value}, outlook))
    x, k = lab.pilot
    pilot = S.same({**clean(p), 'preset': ''}, {**S.RECOMMENDED_PLAN, 'preset': ''}) and outlook == 'Expected'
    limit = {'demand': f'With all else at plan, the pilot needs about {math.ceil(k["orders_limit"]):,} orders a night.', 'closure': f'With all else at plan, the pilot can lose up to {down(100 * k["closure_limit"]):.1f}% of orders to closures.',
             'saving': f'With all else at plan, at least {math.ceil(100 * k["saving_limit"])}% of closed-store cost must be saved.', 'response': f'With all else at plan, at least {up(100 * k["fee_limit"]):.1f}% of orders must stay at ₹35.'}[what]
    d = pd.DataFrame([{'case': 'As planned', 'value': was, 'contribution': before['scenario'], 'orders': before['orders'], 'break_even': before['break_even']}, {'case': 'Your assumption', 'value': value, 'contribution': after['scenario'], 'orders': after['orders'], 'break_even': after['break_even']}])
    say = 'The plan would no longer cover its costs.' if before['scenario'] >= 0 > after['scenario'] else 'The plan would still cover its costs.' if after['scenario'] >= 0 else 'The plan loses money in both cases.'
    return Reply('answer', f'{plan_name(p)}: {pm(after["scenario"])} over 4 weeks, instead of {pm(before["scenario"])}', [SIMULATED, ASSUMED], [f'Your assumption: {words}.'] + ([limit] if pilot else []), say,
                 [ONE_AT_A_TIME if pilot else 'Only this assumption moves. All others stay as in the case.', *([UNTESTED] if p['fee'] == 35 else [])], d,
                 [('case', 'Case', 'text'), ('value', 'Value used', 'count' if what == 'demand' else 'pct1'), ('contribution', 'Contribution, 4 weeks', 'signed'), ('orders', 'Orders', 'count'), ('break_even', 'Orders to break even', 'count')],
                 None, {'Question type': 'What-if on one assumption', 'Reference plan': _plan_reading(p, slots), 'Planning case': outlook, 'Change': words},
                 source=source('risk', 'All four cities, night orders', 'Your value replaces the one in the planning case. It is not added on top.'), follow=['What could invalidate the recommended pilot?', 'Which plan performs best under Moderate Downside?'], file='assumption_what_if', topic=what)


def set_up(r):
    return f'{sum(r.sites)} stores ({S.describe_stores(r.sites)}) · {F.FEE_NAME[r.fee]}'


def _grid_row(name, r):
    return {'choice': name, 'set_up': set_up(r), 'expected': r.expected, 'moderate': r.moderate, 'cautious': r.cautious, 'severe': r.severe, 'of_peak': r.of_peak, 'above': ', '.join(r.above) or 'None'}


GRID_COLUMNS = [('choice', 'Choice', 'text'), ('set_up', 'Operating plan', 'text'), ('expected', 'Expected', 'signed'), ('moderate', 'Moderate', 'signed'), ('cautious', 'Cautious', 'signed'), ('severe', 'Severe', 'signed'), ('of_peak', 'Busiest hour vs historical peak workload', 'pct0'),
                ('above', 'Above historical peak workload', 'text')]


def best(lab, t, slots, q):
    """Best plan in a case: money alone, then only set-ups whose stores stay within their usual peak."""
    d, c = lab.grid, _outlook(slots)
    if not slots.get('cases') and re.search(r'\b(weak|weaker|low|lower|poor|falls?|drops?|bad|uncertain|slow\w*)\b', t):
        return clarify('Which planning case should I use?', [(x, f'Which plan performs best in the {x} case?') for x in ('Moderate', 'Cautious', 'Severe')], topic='best')
    k = c.lower()
    top, inside = d.loc[d[k].idxmax()], d[d.within]
    safe = inside.loc[inside[k].idxmax()]
    good = d[d.passes]
    pilot = d[[S.same(S.plan_of('', a, b), {**S.RECOMMENDED_PLAN, 'preset': ''}) for a, b in zip(d.sites, d.fee)]].iloc[0]
    both = int((good.moderate > 0).sum())
    keep = [('Best on money alone', top), ('Best with stores within their historical peak workload', safe)]
    if (safe.sites, safe.fee) != (pilot.sites, pilot.fee):
        keep.append(('Recommended pilot', pilot))
    keep.append(('Change nothing', d[d.unchanged].iloc[0]))
    rows = pd.DataFrame([_grid_row(n, r) for n, r in keep])
    word = {'Moderate': 'a moderate downside'}.get(c, f'the {c} case')
    head = f'In {word}, {set_up(safe)} is best among operating plans that keep stores within their historical peak workload: {pm(safe[k])}. On money alone it is {set_up(top)}: {pm(top[k])}'
    ev = [f'The money-only leader would run its busiest stores at {top.of_peak:.0%} of the historical peak workload, so it is not a workable choice on this evidence.',
          (f'No operating plan of the {len(d):,} is within the historical peak workload, positive in Expected and positive in Moderate at the same time.' if not both else f'{both} operating plans are within the historical peak workload and positive in both Expected and Moderate.')]
    say = ('No plan offers a safe fallback: if a moderate downside looks likely, wait or limit the pilot.' if not both and c != 'Expected' else 'The recommended pilot leads the operating plans that pass both checks. It is a pilot, not a rollout, because the margin is thin.' if c == 'Expected' else '')
    return Reply('answer', head, [SIMULATED], ev, say, [NOT_CAPACITY, FEW_STORES, f'{len(d):,} operating plans were compared: 1 to 4 stores per city at four fees. Counts of operating plans are not chances of success.'], rows, GRID_COLUMNS, None,
                 {'Question type': 'Best plan', 'Planning case': c + ('' if slots.get('cases') else ' (not stated)'), 'Ranking': 'Highest contribution, first without and then with the workload check'},
                 source=source('risk', f'{len(d):,} operating plans, all four cities', 'Every operating plan simulated in full under the case, then ranked by contribution. No score is used.'),
                 follow=['Why recommend 3333 instead of 3223?', 'How many plans stay positive in Moderate and within the historical peak workload?', 'What does Moderate Downside assume?'], file='best_plans', topic='best')


def compare(lab, t, slots, q):
    """Two or more plans side by side: money in four cases and workload by city."""
    ps = plans_from(slots)
    if len(ps) < 2:                                        # "what about 2222?" after a comparison: one plan named, so set it against the pilot
        if not ps or S.same({**clean(ps[0]), 'preset': '', 'fee': 35}, {**S.RECOMMENDED_PLAN, 'preset': ''}):
            return clarify('Which two plans should I compare?', [('Pilot and today', 'Compare the pilot with the current operation'), ('Pilot and 10 stores', 'Why recommend 3333 instead of 3223?')])
        ps = plans_from({'plans': [([3] * 4, 35, True)]}) + ps
    assumed = [p for p in ps if p['missing']]
    ps = [dict(clean(p), fee=35) if p['missing'] else clean(p) for p in ps][:4]
    for p in ps:
        bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(p) else None)
        if bad:
            return bad
    c = R.as_rows(lab.base, ps)
    rows = pd.DataFrame([{'plan': plan_name(p), **{o: getattr(r, o) for o in ('expected', 'moderate', 'cautious', 'severe')}, 'of_peak': r.of_peak, 'above': ', '.join(r.above) or 'None'} for p, r in zip(ps, c.itertuples())])
    a, b = ps[0], ps[1]
    x, y = rows.iloc[0], rows.iloc[1]
    rec = next((i for i, p in enumerate(ps) if S.same({**p, 'preset': ''}, {**S.RECOMMENDED_PLAN, 'preset': ''})), None)
    ev, busy = [], {}
    for i, p in enumerate(ps):
        w = F.workload(S.run(lab.base, p))
        over = w[w.status != 'Within historical peak workload']
        busy[i] = over
        if len(over):
            ev.append(f'{plan_name(p)}: ' + ', '.join(f'{r.city} at {r.of_peak:.0%} of its historical peak workload ({r.busiest:.1f} orders an hour per store against {r.usual_peak:g})' for r in over.itertuples()) + '.')
    lead = rows.expected.idxmax()
    gap = abs(x.expected - y.expected)
    asked = _outlook(slots)
    k = asked.lower() if asked.lower() in rows else 'expected'          # the case the question names, or Expected
    if rec is not None and len(ps) == 2:
        other = 1 - rec
        o = rows.iloc[other]
        p = rows.iloc[rec]
        if k == 'expected' and o.expected > p.expected and len(busy[other]) and not len(busy[rec]):
            head = f'The recommended operating plan keeps every city within its historical peak workload. The alternative projects {rs(o.expected - p.expected)} more, but {words_of(busy[other].city)} would run above theirs'
            say = 'This trades money for lower operating risk. The higher figure is only real if busier stores can keep up, and that has not been tested.'
        else:
            head = f'The recommended operating plan projects {pm(p[k])} against {pm(o[k])} in the {k.title()} case'
            say = 'It is also within the historical peak workload in every city.' if not len(busy[rec]) else ''
    else:
        head = f'{rows.plan[lead]} projects more in the Expected case, by {rs(gap)}' if len(ps) == 2 else f'{rows.plan[lead]} projects the most in the Expected case: {pm(rows.expected[lead])}'
        say = 'Check workload before money: a plan above its historical peak workload may not keep its orders.' if any(len(v) for v in busy.values()) else 'All of these keep stores within their historical peak workload.'
    ev.insert(0, f'Moderate downside: ' + ', '.join(f'{pm(v)}' for v in rows.moderate) + ', in the order shown.')
    if rec is not None and len(ps) == 2:
        fewer, more = (a, b) if sum(a['sites']) < sum(b['sites']) else (b, a)
        v = R.switch_point(lab.base, fewer, more, 'closure') if any(m < n for m, n in zip(fewer['sites'], more['sites'])) and fewer['fee'] == more['fee'] else None
        if v:
            ev.append(f'The lead reverses if fewer than about {v:.0%} of orders stay in {words_of(c_ for c_, m, n in zip(CITIES, fewer["sites"], more["sites"]) if m < n)}, where the smaller plan closes more stores (the plan assumes 95%).')
    lim = [NOT_CAPACITY] + ([FEW_STORES] if any(min(p['sites']) < 3 for p in ps) else []) + ([UNTESTED] if any(p['fee'] == 35 for p in ps) else [])
    return Reply('answer', head, [SIMULATED], ev, say, lim, rows, [('plan', 'Plan', 'text'), ('expected', 'Expected', 'signed'), ('moderate', 'Moderate', 'signed'), ('cautious', 'Cautious', 'signed'), ('severe', 'Severe', 'signed'), ('of_peak', 'Busiest hour vs historical peak workload', 'pct0'), ('above', 'Above historical peak workload', 'text')],
                 None, {'Question type': 'Plan comparison', 'Plans': '; '.join(plan_name(p) for p in ps), 'Delivery fee': '₹35 used where no fee was stated' if assumed else 'As stated', 'Planning case': 'All four shown'},
                 source=source('risk', 'All four cities, night orders, 4 weeks', 'Each plan simulated in full in each case. Workload = average busiest hour against the busiest 5% of past store-hours.'),
                 follow=['When would 3223 be better than 3333?', 'Which plan performs best under Moderate Downside?', 'What could invalidate the recommended pilot?'], file='plan_comparison', topic='compare')


def why_plan(lab, t, slots, q):
    """Why the pilot is recommended, or why a named plan is or is not."""
    ps = [p for p in plans_from(slots) if not S.same({**clean(p), 'preset': '', 'fee': 35}, {**S.RECOMMENDED_PLAN, 'preset': ''})]
    if ps:
        return compare(lab, t, {**slots, 'plans': [([3] * 4, 35, True), *[(p['sites'], p['fee'], not p['missing']) for p in ps]], 'fee': None if slots.get('fee') is None else slots['fee']}, q)
    d = lab.grid
    good = d[d.passes]
    x, k = lab.pilot
    r = good.iloc[0]
    today = S.totals(S.run(lab.base, S.TODAY_PLAN))
    fee_only, stores_only_ = S.totals(S.run(lab.base, S.plan_of('', '4444', 35))), S.totals(S.run(lab.base, S.plan_of('', '3333', 25)))
    rows = pd.DataFrame([{'plan': 'Change nothing', 'expected': today['scenario']}, {'plan': '16 stores, ₹35 fee', 'expected': fee_only['scenario']}, {'plan': '3 stores per city, ₹25 fee', 'expected': stores_only_['scenario']}, {'plan': '3 stores per city, ₹35 fee', 'expected': x['scenario']}])
    alone = 'Neither a higher fee nor fewer stores is enough alone; together the projection turns positive.' if max(fee_only['scenario'], stores_only_['scenario']) < 0 < x['scenario'] else ''
    return Reply('answer', f'3 stores per city at a ₹35 fee has the highest expected result ({pm(r.expected)}) of the {len(good)} operating plans that pass both checks', [SIMULATED],
                 [f'The two checks: a positive expected contribution, and no city above its historical peak workload. {len(good)} of {len(d):,} operating plans pass.', alone, f'₹35 is a modelled fee. ₹25 is the only paid fee tested on customers, and the study records no reason for choosing ₹35.'],
                 'It is a controlled pilot and not a rollout: ' + f'orders are only {x["orders"] / x["break_even"] - 1:.1%} above break-even, and a moderate downside gives {pm(r.moderate)}.', [UNTESTED, NOT_CAPACITY], rows,
                 [('plan', 'Operating plan', 'text'), ('expected', 'Expected, 4 weeks', 'signed')], dict(kind='bars', x='plan', y='expected', label='Expected contribution, 4 weeks (₹)', color='sim'), {'Question type': 'Reason for the recommendation', 'Plan': plan_name(S.RECOMMENDED_PLAN), 'Planning case': 'Expected'},
                 source=source('risk', f'{len(d):,} operating plans, all four cities', 'Two pass-or-fail checks, then the highest expected contribution. No score is used.'), follow=['Why recommend 3333 instead of 3223?', 'What could invalidate the recommended pilot?', 'Which plan performs best under Moderate Downside?'], file='why_this_plan', topic='why_plan')


def reject(lab, t, slots, q):
    ps = plans_from(slots)
    if not ps:
        return screen(lab, t, slots, q)
    p = dict(clean(ps[0]), fee=35) if ps[0]['missing'] else clean(ps[0])
    bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(p) else None)
    if bad:
        return bad
    d = R.as_rows(lab.base, [p])
    limits = R.rules(d)
    left = R.screen(d, limits)[1]
    r = d.iloc[0]
    w = F.workload(S.run(lab.base, p))
    over = w[w.status != 'Within historical peak workload']
    why = []
    if r.expected <= 0:
        why.append(f'it is projected to lose {rs(abs(r.expected))} in the Expected case')
    if len(over):
        why.append(f'{words_of(over.city)} would run above {"its" if len(over) == 1 else "their"} historical peak workload')
    if len(left):
        head = f'{plan_name(p)} was not rejected: it passes both checks'
        ev = [f'Expected: {pm(r.expected)}. Busiest hour: {r.of_peak:.0%} of the historical peak workload.']
        first = lab.grid[lab.grid.passes].iloc[0]
        if first.expected > r.expected + .5:
            ev.append(f'It is not the recommendation because {set_up(first)} projects more ({pm(first.expected)}) and passes the same checks.')
    else:
        head = f'{plan_name(p)} fails: ' + ', and '.join(why)
        ev = [f'Expected: {pm(r.expected)}. Moderate downside: {pm(r.moderate)}.'] + [f'{x.city}: {x.busiest:.1f} orders an hour per store in the busiest hour, against a historical peak workload of {x.usual_peak:g}.' for x in over.itertuples()]
    return Reply('answer', head, [SIMULATED], ev, 'A failed workload check means the plan is unproven, not impossible.' if len(over) else '', [NOT_CAPACITY] + ([FEW_STORES] if min(p['sites']) < 3 else []), w[['city', 'stores', 'busiest', 'usual_peak', 'highest', 'of_peak', 'status']], WORK_COLUMNS, None,
                 {'Question type': 'Why a plan was rejected', 'Operating plan': plan_name(p) + (' (fee not stated, so ₹35 is used)' if ps[0]['missing'] else ''), 'Checks': 'Positive in Expected; within the historical peak workload in every city'},
                 source=source('risk', 'All four cities, night orders', 'The two standard checks of plan screening.'), follow=['How many operating plans pass both checks?', 'Which plan performs best under Moderate Downside?'], file='plan_check', topic='reject')


def screen(lab, t, slots, q):
    """Management constraints in words, applied with resilience.rules. States every limit that was understood."""
    d = lab.grid
    has = lambda p: bool(re.search(p, t))
    positive = [c for c in slots.get('cases', []) if c in ('Expected', S.MODERATE, 'Cautious')]
    if 'Severe' in slots.get('cases', []) or 'Optimistic' in slots.get('cases', []):
        return clarify('A plan can be required to stay positive in Expected, Moderate or Cautious. Which one?', [(f'How many plans stay positive in {c} and within the historical peak workload?',) * 2 for c in ('Expected', 'Moderate', 'Cautious')])
    ignore = has(r'\b(ignor\w+|without|regardless\s*of)\b.{0,20}\b(peak|workload)')
    asked_peak = has(r'\bpeaks?\b|\bworkload\b|\bbusy\b|\bcapacity\b')
    peak = not ignore and (asked_peak or not positive)
    room = slots.get('amount', 0) if has(r'\babsorb|\bcarry|\brider|\bextra\b') else 0
    m = re.search(rf'\blos\w+\b.{{0,30}}?{RS}?\s*(\d+(?:\.\d+)?)\s*(lakhs?|l\b|k\b|thousand)?', t)
    max_loss = float(m.group(1)) * (1e5 if (m.group(2) or '').startswith('l') else 1e3 if m.group(2) else 1) if m and has(r'\b(max\w*|most|limit|no\s*more|cap|less\s*than|below|under)\b') else None
    minimum = slots['percent'] / 100 if 'percent' in slots and has(r'\bon[\s-]*time\b') else None
    only_peak = asked_peak and not ignore and not positive and not has(r'\bpositive|\bcontribution|\bmoney|\bprofit|\bpass|\bchecks?\b|\bboth\b|\bvalid|\brecommend') and max_loss is None and not room and minimum is None
    chosen = dict(peak=peak, positive=positive or ([] if only_peak else ['Expected']), max_loss=max_loss, room=room, minimum=minimum, delay=int(slots.get('minutes', 0)) if minimum else 0)
    rules = R.rules(d, **chosen)
    stages, left, _ = R.screen(d, rules)
    text = '; '.join(n[0].lower() + n[1:] for n, *_ in stages[1:])
    rows = pd.DataFrame([{'limit': a, 'removed': gone, 'left': n} for a, n, gone in stages])
    default = ' Neither limit was named, so the two standard checks are used.' if not positive and not asked_peak and max_loss is None and not room and minimum is None else ''
    ev = []
    if len(left):
        b = left.iloc[0]
        ev.append(f'The highest expected result among them is {set_up(b)}: {pm(b.expected)} in Expected, {pm(b.moderate)} in Moderate.')
        head = f'{len(left):,} of {len(d):,} operating plans meet these limits'
    else:
        name, last = R.nearest(d, rules)
        b = last.loc[last.expected.idxmax()]
        ev.append(f'The last {len(last):,} fail on: {name[0].lower() + name[1:]}. The strongest of them is {set_up(b)}: {pm(b.expected)} in Expected, {pm(b.moderate)} in Moderate.')
        head = f'None of the {len(d):,} operating plans meets all of these limits'
    if re.search(r"\b(not|n't|cannot|never)\s*(pass|meet|satisfy|qualify)\b|\bfail\w*\b|\bviolat\w+|\bnot\s*(within|under|below|positive|profitable)\b|\b(above|over|exceed\w*|beyond|outside)\b.{0,24}\bpeak", t):
        head = f'{len(d) - len(left):,} of {len(d):,} operating plans do not meet these limits. {len(left):,} do'
    return Reply('answer', head, [SIMULATED], ev, 'Relax a limit, or keep the current operation while more is learned.' if left.empty else 'Passing makes a plan worth a pilot. It does not prove it.',
                 ['This counts operating plans. It is not a chance of success.', NOT_CAPACITY], rows, [('limit', 'Limit, in order', 'text'), ('removed', 'Removed', 'count'), ('left', 'Left', 'count')], None,
                 {'Question type': 'Plans that meet limits', 'Limits used': text + '.' + default}, source=source('risk', f'{len(d):,} operating plans: 1 to 4 stores per city at four fees', 'Limits are applied one after the other. No score is used.'),
                 follow=['Which plan performs best under Moderate Downside?', 'How many plans stay positive in Moderate and within the historical peak workload?', 'Why recommend 3333 instead of 3223?'], file='plan_limits_count', topic='screen')


WORK_COLUMNS = [('city', 'City', 'text'), ('stores', 'Open stores', 'int'), ('busiest', 'Busiest hour, orders per store', 'one'), ('usual_peak', 'Historical peak workload', 'one'), ('highest', 'Highest recorded', 'one'), ('of_peak', 'Of historical peak workload', 'pct0'), ('status', 'Check', 'text')]


def workload(lab, t, slots, q):
    p, o = _reference(slots), _outlook(slots)
    bad = _bad_plan(p) or (_needs_response(lab, p) if S.needs_input(clean(p)) else None)
    if bad:
        return bad
    w = F.workload(S.run(lab.base, clean(p), o))
    city = slots.get('city')
    w = w[w.city.isin(city)] if city else w
    over = w[w.status != 'Within historical peak workload']
    top = w.loc[w.of_peak.idxmax()]
    head = (f'{words_of(over.city)} would run above {"its" if len(over) == 1 else "their"} historical peak workload' if len(over) else f'No city goes above its historical peak workload' if not city else f'{words_of(w.city)} stays within the historical peak workload') + f'. {top.city} is highest, at {top.of_peak:.0%}'
    return Reply('answer', head, [SIMULATED], [f'{r.city}: {r.busiest:.1f} orders an hour per store in the average busiest hour, historical peak workload {r.usual_peak:g}, highest recorded {r.highest:.0f}.' for r in w.itertuples()][:2 if len(w) > 2 else None],
                 'Test busier stores in a pilot before relying on them.' if len(over) else 'Single nights can still be busier than the average used here.', ['No store capacity has been measured. ' + NOT_CAPACITY, 'Past data cannot show whether delivery times would hold with fewer stores.'],
                 w[['city', 'stores', 'busiest', 'usual_peak', 'highest', 'of_peak', 'status']], WORK_COLUMNS, dict(kind='bars', x='city', y='of_peak', label='Busiest hour, % of historical peak workload', scale=100, color='sim'),
                 {'Question type': 'Store workload', 'Operating plan': _plan_reading(p, slots), 'Planning case': o, 'City': ', '.join(city) if city else 'All four cities'},
                 source=source('scenario', 'Night orders per open store per hour', 'Average busiest hour of the plan against the busiest 5% of recorded store-hours.'), follow=['Why recommend 3333 instead of 3223?', 'What could invalidate the recommended pilot?'], file='store_workload', topic='workload')


def switch(lab, t, slots, q):
    ps = [dict(clean(p), fee=35) if p['missing'] else clean(p) for p in plans_from(slots)]
    ps = [p for p in ps if not S.same({**p, 'preset': ''}, {**S.RECOMMENDED_PLAN, 'preset': ''})]
    other = ps[0] if ps else S.plan_of('', '3223', 35)
    bad = _bad_plan(other) or (_needs_response(lab, other) if S.needs_input(other) else None)
    if bad:
        return bad
    rec = clean(S.RECOMMENDED_PLAN)
    fewer, more = (other, rec) if sum(other['sites']) < sum(rec['sites']) else (rec, other)
    lead = S.totals(S.run(lab.base, rec))['scenario'] - S.totals(S.run(lab.base, other))['scenario']
    a = S.assumptions('Expected')
    rows = []
    for key, label, now, unit in (('closure', 'Demand retained where more stores close', a.retention, 'pct'), ('response', 'Demand retained at the ₹35 fee', a.response35, 'pct'), ('avoid', 'Closed-store cost saved', a.avoidable, 'pct'), ('demand', 'Night orders in 4 weeks', a.demand, 'n'), ('extra', 'Extra cost per order', a.extra, 'rs')):
        if key == 'closure' and not any(m < n for m, n in zip(fewer['sites'], more['sites'])):
            continue
        v = R.switch_point(lab.base, fewer, more, key)
        show = {'pct': lambda x: f'{100 * x:.1f}%', 'n': lambda x: f'{x:,.0f}', 'rs': lambda x: rs(x, 2)}[unit]
        rows.append({'assumption': label, 'plan_assumes': show(now), 'reverses_at': 'Does not reverse' if v is None else ('below ' if v < now else 'above ') + show(v)})
    d = pd.DataFrame(rows)
    moves = d[d.reverses_at != 'Does not reverse']
    first = moves.iloc[0] if len(moves) else None
    ahead = 'recommended pilot' if lead >= 0 else plan_name(other)
    now_ = f'on money alone, {"the " if lead >= 0 else ""}{ahead} is ahead by {rs(abs(lead))} in the Expected case'
    head = f'The order changes if {first.assumption[0].lower() + first.assumption[1:]} goes {first.reverses_at} (plan: {first.plan_assumes}). Until then, {now_}' if first is not None else now_[0].upper() + now_[1:]
    ev = [f'The lead reverses if {r.assumption[0].lower() + r.assumption[1:]} goes {r.reverses_at} (plan: {r.plan_assumes}).' for r in list(moves.itertuples())[1:]] or ['No other single assumption reverses this within the range tested.']
    over = S.totals(S.run(lab.base, other))['above_peak']
    say = f'The reason not to choose it is workload, not money: {words_of(over)} would run above the historical peak workload.' if over and lead < 0 else ''
    return Reply('answer', head, [SIMULATED], ev, say, [FEW_STORES, 'One assumption moves; all others stay as in the Expected case.'], d, [('assumption', 'Assumption', 'text'), ('plan_assumes', 'Expected case assumes', 'text'), ('reverses_at', 'Order reverses', 'text')], None,
                 {'Question type': 'When the order of two plans changes', 'Plans': f'{plan_name(rec)}; {plan_name(other)}', 'Planning case': 'Expected'}, source=source('risk', 'All four cities, night orders', 'The value of one assumption at which both plans give the same contribution.'),
                 follow=['Why recommend 3333 instead of 3223?', 'Which plan performs best under Moderate Downside?'], file='switching_points', topic='switch')


def invalidate(lab, t, slots, q):
    ps = plans_from(slots)
    if ps and not S.same({**clean(ps[0]), 'fee': 35, 'preset': ''}, {**S.RECOMMENDED_PLAN, 'preset': ''}):
        return plan(lab, t, slots, q)
    x, k = lab.pilot
    m = S.totals(S.run(lab.base, S.RECOMMENDED_PLAN, S.MODERATE))
    ontime = R.on_time(0)
    d = pd.DataFrame([
        {'indicator': 'Night orders', 'plan': f'{k["orders_plan"]:,.0f} a night', 'limit': f'at least {math.ceil(k["orders_limit"]):,} a night'},
        {'indicator': 'Demand retained at the ₹35 fee', 'plan': f'{k["fee_plan"]:.0%}', 'limit': f'at least {up(100 * k["fee_limit"]):.1f}%'},
        {'indicator': 'Orders lost where a store closes', 'plan': f'{k["closure_plan"]:.0%}', 'limit': f'at most {down(100 * k["closure_limit"]):.1f}%'},
        {'indicator': 'Closed-store cost really saved', 'plan': f'{k["saving_plan"]:.0%}', 'limit': f'at least {math.ceil(100 * k["saving_limit"])}%'},
        {'indicator': 'Delivered on time', 'plan': f'{ontime:.1%} recorded', 'limit': 'No tested limit: agree one before launch'}])
    head = f'If all other assumptions hold, any one of these takes contribution to zero or below: fewer than about {math.ceil(k["orders_limit"]):,} orders a night, under {up(100 * k["fee_limit"]):.1f}% of demand retained at ₹35, more than {down(100 * k["closure_limit"]):.1f}% lost to closures, or under {math.ceil(100 * k["saving_limit"])}% of closed-store cost saved. These are estimates, not tested limits'
    if re.search(r'\b(safe|risky?|risks|confiden\w+|sure|certain)\b', t):
        head = f'It carries real risk: the margin is thin. {pm(x["scenario"])} is projected, but any one of four misses could bring it to zero, even if everything else goes to plan'
    room = F.risk_limits(x)['max_cost']
    return Reply('answer', head, [SIMULATED], [f'The plan projects {pm(x["scenario"])}, with orders only {x["orders"] / x["break_even"] - 1:.1%} above break-even. It can carry {rs(down(room, 2), 2)} more cost per order.', f'If several slip together, as in a moderate downside, the result is {pm(m["scenario"])}.'],
                 'Track these from the first night. Stop and review if any limit is missed, and decide in advance who can stop the pilot.', [ONE_AT_A_TIME, 'Limits are rounded to the safe side.', UNTESTED], d, [('indicator', 'Indicator', 'text'), ('plan', 'Plan assumes', 'text'), ('limit', 'Contribution reaches zero at, all else as planned', 'text')], None,
                 {'Question type': 'What could invalidate the pilot', 'Plan': plan_name(S.RECOMMENDED_PLAN), 'Planning case': 'Expected, one assumption moved at a time'}, source=source('scenario', 'All four cities, night orders', 'Each limit is the value at which contribution reaches zero with everything else at plan.'),
                 follow=['What happens if rider costs increase by ₹5?', 'What happens if deliveries take two minutes longer?', 'Which plan performs best under Moderate Downside?'], file='pilot_limits', topic='invalidate')


def expand(lab, t, slots, q):
    f, now = forecast(), S.totals(S.run(lab.base, S.TODAY_PLAN))
    x, k = lab.pilot
    m = S.totals(S.run(lab.base, S.RECOMMENDED_PLAN, S.MODERATE))
    be = now['break_even']
    d = pd.DataFrame([{'case': c, 'orders': v, 'break_even': be, 'shortfall': be - v} for c, v in (('Low demand', f['low']), ('Expected demand', f['mid']), ('High demand', f['high']))])
    return Reply('answer', 'No, not on this evidence. Run a controlled 4-week pilot first: 3 stores per city at a ₹35 fee', [FORECAST, SIMULATED],
                 [f'Forecast demand is {f["mid"]:,.0f} orders in 28 nights. Today’s 16 stores need {be:,} to break even, and even high demand ({f["high"]:,.0f}) is {be - f["high"]:,.0f} short.',
                  f'Unchanged, the service is projected at {pm(now["scenario"])}. The pilot projects {pm(x["scenario"])}, but {pm(m["scenario"])} in a moderate downside.'],
                 'Demand alone does not justify more stores. The pilot tests whether fewer stores and a higher fee can close the gap before any wider decision.',
                 [UNTESTED, 'Adding stores or cities was not studied, so there is no estimate for it.', PAST_DATES], d, [('case', 'Demand', 'text'), ('orders', 'Forecast orders', 'count'), ('break_even', 'Needed with 16 stores', 'count'), ('shortfall', 'Short by', 'count')],
                 dict(kind='bars', x='case', y='orders', label='Night orders in 28 nights', color='forecast', line=('break_even', 'Break-even with 16 stores')), {'Question type': 'Management decision', 'Service': 'Night operations, all four cities', 'Compared': 'Current operation and the recommended pilot'},
                 source=source('scenario', 'All four cities, night orders', 'Break-even = store costs ÷ contribution per order before store costs, at the forecast city mix.'), follow=['What could invalidate the recommended pilot?', 'Which plan performs best under Moderate Downside?', 'How accurate is the forecast?'], file='expansion_check', topic='expand')


def exit_(lab, t, slots, q):
    now = S.totals(S.run(lab.base, S.TODAY_PLAN))
    x, _ = lab.pilot
    return decline(f'Closing the night service was not studied: the data does not show exit costs, or whether night customers would order by day instead. What is known: unchanged, it is projected to lose {rs(abs(now["scenario"]))} in 4 weeks, and the recommended pilot projects {pm(x["scenario"])}.',
                   ['Should management expand night operations?', 'What could invalidate the recommended pilot?'], labels=[SIMULATED], topic='exit')


def recommend(lab, t, slots, q):
    r = plan(lab, t, {'plans': [([3] * 4, 35, True)]}, q)
    return replace(r, headline=f'Run a controlled 4-week pilot with 3 stores per city and a ₹35 fee. It projects {pm(r.table.contribution[0])}, and {pm(r.table.contribution[1])} in a moderate downside',
                   follow=['Why is the pilot recommended?', 'What could invalidate the recommended pilot?', 'Should management expand night operations?'], topic='recommend', reading={**r.reading, 'Question type': 'Recommendation'})


def which_stores(lab, t, slots, q):
    m = re.search(N + r'\s*(?:night\s*|dark\s*)?stores?', t)
    n = int(number(m.group(1))) if m else 1
    word = f'{n} store{"" if n == 1 else "s"}'
    total = re.search(r'\b(?:to|with|only|have|keep|run|of)\s*(\d{1,2})\s*(?:night\s*|dark\s*)?stores\b', t)
    if total and 4 < int(total.group(1)) < 16:
        k = int(total.group(1))
        return clarify(f'{k} stores can be split between the four cities in several ways. Which split should I use?', ([(f'{k // 4} in every city', f'What is the contribution of {str(k // 4) * 4}?')] if k % 4 == 0 else []) + ([('Bengaluru 3, Gurugram 2, Hyderabad 2, Mumbai 3', 'What is the contribution of 3223?')] if k == 10 else []),
                       evidence=['You can also write four digits, for stores in Bengaluru, Gurugram, Hyderabad and Mumbai. For example 3223.'], labels=[SIMULATED], topic='which_stores')
    opts = [('One store in every city', 'What is the contribution of 3333?')] if n in (1, 4) else []
    if n < 4:
        opts += [(f'{word} in {c}', f'What happens if we close {word} in {c}?') for c in ('Gurugram', 'Hyderabad', 'Mumbai')]
    if not opts:
        return decline('Every city has 4 night stores, and at least one must stay open in each. Name an operating plan from 1 to 4 stores per city.', ['What is the contribution of 3333?'])
    return clarify(f'Which {"store" if n == 1 else "stores"} should close? Results differ by city.', opts, reading={'Question type': 'Store closure', 'Missing': 'Which city'}, labels=[SIMULATED], topic='which_stores')


def which_close(lab, t, slots, q):
    x, _ = lab.pilot
    return decline(f'The data has no results for single stores, so I cannot name one. The recommended pilot closes one of the four night stores in every city, at a ₹35 fee, and projects {pm(x["scenario"])}. Choose the store with local knowledge of overlap and rider access.',
                   ['Why is the pilot recommended?', 'Is workload within the historical peak workload with 3333?'], labels=[SIMULATED], topic='which_close')


def breakeven(lab, t, slots, q):
    """Orders needed to cover store costs: for a named plan, one city, or today's set-up against the forecast."""
    if 'plans' in slots or 'fee' in slots:
        ps = plans_from(slots)
        if not ps:
            return fee(lab, t, slots, q)
        r = plan(lab, t, slots, q)
        if r.kind != 'answer':
            return r
        d = r.table
        if 'fee' in d:
            lo, hi = d.loc[d.break_even.idxmin()], d.loc[d.break_even.idxmax()]
            head = (f'It depends on the fee: {lo.break_even:,.0f} orders in 28 nights at the {lo.fee}, up to {hi.break_even:,.0f} with {hi.fee[0].lower() + hi.fee[1:]}. '
                    f'About {d.orders.min():,.0f} to {d.orders.max():,.0f} are projected')
            return replace(r, headline=head, evidence=[], topic='plan')
        x = d.set_index('case').loc[next((c for c in slots.get('cases', []) if c in set(d.case)), 'Expected')]
        gap = x.orders - x.break_even
        return replace(r, headline=f'{r.reading["Operating plan"]} needs {x.break_even:,.0f} orders in 28 nights to break even, about {math.ceil(x.break_even / 28):,} a night. {x.orders:,.0f} are projected in the {x.name} case, {abs(gap):,.0f} {"more" if gap >= 0 else "fewer"} than needed',
                       evidence=[f'Contribution: {pm(x.contribution)}.', *r.evidence[2:]])
    if q.values['wk'] or q.values['arm'] or 'Day' in q.values['band']:
        return decline('Break-even is worked out for the night service over the 28-night forecast period, for all customers. Ask again without the week, group or daytime.', ['Will demand be enough to break even?'])
    f = forecast()
    run = S.run(lab.base, S.TODAY_PLAN).set_index('city')
    city = slots.get('city')
    if city or re.search(r'\bby\s*city\b|\beach\s*city\b|\bcities\b|\b(which|what)\s*city\b', t):
        rows = []
        for c in city or CITIES:
            x = S.totals(run.loc[[c]].reset_index())
            rows.append({'city': c, 'orders': x['orders'], 'break_even': x['break_even'], 'shortfall': x['break_even'] - x['orders']})
        d = pd.DataFrame(rows).sort_values('shortfall', ascending=False, ignore_index=True)
        a = d.iloc[0]
        near = d.loc[(d.orders / d.break_even).idxmax()]
        head = f'{near.city} is closest: forecast to get {near.orders:,.0f} orders in 28 nights and needs {near.break_even:,.0f}, {near.shortfall:,.0f} more' if len(d) > 1 and near.shortfall > 0 and re.search(r'\b(closest|nearest|best|least)\b', t) else f'{a.city} needs {a.break_even:,.0f} orders in 28 nights and is forecast to get {a.orders:,.0f}: {a.shortfall:,.0f} short' if len(d) == 1 else f'No city is forecast to break even with 4 stores. {a.city} is furthest away: {a.shortfall:,.0f} orders short' if (d.shortfall > 0).all() else f'{words_of(d[d.shortfall <= 0].city)} would break even; {a.city} is furthest away'
        return Reply('answer', head, [FORECAST, SIMULATED], [], 'Demand alone would not close these gaps.', ['Assumes today’s stores and fees.', PAST_DATES], d, [('city', 'City', 'text'), ('orders', 'Forecast orders', 'count'), ('break_even', 'Orders to break even', 'count'), ('shortfall', 'Short by', 'count')], None,
                     {'Question type': 'Break-even', 'City': ', '.join(city) if city else 'All four, compared', 'Operating plan': 'Today: 4 stores per city, existing delivery-fee policy'}, source=source('scenario', 'Night orders by city', 'Store costs ÷ contribution per order before store costs.'), follow=['Will demand be enough to break even?', 'What is the break-even for 3 stores per city?'], file='break_even', topic='breakeven')
    x = S.totals(run.reset_index())
    be = x['break_even']
    d = pd.DataFrame([{'case': c, 'orders': v, 'break_even': be, 'shortfall': be - v, 'growth': be / v - 1} for c, v in (('Low demand', f['low']), ('Expected demand', f['mid']), ('High demand', f['high']))])
    p, k = lab.pilot
    return Reply('answer', f'No. Today’s 16 stores need {be:,} orders in 28 nights to break even, and {f["mid"]:,.0f} are forecast for 23 Nov – 20 Dec 2026: {be - f["mid"]:,.0f} short' if re.search(r'\bwill\b|\benough\b|\bcan\b', t) else f'Today’s 16 stores need {be:,} orders in 28 nights to break even. {f["mid"]:,.0f} are forecast for 23 Nov – 20 Dec 2026, {be - f["mid"]:,.0f} short', [FORECAST, SIMULATED],
                 [f'Even high demand ({f["high"]:,.0f}) is {be - f["high"]:,.0f} short. Expected demand would have to grow {be / f["mid"] - 1:.0%}.', f'The recommended pilot needs far fewer: {p["break_even"]:,} orders, against {p["orders"]:,.0f} projected.'],
                 'Demand alone will not cover today’s store costs. Fees, store numbers or costs would also have to change.', ['Assumes the existing delivery-fee policy and costs. A chart in the forecast study shows 21,154, which uses the recorded city mix instead of the forecast one.', PAST_DATES], d,
                 [('case', 'Demand', 'text'), ('orders', 'Forecast orders', 'count'), ('break_even', 'Orders to break even', 'count'), ('shortfall', 'Short by', 'count'), ('growth', 'Growth needed', 'pct0')], dict(kind='bars', x='case', y='orders', label='Night orders in 28 nights', color='forecast', line=('break_even', 'Break-even with 16 stores')),
                 {'Question type': 'Break-even', 'Operating plan': 'Not stated, so today’s 16 stores and fees', 'Period': FORECAST_PERIOD}, source=source('scenario', 'All four cities, night orders', 'Store costs ÷ contribution per order before store costs.'), follow=['Break-even by city', 'What is the break-even for 3 stores per city?', 'Should management expand night operations?'], file='break_even', topic='breakeven')


def cases(lab, t, slots, q):
    names = list(dict.fromkeys(['Expected', *slots.get('cases', []), *CASES]))
    names = [n for n in ('Optimistic', *CASES) if n in names]
    a = {n: S.assumptions(n) for n in names}
    items = (('Night orders in 4 weeks', lambda r: f'{r.demand:,.0f}'), ('Demand retained where a store closes', lambda r: f'{100 * r.retention:g}%'), ('Demand retained at the ₹35 fee', lambda r: f'{100 * r.response35:g}%'), ('Closed-store cost saved', lambda r: f'{100 * r.avoidable:g}%'),
             ('Orders lost to slower delivery', lambda r: f'{round(100 * (1 - r.service), 2):g}%'), ('Extra cost per order', lambda r: rs(r.extra, 2)), ('Share of the test’s fee effect that carries over', lambda r: f'{100 * r.transfer:g}%'))
    d = pd.DataFrame([{'assumption': label, **{n: fn(a[n]) for n in names}} for label, fn in items])
    c = next((x for x in slots.get('cases', []) if x != 'Expected'), slots['cases'][0])
    extra = ' It sits halfway between the Expected and Cautious assumptions, and is then simulated in full.' if c == S.MODERATE else ''
    text = '; '.join(f'{n} assumes {a[n].demand:,.0f} orders, {1 - a[n].retention:.0%} of orders lost where a store closes and {rs(a[n].extra, 2)} extra cost per order' for n in (slots['cases'] if len(slots['cases']) > 1 else [c]))
    return Reply('answer', f'{text}.{extra}', [SIMULATED], [], '', ['These are planning assumptions, not forecasts, and no likelihood is attached to any of them.'], d, [('assumption', 'Assumption', 'text'), *[(n, n, 'text') for n in names]], None,
                 {'Question type': 'What a planning case assumes', 'Case': ', '.join(slots['cases'])}, source=source('risk', 'All plans', 'Read from the study’s assumptions. Moderate is the midpoint of the Expected and Cautious assumptions, never of their results.'), follow=['Which plan performs best under Moderate Downside?', 'What does the recommended pilot earn?'], file='case_assumptions', topic='cases')


# ---------- Answers: experiment ----------

def experiment(lab, t, slots, q):
    has = lambda p: bool(re.search(p, t))
    if slots.get('city') or q.add or q.only:
        return decline('The experiment was read for all four cities together. Its effect by city is not in the dashboard, and small city groups would make it unreliable.', ['Did free delivery pay for itself?', 'Did the free-delivery effect fade?'])
    e, g = effects()
    f, c = g.loc['free_delivery'], g.loc['control']
    people = f'{f.assigned:,.0f} customers with free delivery and {c.assigned:,.0f} who paid'
    basis = 'Totals divided by all customers assigned to a group, whether or not they ordered. Free delivery minus paid delivery.'
    src = lambda b=basis: source('experiment', f'Night orders, all four cities, {people}', b)
    if has(r'\b(day[\s-]*time|by\s*day|during\s*the\s*day|day\s*orders|cannibal\w*)\b') or 'Day' in q.values['band']:
        dg, dt = daytime_effects()
        names = {'day_order_change': ('Daytime orders per customer', 3), 'day_gmv_change': ('Daytime sales per customer (₹)', 2), 'day_participation_change': ('Share who ordered by day (points)', 2)}
        rows = []
        for k, (label, digits) in names.items():
            x, s = dt.loc[k], 100 if 'participation' in k else 1
            show = lambda v: f'{v:+,.{digits}f}'.replace('-', '−')
            rows.append({'measure': label, 'difference': show(s * x.absolute_difference), 'range': f'{show(s * x.ci_lower)} to {show(s * x.ci_upper)}', 'evidence': 'Reliable difference' if x.significant_adjusted else 'No reliable difference'})
        o = dt.loc['day_order_change']
        return Reply('answer', f'No reliable change in daytime orders: {o.absolute_difference:+.3f} per customer, with a likely range of {o.ci_lower:+.3f} to {o.ci_upper:+.3f}'.replace('-', '−'), [EXPERIMENT], ['Daytime sales per customer rose slightly and the share ordering by day fell slightly. Both changes are as small as the gap between the groups before launch.'],
                     'There is no sign that free night delivery took orders away from the day. It should not be credited with extra daytime sales either.', ['Each figure is the change from 56 days before launch to 56 days after, free minus paid.', '“No reliable difference” does not prove there was none.'], pd.DataFrame(rows),
                     [('measure', 'Free minus paid', 'text'), ('difference', 'Difference in change', 'text'), ('range', 'Likely range (95%)', 'text'), ('evidence', 'Evidence', 'text')], None, {'Question type': 'Experiment', 'Measure': 'Daytime buying', 'Groups': 'Free delivery against paid delivery'},
                     source=src('Each customer’s change after launch, averaged over everyone assigned to the group.'), follow=['Did free delivery pay for itself?', 'Did the free-delivery effect fade?'], file='experiment_daytime', topic='experiment')
    if q.values['wk'] or has(r'\bweek\w*|\bfade\w*|\bwear|\bwore|\bover\s*time|\btrend|\bnovelty|\blast(ed|ing)?\b|\bdecay\w*'):
        w = weekly_effects(lab.df)
        pick = q.values['wk'] or ([q.highlight] if q.key == 'wk' and q.highlight else [])
        a, b = w.iloc[0], w.iloc[-1]
        if len(pick) == 1:
            r = w[w.week == pick[0]].iloc[0]
            orders = (f'{abs(r.lift):.1%} {"more" if r.lift > 0 else "fewer"} orders per customer than paying customers (a reliable difference)' if r.reliable else
                      f'about the same number of orders per customer as paying customers ({pct_sign(r.lift)}, no reliable difference)')
            head = f'Week {pick[0]}: free-delivery customers placed {orders}, and brought {rs(abs(r.contribution), 2)} {"less" if r.contribution < 0 else "more"} contribution each'
        else:
            head = f'The test cannot show why. The order gain went from {a.lift:+.0%} in week 1 to about zero in week 8' if has(r'\bwhy\b') else f'Yes, the order gain faded: {a.lift:+.0%} in week 1, about zero in week 8' if has(r'\bfade|\bwear|\bwore|\blast|\bdecay|\bnovelty|\bdid\b|\bdoes\b') else f'The order gain went from {a.lift:+.0%} in week 1 to about zero in week 8'
        d = w[['week', 'paid', 'free', 'lift', 'reliable', 'contribution']].assign(reliable=w.reliable.map({True: 'Reliable difference', False: 'No reliable difference'}))
        d = d[d.week.isin(pick)] if len(pick) > 1 else d
        return Reply('answer', head, [EXPERIMENT], [f'Weeks {words_of(str(x) for x in w[~w.reliable].week)} show no reliable difference in orders.', f'Free delivery lowered contribution per customer in every week, by {rs(abs(w.contribution).min(), 2)} to {rs(abs(w.contribution).max(), 2)}.'],
                     'Do not plan on a lasting order gain from free delivery.', ['The pattern fits a novelty effect, but the test cannot show why it faded.', 'Contribution is before night store costs. Each week is judged on its own range.'], d.reset_index(drop=True),
                     [('week', 'Week', 'int'), ('paid', 'Orders per customer, paid', 'three'), ('free', 'Orders per customer, free', 'three'), ('lift', 'Order uplift', 'pct1s'), ('reliable', 'Evidence', 'text'), ('contribution', 'Contribution change per customer', 'signed2')],
                     dict(kind='bars', x='week', y='lift', label='Order uplift per customer (%)', scale=100, prefix='W'), {'Question type': 'Experiment', 'Measure': 'Order uplift by week', 'Groups': 'Free delivery against paid delivery', 'Weeks': ', '.join(map(str, pick)) if pick else 'All eight'},
                     source=src(), follow=['Did free delivery pay for itself?', 'Did free delivery change daytime buying?'], file='experiment_weeks', topic='experiment')
    n, m, conv, aov = e.loc['n'], e.loc['margin'], e.loc['conversion'], e.loc['AOV (linearised)']
    lift = n.free / n.control - 1
    row = lambda name, x, d, unit='': {'measure': name, 'paid': x.control, 'free': x.free, 'difference': x.difference, 'low': x.low95, 'high': x.high95, 'evidence': 'Reliable difference' if x.low95 > 0 or x.high95 < 0 else 'No reliable difference'}
    raw = [('Orders per customer', n, 3, ''), ('Contribution per customer, before store costs', m, 2, '₹'), ('Ordered at least once', conv, 4, ''), ('Basket value', aov, 2, '₹')]
    d = pd.DataFrame([row(a, b, c_, u) for a, b, c_, u in raw])

    def shown(v, name, sign=False):
        if name.startswith('Ordered'):
            return (f'{100 * v:+.2f} points' if sign else f'{100 * v:.1f}%').replace('-', '−')
        if name.startswith('Orders'):
            return (f'{v:+.3f}' if sign else f'{v:.3f}').replace('-', '−')
        return pm(v, 2) if sign else rs(v, 2)
    view = pd.DataFrame([{'measure': r.measure, 'paid': shown(r.paid, r.measure), 'free': shown(r.free, r.measure), 'difference': shown(r.difference, r.measure, True), 'range': f'{shown(r.low, r.measure, True)} to {shown(r.high, r.measure, True)}', 'evidence': r.evidence} for r in d.itertuples()])
    order_text = f'{lift:+.1%} orders per customer ({n.control:.3f} to {n.free:.3f}, likely range {n.low95:+.3f} to {n.high95:+.3f})'
    money_text = f'{rs(m.difference, 2)} contribution per customer before store costs ({rs(m.control, 2)} to {rs(m.free, 2)}, likely range {rs(m.low95, 2)} to {rs(m.high95, 2)})'
    if has(r'\bhow\s*many\s*(customers|people|users)\b|\bsample\b|\bassigned\b|\bgroup\s*sizes?\b|\b(fair|bias\w*|balanced|valid)\b|\brandomi[sz]ed\b|\bhow\s*(was|did)\b.*\b(designed|set\s*up)'):
        head, what = f'{f.assigned + c.assigned:,.0f} customers, split at random: {f.assigned:,.0f} with free delivery and {c.assigned:,.0f} who paid', 'Group sizes'
    elif has(r'\b(significan\w*|confiden\w*|interval|p[\s-]*value|statistic\w*|chance|certain\w*|reliab\w*|sure|uncertain\w*|proof|prove\w*)\b'):
        head, what = f'The order gain and the lower contribution are both reliable differences: {n.low95:+.3f} to {n.high95:+.3f} orders and {rs(m.low95, 2)} to {rs(m.high95, 2)} per customer', 'Uncertainty'
    elif has(r'\b(pay\s*for\s*itself|worth|contribution|margin|money|cost|profit\w*|effective|work(ed)?|succe\w+|good\s*idea|should|afford|financial\w*)\b'):
        head, what = f'No. Free delivery brought {lift:+.1%} orders per customer, but {rs(abs(m.difference), 2)} less contribution per customer', 'Contribution'
        if not has(r'\bdid|\bdoes|\bwas|\bis\b|\bshould|\bwork'):
            head = head[4:]
    elif has(r'\border|\bdemand|\bincremental|\bincrease|\bmore\b|\blift|\buplift'):
        head, what = f'{"Yes: " if has(r"^(did|does|do|was|is)") else ""}free delivery brought {lift:+.1%} orders per customer over the 8 weeks, but the gain had gone by week 8', 'Orders'
    else:
        head, what = f'Free delivery brought more orders ({lift:+.1%} per customer) but {rs(abs(m.difference), 2)} less contribution per customer', 'Summary'
    head = head[0].upper() + head[1:]
    return Reply('answer', head, [EXPERIMENT], [order_text[0].upper() + order_text[1:] + '.', money_text + '.'], 'Judge offers on contribution, not orders. On this evidence a paid fee is the better reference.',
                 ['The test compared free delivery with ₹25 only. It says nothing about how customers react to ₹35.', 'Likely ranges are 95% intervals: strong evidence, not proof.', 'Night store costs are left out here, because free delivery did not change them.'], view,
                 [('measure', 'Per assigned customer', 'text'), ('paid', 'Paid delivery', 'text'), ('free', 'Free delivery', 'text'), ('difference', 'Difference', 'text'), ('range', 'Likely range (95%)', 'text'), ('evidence', 'Evidence', 'text')], None, {'Question type': 'Experiment', 'Measure': what, 'Groups': 'Free delivery against paid delivery', 'Period': 'All 8 weeks'},
                 source=src(), follow=['Did the free-delivery effect fade?', 'Did free delivery change daytime buying?', 'What is the contribution of 4444 with free delivery for all?'], file='experiment', topic='experiment')


# ---------- Answers: forecast ----------

def forecasts(lab, t, slots, q):
    has = lambda p: bool(re.search(p, t))
    f = forecast()
    q = A.parse(re.sub(r'\bfirst\s*week\s*(of|in)\b|\b(forecast\w*|predict\w*|project(ed|ions?)|expected|future|upcoming|next\s*(four|4|few|\d+)?\s*\w+|december|dec|demand|will|be)\b', ' ', t) + ' ', q if q.kept else None, strict=False)
    if has(BEYOND):
        return decline('The forecast ends on 20 Dec 2026. There is no estimate for later dates.', ['What is the demand forecast?', 'How accurate is the forecast?'], topic='forecast')
    if has(r'\bactuals?\b|\bturn(ed)?\s*out\b|\bcame\s*true\b|\bwas\s*the\s*forecast\s*right\b|\bcorrect\b'):
        return decline('Actual orders for 23 Nov – 20 Dec 2026 are not in this dashboard, so the forecast cannot be compared with them. Its past accuracy is known.', ['How accurate is the forecast?', 'What is the demand forecast?'], topic='forecast')
    if q.values['wk'] or q.values['arm'] or 'Day' in q.values['band']:
        return decline('The forecast covers night orders of all customers for 23 Nov – 20 Dec 2026. It has no daytime, test-group or study-week split.', ['What is the demand forecast?', 'Forecast by city'], topic='forecast')
    if has(r'\baccura\w*|\bwape\b|\berror\b|\breliab\w*|\bhow\s*good\b|\bmodel\b|\bmethod\b|\bhow\b.*\b(made|built|calculated|work\w*|produced)\b|\btrust\b|\bsure\b|\bcertain\b|\bconfiden\w*'):
        m = f['models']
        a = m.iloc[0]
        d = m[['model', 'wape_pct', 'bias_pct', 'forecast_total', 'actual_total']].head(5).reset_index(drop=True)
        d['wape_pct'], d['bias_pct'] = d.wape_pct / 100, d.bias_pct / 100
        d['model'] = ['Average of the last 7 nights, recent nights count more (chosen)' if x == a.model else {'MA 7': 'Plain average of the last 7 nights', 'SES': 'Exponential smoothing', 'WMA 14': 'Average of 14 nights, recent nights count more', 'Seasonal ETS': 'Exponential smoothing with weekdays'}.get(x, x) for x in d.model]
        made = 'It is the average of the last 7 recorded nights, with recent nights counting more. ' if has(r'\bhow\b.*\b(made|built|calculated|work\w*|produced)\b|\bmethod\b') else ''
        return Reply('answer', f'{made}It missed by {a.wape_pct:.1f}% a night on average in the last four recorded weeks, and by {abs(a.volume_error):.0f} orders on the four-week total', [FORECAST],
                     [f'It forecast {a.forecast_total:,.0f} orders for 26 Oct – 22 Nov; {a.actual_total:,.0f} were recorded.', f'In five shorter tests the average miss was {f["rolling"].mean_wape_pct[a.model]:.1f}%.', f'It was the best of {len(m)} methods in the four-week check.'],
                     'Accurate enough for staffing plans, as long as fees and stores stay as they were. A new fee or fewer stores would change demand.', ['Past accuracy may not carry over to later weeks.', PAST_DATES], d,
                     [('model', 'Method', 'text'), ('wape_pct', 'Average nightly miss', 'pct1'), ('bias_pct', 'Over (+) or under (−)', 'pct1s'), ('forecast_total', 'Forecast', 'count'), ('actual_total', 'Recorded', 'count')], None, {'Question type': 'Forecast accuracy', 'Check': 'Forecast of the last 28 recorded nights'},
                     source={**source('forecast', 'All four cities, night orders', 'Average nightly miss = total absolute error ÷ total recorded orders.'), 'Period': 'Check on 26 Oct – 22 Nov 2026'}, follow=['What is the demand forecast?', 'Will demand be enough to break even?'], file='forecast_accuracy', topic='forecast')
    if set(q.metrics) & {'cm', 'unit', 'revenue', 'gmv'} and 'metric' in q.named:
        if set(q.metrics) & {'cm', 'unit'}:
            r = plan(lab, t, {'plans': [([4] * 4, None, True)], **({'city': slots['city']} if len(slots.get('city', [])) == 1 else {})}, q)
            return replace(r, topic='forecast', labels=[FORECAST, SIMULATED])
        return decline('Only orders were forecast. Contribution can be simulated from them; sales and revenue forecasts are not available.', ['What does the current operation earn?', 'What is the demand forecast?'], topic='forecast')
    others = set(q.metrics) - {'orders', 'per_day', 'store_night'} if 'metric' in q.named else set()
    if others:
        return decline(f'Only orders were forecast. There is no forecast of {A.METRICS[sorted(others)[0]][0].lower()}.', ['What is the demand forecast?'], topic='forecast')
    part = None
    named = dates_in(t)
    if named and named != 'other':                         # only the nights both named and forecast
        a, b = max(named[0], RECORDED_END + timedelta(days=1)), min(named[1], FORECAST_END)
        part = (a, b, '. The forecast stops there' if named[1] > b else '. The forecast starts there' if named[0] < a else '') if (a, b) != (RECORDED_END + timedelta(days=1), FORECAST_END) else None
    city = slots.get('city')
    if city or q.key == 'city' or has(r'\bcit(y|ies)\b'):
        d = f['city'].reset_index()[['city', 'forecast_orders', 'daily_average', 'previous_28_day_orders', 'change_pct']]
        d['change_pct'] /= 100
        d = d[d.city.isin(city)] if city else d
        d = d.sort_values('forecast_orders', ascending=False, ignore_index=True)
        head = '; '.join(f'{r.city}: {r.forecast_orders:,.0f} night orders forecast for 23 Nov – 20 Dec 2026 (28 nights), about {r.daily_average:.0f} a night' for r in d.itertuples()) if city else f'{d.city[0]} is forecast to have the most night orders ({d.forecast_orders[0]:,.0f}) for 23 Nov – 20 Dec 2026, {d.city.iloc[-1]} the fewest ({d.forecast_orders.iloc[-1]:,.0f})'
        if part:
            k = (part[1] - part[0]).days + 1
            head = '; '.join(f'{r.city}: {r.daily_average * k:,.0f}' for r in d.itertuples()) + f' night orders forecast for {_span(*part[:2])}{part[2]}'
        return Reply('answer', head, [FORECAST], ['The table shows all 28 nights. The method gives each night the same forecast.'] if part else [], '', ['The planning range was worked out for the four cities together, not for each city.', PAST_DATES], d, [('city', 'City', 'text'), ('forecast_orders', 'Forecast, 28 nights', 'count'), ('daily_average', 'Per night', 'one'), ('previous_28_day_orders', 'Last 28 recorded nights', 'count'), ('change_pct', 'Change', 'pct1s')],
                     dict(kind='bars', x='city', y='forecast_orders', label='Forecast night orders, 28 nights', color='forecast') if len(d) > 1 else None, {'Question type': 'Demand forecast', 'City': ', '.join(city) if city else 'All four, compared', 'Period': FORECAST_PERIOD}, source=source('forecast', 'Night orders by city', 'Average of the last 7 recorded nights, recent nights count more.'),
                     follow=['Break-even by city', 'How accurate is the forecast?'], file='forecast_by_city', topic='forecast')
    if has(r'\b(by|per|each|every)\s*week\b|\bweekly\b|\bweeks\b(?<!four weeks)(?<!4 weeks)'):
        w = f['daily'].groupby('forecast_week', as_index=False).forecast_orders.sum().rename(columns={'forecast_week': 'week', 'forecast_orders': 'orders'})
        return Reply('answer', f'About {w.orders.mean():,.0f} night orders in each of the four weeks, 23 Nov – 20 Dec 2026', [FORECAST], ['The method gives every night the same forecast, so the weeks do not differ.'], '', [PAST_DATES], w,
                     [('week', 'Forecast week', 'int'), ('orders', 'Forecast orders', 'count')], None, {'Question type': 'Demand forecast', 'City': 'All four cities', 'Shown by': 'Week', 'Period': FORECAST_PERIOD}, source=source('forecast', 'All four cities, night orders', 'Nightly forecasts added up by week.'),
                     follow=['How accurate is the forecast?', 'Forecast by city'], file='forecast_by_week', topic='forecast')
    d = pd.DataFrame([{'case': a, 'orders': v, 'per_night': v / 28} for a, v in (('Low demand', f['low']), ('Expected demand', f['mid']), ('High demand', f['high']))])
    ev = [f'Planning range: {f["low"]:,.0f} to {f["high"]:,.0f}. That is about {f["mid"] / 28:.0f} orders a night.']
    dates, head = f['daily'], f'{f["mid"]:,.0f} night orders are forecast for 23 Nov – 20 Dec 2026 (28 nights)'
    if part:
        n = dates[dates.forecast_date.dt.date.between(*part[:2])]
        ev.insert(0, head + '.')
        head = f'{n.forecast_orders.sum():,.0f} night orders are forecast for {_span(*part[:2])}{part[2]}'
    last = f['city'].previous_28_day_orders.sum()
    if has(r'\b(grow\w*|increas\w*|ris\w+|fall\w*|drop\w*|declin\w*|chang\w*|up|down|higher|lower)\b'):
        ev.insert(0, head + '.')
        head = f'No growth is forecast: {f["mid"]:,.0f} night orders for 23 Nov – 20 Dec 2026, against {last:,.0f} in the last 28 recorded nights ({pct_sign(f["mid"] / last - 1)})' if f['mid'] <= last else f'Slight growth is forecast: {f["mid"]:,.0f} night orders for 23 Nov – 20 Dec 2026, against {last:,.0f} in the last 28 recorded nights ({pct_sign(f["mid"] / last - 1)})'
    be = S.totals(S.run(lab.base, S.TODAY_PLAN))['break_even']
    return Reply('answer', head, [FORECAST], ev, f'The four-week total is {be - f["mid"]:,.0f} below the {be:,} needed to break even with today’s 16 stores.', ['The range comes from the largest past four-week error. It is a planning range, not a promise, and it assumes fees and stores stay as they were.', PAST_DATES], d,
                 [('case', 'Demand', 'text'), ('orders', 'Orders, 28 nights', 'count'), ('per_night', 'Per night', 'one')], dict(kind='bars', x='case', y='orders', label='Night orders in 28 nights', color='forecast'), {'Question type': 'Demand forecast', 'City': 'All four cities', 'Hours': 'Night · 00–04', 'Period': FORECAST_PERIOD},
                 source=source('forecast', 'All four cities, night orders', 'Average of the last 7 recorded nights, recent nights count more.'), follow=['How accurate is the forecast?', 'Forecast by city', 'Will demand be enough to break even?'], file='demand_forecast', topic='forecast')


# ---------- Definitions and help ----------

EXAMPLES = {
    'Business performance': ['How many orders at night?', 'Night orders by week in Bengaluru', 'What share of orders come at night?'],
    'Customer behaviour': ['Repeat customers by city', 'Average order value: Mumbai vs Hyderabad', 'Average order value except Mumbai'],
    'Financial diagnosis': ['Why are night operations losing money?', 'Which city has the lowest contribution per order?', 'Rider cost per order day vs night'],
    'Delivery performance': ['Average delivery time by city', 'On-time rate free delivery vs paid delivery', 'What happens if deliveries take two minutes longer?'],
    'Experiment findings': ['Did free delivery pay for itself?', 'Did the free-delivery effect fade?', 'Did free delivery change daytime buying?'],
    'Forecasting': ['What is the demand forecast?', 'Will demand be enough to break even?', 'How accurate is the forecast?'],
    'Decision simulator': ['What happens if rider costs increase by ₹5?', 'Which plan performs best under Moderate Downside?', 'What is the contribution at a ₹35 fee?'],
    'Management recommendations': ['Should management expand night operations?', 'Which city needs the most attention?', 'What could invalidate the recommended pilot?'],
}
TERMS = {'gmv|gross merchandise value|sales': 0, 'aov|average order value|basket( value| size)?': 1, 'commission': 2, 'rider pay|rider cost': 3, 'packaging( cost)?': 4, 'night store costs?|store costs?|fixed costs?': 5, 'contribution( margin)?|cm': 6,
         'break[ -]?even': 7, 'control( group)?|paid delivery': 8, 'treatment( group)?|test group': 9, 'lift|uplift': 10, 'likely range|confidence interval': 11, 'reliable difference|statistical significance': 12, 'planning range': 13, 'retention|orders kept|demand retained': 14,
         'avoidability|closed[ -]store cost saved': 15, 'usual peak|historical peak workload|p95': 16}


MISSING = [
    (r'\b(fifth|5th|sixth|6th|seventeenth|17th)\s*(night\s*|dark\s*)?store\b|\b(open|add|launch)\w*\s*(a\s*|an\s*|one\s*)?(new|another|extra|additional)\s*(night\s*|dark\s*)?stores?\b', 'Results for more than 4 stores in a city are'),
    (r'\b(weather|rain\w*|temperature|festival\w*|holidays?|diwali)\b', 'Weather and holidays are'),
    (r'\b(competitors?|swiggy|zomato|zepto|blinkit|instamart|market\s*share)\b', 'Competitor information is'),
    (r'\b(satisfaction|ratings?|reviews?|complaints?|nps|feedback)\b', 'Customer feedback is'),
    (r'\b(refund\w*|cancel\w*|returns?\s*rate|returned|failed\s*orders?|undelivered)\b', 'Refunds and cancelled orders are'),
    (r'\b(stock[\s-]*outs?|inventory|out\s*of\s*stock|stock\s*levels?)\b', 'Stock levels are'),
    (r'\b(week[\s-]*ends?|week[\s-]*days?|monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b', 'A split by day of the week is'),
    (r'\b(age|gender|income|demographic\w*|segments?)\b', 'Customer profiles are'),
    (r'\b(roi|return\s*on\s*investment|payback|capex|investment|valuation|ebitda|net\s*profit|tax(es)?)\b', 'Investment, tax and company profit figures are'),
    (r'\b(company\s*|head\s*office\s*|corporate\s*)?overheads?\b(?<!store overhead)(?<!store overheads)(?<!fixed overheads)', 'Company overheads are'),
    (r'\b(how\s*many|number\s*of|count\s*of)\s*(active\s*)?(riders?|drivers?|staff|pickers?|employees)\b|\b(rider|driver|staff)\s*(count|numbers?|headcount)\b', 'The number of riders and staff is'),
]


def not_in_data(t, lab):
    """Things people often ask that no approved dataset holds."""
    if re.search(r'\bon\s*(track|target|plan|schedule)\b', t):
        return decline('I cannot say. No targets and no pilot results are in the data, so there is nothing to measure progress against.', ['Summarise the main findings', 'What could invalidate the recommended pilot?'], topic='missing')
    if re.search(r'\b(probab\w+|likelihood|odds|chances?\s*(of|that)|how\s*likely|guarantee\w*|definitely|for\s*sure|certain\s*to)\b', t) and not re.search(EXPER, t):
        x, _ = lab.pilot
        m = S.totals(S.run(lab.base, S.RECOMMENDED_PLAN, S.MODERATE))
        return decline('No likelihood can be given. The planning cases are what-ifs, and nothing in the data says how likely each one is.', ['What could invalidate the recommended pilot?', 'How many plans pass both checks?'], labels=[SIMULATED],
                       evidence=[f'What is known: the recommended pilot projects {pm(x["scenario"])} in the Expected case and {pm(m["scenario"])} in a moderate downside.'], topic='likelihood')
    if re.search(r'\b(when\s*(do|are|did)|what\s*time|which\s*hours?|busiest\s*(hour|time)|peak\s*(hours?|time))\b', t) and not plans_in(t):
        return decline('This page answers for night (00:00–04:00) and day as a whole, not hour by hour. Results by hour are on the Operational Performance page.', ['Night vs day orders', 'Is workload within the historical peak workload with 3333?'], topic='missing')
    for pattern, what in MISSING:
        if re.search(pattern, t):
            return decline(f'{what} not in this data. It holds orders, sales, costs, delivery times and repeat buying by city, week, hours and test group.', ['Why are night operations losing money?', 'Orders by week'], topic='missing')
    return None


def known_fact(t):
    """Fixed facts of the study design."""
    if (re.match(r'(what|which|how|when|is|are|does|do|until|till|from)\b', t) and re.search(r'\b(data(set)?|forecast\w*|records?|dashboard|figures|numbers)\b', t) and not A.parse(t).named & {'city', 'arm', 'wk'}
            and re.search(r'\b(periods?|dates?|time\s*(range|frame|span)|how\s*(old|recent|current|fresh|far)|up[\s-]*to[\s-]*date|out\s*of\s*date|outdated|current|live|real[\s-]*time|valid|expired?|starts?|begins?|ends?|stops?|run\s*out|updated|refreshed)\b', t)):
        ahead = re.search(r'\bforecast', t)
        head = f'The forecast covers {FORECAST_PERIOD} only. Later dates are not forecast' if ahead else f'Recorded results cover {RECORDED_PERIOD}. The only forecast covers {FORECAST_PERIOD}'
        return Reply('answer', head, [FORECAST] if ahead else [OBSERVED, FORECAST], ['It was made from orders recorded up to 22 Nov 2026.'] if ahead else ['The figures are fixed. They do not update with new orders.'], limits=[PAST_DATES], reading={'Question type': 'Fact'},
                     source={'Analysis': 'Stage 3 results and Stage 7 forecast', 'Period': f'{RECORDED_PERIOD}; forecast {FORECAST_PERIOD}', 'Scope': 'All four cities', 'Calculation': 'First and last dates in the saved results.'}, follow=['What is the demand forecast?', 'How accurate is the forecast?', 'Orders by week'], topic='fact')
    if re.fullmatch(r'(how\s*many|number\s*of)\s*(night\s*|dark\s*|open\s*)*stores?(\s*(do\s*we\s*have|are\s*there|have\s*we|exist))?(\s*(at\s*night|today|now|in\s*(total|each\s*city|every\s*city|' + '|'.join(A.CITY_ALIASES) + r')))*', t):
        city = next((v for k, v in A.CITY_ALIASES.items() if re.search(rf'\b{k}\b', t)), None)
        return Reply('answer', f'{city} has 4 night stores' if city else '16 night stores today: 4 in each of the four cities', [OBSERVED], reading={'Question type': 'Fact'}, source=source('recorded', city or 'All four cities', 'Stores open at night in every recorded week.'), follow=['Orders per store per night by city'], topic='fact')
    if re.search(r'\bcosts?\b', t) and re.search(r'\b(keep|run|open|operate)\b.{0,16}\b(a|one|each|every)\s*(night\s*|dark\s*)?store\b|\b(a|one|each|per)\s*(night\s*|dark\s*)?store\s*(per|a|each)\s*night\b.*\bcost|\bcost\s*of\s*(a|one)\s*(night\s*)?store\b|\b(a|one|each|every)\s*(night\s*|dark\s*)?store\s*costs?\b.{0,12}\b(per|a|each|every)\s*night\b', t):
        return Reply('answer', '₹2,300 for each store and night, even with no orders', [OBSERVED], reading={'Question type': 'Fact'}, source=source('recorded', 'Every night store', 'Fixed night cost in the cost sheet of the study.'), follow=['Total cost at night', 'Why are night operations losing money?'], topic='fact')
    if re.search(r'\b(tested|tried|validated|proven)\b', t) and re.search(r'\bfees?\b|₹|\b(25|35|45)\b', t) and not re.search(r'\bwhat\s*if\b', t):
        fee_ = re.search(r'\b(\d{2})\b', t)
        head = 'Yes. ₹25 is the only paid fee that customers have tried' if fee_ and fee_.group(1) == '25' else f'{"No. " if fee_ else ""}₹25 is the only paid fee that customers have tried. ₹35 was modelled, not tested'
        return Reply('answer', head, [EXPERIMENT], reading={'Question type': 'Fact'}, source=source('experiment', 'All four cities', 'The test compared free delivery with a ₹25 fee.'), follow=['Did free delivery pay for itself?', 'What could invalidate the recommended pilot?'], topic='fact')
    if re.fullmatch(r'(how\s*many|which|what)\s*cities(\s*(do\s*we\s*(have|serve|cover)|are\s*(there|covered|in\s*the\s*data)|have\s*we))?', t):
        return Reply('answer', f'Four: {words_of(CITIES)}', [OBSERVED], reading={'Question type': 'Fact'}, source=source('recorded', 'All four cities', 'Cities in the recorded data.'), follow=['Orders by city'], topic='fact')
    return None


def definition(t):
    m = re.match(r"^(?:what\s*(?:is|are|does|do)|define|explain|meaning\s*of|what's)\s*(?:the\s+|a\s+|an\s+|meant\s*by\s*)?(.+?)(?:\s*mean(?:s|ing)?)?$", t)
    if not m:
        return None
    for pattern, i in TERMS.items():
        if re.fullmatch(pattern, m.group(1).strip()):
            name, text = GLOSSARY[i]
            return Reply('answer', f'{name}: {text}', reading={'Question type': 'Definition'}, source={'Analysis': 'Dashboard glossary'}, topic='definition', follow=['Why are night operations losing money?'])
    return None


def help_():
    return Reply('answer', 'I answer questions about night delivery from fixed calculations. I am not an AI chatbot, and I say so when I cannot answer', evidence=[f'{k}: {v[0]}' for k, v in EXAMPLES.items()], reading={'Question type': 'Help'}, topic='help')


# ---------- Dates ----------
# The page holds fixed periods, so "today" or "next month" is never matched to them. Nothing here reads the clock.

FIRST, RECORDED_END, FORECAST_END = date(2026, 9, 28), date(2026, 11, 22), date(2026, 12, 20)
MONTH = {'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'april': 4, 'june': 6, 'july': 7, 'august': 8, 'aug': 8, 'september': 9, 'sept': 9, 'sep': 9, 'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12}
MON = r'(' + '|'.join(sorted(MONTH, key=len, reverse=True)) + r')'
SPAN = r'(?:weeks?|months?|nights?|days?|quarters?|years?|fortnights?|week[\s-]*ends?)'
COUNT = r'(?:(?:couple\s*of|few|several|\d+|' + '|'.join(k for k in NUM if k not in ('a', 'an')) + r')\s*)?'
AHEAD = (rf'\b(?:over\s*|in\s*|for\s*|during\s*)?(?:the\s*)?(?:next|coming|upcoming|following)\s*{COUNT}{SPAN}\b|\bweek\s*after\s*next\b|\btomorrow\b|\btonight\b|\b(?:from\s*)(?:today|now|here|tomorrow)(?:\s*on(?:wards?)?)?\b'
         rf'|\b(?:in\s*)?(?:the\s*)?(?:near\s*)?future\b|\bupcoming\b|\bgoing\s*forward\b|\b{COUNT}{SPAN}\s*ahead\b|\blater\s*this\s*{SPAN}|\brest\s*of\s*(?:the|this)\s*(?:year|month)\b|\b(?:by\s*)?(?:the\s*)?(?:year[\s-]*end|end\s*of\s*(?:the\s*)?year)\b'
         r'|\b(?:in\s*)?(?:january|february|jan|feb)\b|\b(?:in\s*)?20(?:2[7-9]|[3-9]\d)\b|\b(?:at\s*|on\s*|over\s*)?(?:christmas|new\s*year(?:\s*\W?s)?(?:\s*(?:day|eve))?)\b')
SPARE = (r"\b(?:today|current|currently|existing|present)(?:\s*'?s)?\s*(?:night\s*|dark\s*|open\s*|store\s*|delivery\s*|paid\s*|four[\s-]*|4[\s-]*|16\s*|sixteen\s*)*(?:set-?ups?|plans?|operations?|operating\s*model|stores?|networks?|models?|fees?|configurations?|options?|break[\s-]*even)\b"
         r'|\bstores?\b[a-z\s]{0,24}\b(?:today|now|currently|at\s*(?:the\s*)?(?:moment|present))\b|\b(?:vs\.?|versus|against|than|with|to|beats?|as|like)\s*(?:it\s*is\s*|(?:they|things|we)\s*are\s*|what\s*we\s*(?:do|have)\s*)?(?:today|now)\b(?!\s*\W?s\s*(?:orders|demand|sales))')
NOW = (rf"\btoday(?:\s*'?s)?\b|\byesterday(?:\s*'?s)?\b|\blast\s*night\b|\bthis\s*(?:week|month|quarter|year|morning|evening|season)\b|\b(?:right|just|as\s*of)\s*now\b|\bcurrent(?:ly)?\b|\bat\s*(?:the\s*|this\s*)?(?:moment|present)\b|\bthese\s*days\b|\bnowadays\b"
       rf'|\breal[\s-]*time\b|\blive\s*(?:data|orders?|figures|numbers|status)\b|\bnow\s*$|\b{COUNT}{SPAN}\s*ago\b')
BEFORE = rf'\b(?:over\s*|in\s*|for\s*|during\s*)?(?:the\s*)?(?:last|past|previous|prior)\s*{COUNT}{SPAN}\b|\b(?:most\s*)?recent(?:ly)?\b(?!\s*(?:week|recorded))|\blately\b|\blatest\b(?!\s*(?:week|recorded))|\bso\s*far\b|\bto\s*date\b'
PERIODS = f'Recorded results cover {RECORDED_PERIOD}. The only forecast covers {FORECAST_PERIOD}.'


def _span(a, b):
    """'25 Nov 2026', '23–30 Nov 2026' or '25 Nov – 5 Dec 2026'."""
    if a == b:
        return f'{a.day} {a:%b %Y}'
    return f'{a.day}–{b.day} {b:%b %Y}' if a.month == b.month else f'{a.day} {a:%b} – {b.day} {b:%b %Y}'


def dates_in(t):
    """Calendar dates named in the text, as (first, last, matched words). None without a date, 'other' for another year or an unreadable date."""
    if re.search(r'\b(20[01]\d|202[0-5])\b(?!\s*(night\s*)?orders)', t) and not re.search(r'₹|\bdemand\b', t):
        return 'other'
    end = r'(?:\s*(?:st|nd|rd|th))?'
    m = (re.search(rf'\b(\d{{1,2}}){end}\s*(?:of\s*)?{MON}?\s*(?:2026\s*)?(?:-|to|and|until|till|through)\s*(?:the\s*)?(\d{{1,2}}){end}\s*(?:of\s*)?{MON}\b(?:\s*2026)?', t))
    first = re.search(rf'\bfirst\s*week\s*(?:of|in)\s*{MON}\b(?:\s*2026)?', t)
    if first:
        k = MONTH[first.group(1)]
        return date(2026, k, 1), date(2026, k, 7), first.group(0)
    try:
        if m:
            b = date(2026, MONTH[m.group(4)], int(m.group(3)))
            return date(2026, MONTH[m.group(2) or m.group(4)], int(m.group(1))), b, m.group(0)
        m = re.search(rf'\b{MON}\s*(\d{{1,2}}){end}\s*(?:-|to|and|until|till|through)\s*(?:{MON}\s*)?(\d{{1,2}}){end}\b(?!\d)(?:\s*,?\s*2026)?', t)
        if m:
            return date(2026, MONTH[m.group(1)], int(m.group(2))), date(2026, MONTH[m.group(3) or m.group(1)], int(m.group(4))), m.group(0)
        m = re.search(rf'\b(\d{{1,2}}){end}\s*(?:of\s*)?{MON}\b(?:\s*2026)?', t)
        if m:
            d = date(2026, MONTH[m.group(2)], int(m.group(1)))
            return d, d, m.group(0)
        m = re.search(rf'\b{MON}\s*(\d{{1,2}}){end}\b(?!\d)(?:\s*,?\s*2026)?', t)
        if m:
            d = date(2026, MONTH[m.group(1)], int(m.group(2)))
            return d, d, m.group(0)
        m = re.search(r'\b2026-(\d{2})-(\d{2})\b|\b(\d{1,2})[/.](\d{1,2})[/.](?:20)?26\b', t)
        if m:
            d = date(2026, int(m.group(1)), int(m.group(2))) if m.group(1) else date(2026, int(m.group(4)), int(m.group(3)))
            return d, d, m.group(0)
    except ValueError:
        return 'other'
    m = re.search(rf'\b{MON}\b(?:\s*2026)?', t)
    if m:
        k = MONTH[m.group(1)]
        return date(2026, k, 1), date(2026, k, calendar.monthrange(2026, k)[1]), m.group(0)
    return None


def _without(t, words):
    """The question with a time phrase taken out."""
    x = re.sub(rf'\s*\b(?:(?:over|in|for|during|on|at|by|from|of)\s*(?:the\s*)?)?{re.escape(words.strip())}', ' ', t)
    return re.sub(r'\s+', ' ', x).strip(' ,')


def _works(question, ctx, lab):
    """A suggestion is offered only when the page can answer it."""
    if len(question.split()) < 2:
        return None
    r, _ = respond(question, ctx, lab)
    if r.kind != 'answer':
        return None
    x = re.sub(r'\b(' + '|'.join([*A.CITY_ALIASES]) + r')\b', lambda m: m.group(0).title(), question)
    return x[0].upper() + x[1:]


def when(t, ctx, lab):
    """Questions about a time the page has no figures for, or that needs its exact dates. Returns a reply, or None to carry on."""
    has = lambda p: bool(re.search(p, t))
    topic = topic_of(t, slots_of(t))
    whatif = topic in SCENARIO or topic in ('breakeven', 'exit')
    m = re.search(AHEAD, t)
    if m:
        words = re.sub(r'^(over|in|for|during|the|at|on|by)\s+(the\s+)?', '', m.group(0).strip())
        words = re.sub(r'^(january|february|jan|feb|christmas|new year)', lambda x: x.group(0).title(), words)
        same = _works(_without(t, m.group(0)), ctx, lab)
        return decline(f'There is no forecast for “{words}”. The only forecast covers {FORECAST_PERIOD}' + (', and every plan result and what-if uses those 28 nights.' if whatif else '.'), [x for x in (same, 'What is the demand forecast?', 'Orders in week 8') if x][:3],
                       evidence=['Orders recorded after 22 Nov 2026 are not in this dashboard, so later periods cannot be estimated or checked here.'] + ([f'“{same}” answers for {"28 Sep – 22 Nov 2026" if topic is None else "23 Nov – 20 Dec 2026"}, not for “{words}”.'] if same else []), topic='dates')
    plain = re.sub(SPARE, ' ', t)
    m = re.search(NOW, plain)
    if m:
        words = m.group(0).strip()
        follow = [_works(_without(t, words), ctx, lab), 'Orders in week 8', 'What is the demand forecast?']
        return decline(f'There are no figures for “{words}”. {PERIODS}', [x for x in follow if x][:3], evidence=[f'“{follow[0]}” answers for those dates, not for “{words}”.'] if follow[0] else [], topic='dates')
    m = re.search(BEFORE, plain)
    if m and not has(r'\brecorded\b|\bof\s*the\s*(study|data|test|experiment|period|forecast)\b|\b(first|opening|week\s*[1-8])\b'):
        words = re.sub(r'^(over|in|for|during|the)\s+(the\s+)?', '', m.group(0).strip())
        n = re.search(r'\b(\d+|' + '|'.join(NUM) + r')\b\s*(weeks?|nights?|days?)', words)
        weeks = 1 if re.search(r'\bweek\b|\brecent|\blate', words) else None
        if n:
            k = number(n.group(1)) / (1 if n.group(2).startswith('week') else 7)
            weeks = int(k) if k in range(1, 8) else None
        rest = _without(t, m.group(0))
        last = f'weeks {9 - weeks} to 8' if weeks and weeks > 1 else 'week 8'
        full = f'{rest} in {last}' if rest and rest not in ('and', 'what about', 'how about') else f'{rest} {last}'.strip()
        options = []
        if weeks:
            a = _works(full, ctx, lab)
            options.append((f'Yes, {_span(RECORDED_END - timedelta(days=7 * weeks - 1), RECORDED_END)}', a or f'Orders in {last}'))
        a = _works(rest, ctx, lab)
        options.append(('The full recorded period, 28 Sep – 22 Nov 2026', a or 'Orders by week'))
        ask = f'Do you mean the last recorded {"week" if weeks == 1 else f"{weeks} weeks"}?' if weeks else 'Do you want the full recorded period instead?'
        return clarify(f'Recorded data ends on 22 Nov 2026, so I cannot match “{words}” to it. {ask}', options, topic='dates')
    if has(rf'\b(early|mid|middle\s*of|late|end\s*of|beginning\s*of|start\s*of|(second|third|fourth|last)\s*(week|half)\s*(of|in))[\s-]*(the\s*)?{MON}\b'):
        return clarify(f'Give a first and a last date, for example “forecast for 1 to 7 December”. {PERIODS}', topic='dates')
    d = dates_in(t)
    if d == 'other':
        return decline(f'That date is not in this dashboard. {PERIODS}', ['Orders by week', 'What is the demand forecast?'], topic='dates')
    if d:
        a, b, words = d
        if b < a:
            return clarify(f'Those dates run backwards. {PERIODS}', topic='dates')
        if a >= FORECAST_END and has(rf'\b(after|since|beyond|from)\s*(the\s*)?{re.escape(words)}'):
            return decline(f'The forecast ends on 20 Dec 2026. {PERIODS}', ['What is the demand forecast?'], topic='dates')
        if has(rf'\b(after|since|beyond|before|until|till|up\s*to|by)\s*(the\s*)?{re.escape(words)}'):
            return clarify(f'Give a first and a last date, for example “forecast for 1 to 7 December”. {PERIODS}', topic='dates')
        if a > FORECAST_END or b < FIRST:
            return decline(f'There are no figures for {_span(a, b)}. {PERIODS}', ['What is the demand forecast?', 'Orders by week'], topic='dates')
        if whatif and (a, b) != (RECORDED_END + timedelta(days=1), FORECAST_END):
            same = _works(_without(t, words), ctx, lab)
            return decline(f'Plan results and what-ifs cover the full {FORECAST_PERIOD}. They are not split by date.', [same or 'What does the recommended pilot earn?'], topic='dates')
        if topic == 'forecast' or a > RECORDED_END:
            if b <= RECORDED_END and not has(r'\baccura|\berror|\breliab|\bright\b'):
                return decline(f'{_span(a, b)} is before the forecast starts. {PERIODS}', ['What is the demand forecast?', 'Orders by week'], topic='dates')
            if a <= RECORDED_END and not re.fullmatch(rf'{MON}(\s*2026)?', words.strip()):
                return clarify(f'Those dates cover both recorded results and the forecast. Ask for each one separately. {PERIODS}', topic='dates')
            return None
        if a >= FIRST and b <= RECORDED_END:
            i, j = (a - FIRST).days // 7 + 1, (b - FIRST).days // 7 + 1
            i0, j1 = FIRST + timedelta(days=7 * i - 7), FIRST + timedelta(days=7 * j - 1)
            weeks = f'week {i}' if i == j else f'weeks {i} to {j}'
            full = _works(re.sub(rf'\b(?:(?:on|in|for|from|between|during|of|starting|beginning)\s*(?:the\s*)?)*(?:week\s*(?:of|starting|beginning|from)?\s*)?{re.escape(words)}', f'in {weeks}', t), ctx, lab)
            return clarify(f'Recorded results are kept by week, not by date. {_span(a, b)} {"falls in" if (a, b) != (i0, j1) else "is"} {weeks}{"" if (a, b) == (i0, j1) else f" ({_span(i0, j1)})"}.', [(f'Show {weeks}, {_span(i0, j1)}', full or f'Orders in {weeks}')], topic='dates')
    m = re.search(rf'\b(?:in|over|for|within|during|after|of)\s*(?:the\s*)?(\d+|{"|".join(NUM)})\s*(?:full\s*)?(weeks?|nights?|days?|months?|years?)\b', t)
    if m and (whatif or topic == 'forecast'):
        k = number(m.group(1)) * {'w': 7, 'n': 1, 'd': 1, 'm': 0, 'y': 0}[m.group(2)[0]]
        if k != 28 and not (topic == 'forecast' and has(r'\baccura')) and not (k == 1 and topic in ('breakeven', 'workload')):
            return decline(f'Forecasts and plan results are for 28 nights, {FORECAST_PERIOD.split(" (")[0]}. There is no result for {m.group(1)} {m.group(2)}.', [x for x in (_works(_without(t, m.group(0)), ctx, lab), 'What is the demand forecast?') if x], topic='dates')
    return None


# ---------- Conversation ----------

HANDLERS = {'biggest_cost': biggest_cost, 'overview': overview, 'best_fee': best_fee, 'retention': retention, 'plan': plan, 'fee': fee, 'rider': rider, 'delay': delay, 'best': best, 'compare': compare, 'why_plan': why_plan, 'reject': reject, 'screen': screen, 'workload': workload, 'switch': switch, 'invalidate': invalidate, 'expand': expand, 'exit': exit_,
            'recommend': recommend, 'which_stores': which_stores, 'which_close': which_close, 'breakeven': breakeven, 'cases': cases, 'experiment': experiment, 'forecast': forecasts, 'why_loss': why_loss, 'why_other': why_other, 'attention': attention, 'better': better,
            'demand': lambda *a: conditions_change(*a, 'demand'), 'closure': lambda *a: conditions_change(*a, 'closure'), 'saving': lambda *a: conditions_change(*a, 'saving'), 'response': lambda *a: conditions_change(*a, 'response')}
SCENARIO = {'best_fee', 'retention', 'plan', 'fee', 'rider', 'best', 'compare', 'why_plan', 'reject', 'screen', 'workload', 'switch', 'invalidate', 'recommend', 'which_stores', 'cases', 'demand', 'closure', 'saving', 'response', 'expand'}
# What a follow-up may change in each topic. Anything else in the follow-up starts a new question.
KEEPS = {'rider': ('plans', 'fee', 'cases', 'amount', 'percent', 'city'), 'delay': ('minutes', 'city', 'percent'), 'plan': ('plans', 'fee', 'cases', 'city'), 'fee': ('plans', 'fee', 'cases'), 'best': ('cases',), 'compare': ('plans', 'fee'), 'workload': ('plans', 'fee', 'cases', 'city'),
         'breakeven': ('plans', 'fee', 'city'), 'reject': ('plans', 'fee'), 'screen': ('cases', 'amount'), 'cases': ('cases',), 'forecast': ('city',), 'demand': ('plans', 'fee', 'cases', 'percent'), 'closure': ('plans', 'fee', 'cases', 'percent'), 'saving': ('plans', 'fee', 'cases', 'percent'),
         'response': ('plans', 'fee', 'cases', 'percent'), 'switch': ('plans', 'fee'), 'recommend': ('plans', 'fee', 'cases', 'city'), 'why_loss': ('city',), 'attention': ()}
SAY = {'plans': lambda v: '; '.join(f'{sum(s)} stores ({S.describe_stores(s)})' for s, *_ in v), 'fee': lambda v: 'the existing delivery-fee policy' if v == 'today' else fee_name(v), 'cases': lambda v: words_of(v) + ' case', 'amount': lambda v: f'₹{v:g} per order', 'percent': lambda v: f'{v:g}%',
       'minutes': lambda v: f'{v:g} minutes', 'city': words_of}
CANONICAL = {'overview': 'Summarise the main findings', 'biggest_cost': 'What is the biggest cost at night?', 'best_fee': 'Which delivery fee is best?', 'rider': 'What happens if rider costs increase by ₹5?', 'delay': 'What happens if deliveries take two minutes longer?',
             'invalidate': 'What could invalidate the recommended pilot?', 'plan': 'What does the recommended pilot earn?', 'fee': 'What is the contribution at a ₹35 fee?', 'best': 'Which plan performs best under Moderate Downside?', 'compare': 'Compare the pilot with the current operation',
             'why_plan': 'Why is the pilot recommended?', 'reject': 'Why recommend 3333 instead of 3223?', 'screen': 'How many plans pass both checks?', 'workload': 'Is workload within the historical peak workload with 3333?', 'expand': 'Should management expand night operations?',
             'exit': 'Should we stop the night service?', 'breakeven': 'Will demand be enough to break even?', 'forecast': 'What is the demand forecast?', 'experiment': 'Did free delivery pay for itself?', 'why_loss': 'Why are night operations losing money?',
             'why_other': 'Why are night operations losing money?', 'attention': 'Which city needs the most attention?', 'better': 'Which city needs the most attention?', 'demand': 'What happens if demand falls 10%?', 'recommend': 'What should management do?'}
TOPIC_NAME = {'rider': 'rider cost what-if', 'delay': 'delivery delay what-if', 'plan': 'plan result', 'fee': 'delivery fee what-if', 'best': 'best plan', 'compare': 'plan comparison', 'workload': 'store workload', 'breakeven': 'break-even', 'reject': 'plan check', 'screen': 'plans that meet limits',
              'cases': 'planning case', 'forecast': 'demand forecast', 'demand': 'demand what-if', 'closure': 'closure what-if', 'saving': 'cost saving what-if', 'response': 'fee response what-if', 'switch': 'when plans change order', 'recommend': 'recommendation', 'why_loss': 'why nights lose money', 'experiment': 'experiment'}


def new_context():
    """The start of a conversation. Holds only what was understood, never the text of a question."""
    return {'topic': None, 'slots': {}, 'query': None, 'seen': {}, 'about': None}


def _measure(q, slots):
    """True when a question names a recorded measure. "₹35 fee" and "rider cost up ₹5" set a what-if instead."""
    return 'metric' in q.named and not (set(q.metrics) <= {'fees', 'riders'} and ('fee' in slots or 'amount' in slots))


def _follow_up(t, slots, ctx):
    """True when a question only makes sense with the one before it."""
    if re.match(LEAD, t) or re.search(r'\b(both|them|those|the\s*two|that|it)\b', t) and len(t.split()) <= 6:
        return True
    if ctx['topic'] == 'lookup' and re.fullmatch(r'(?:(?:and|now|ok|then)\s*)*' + SWAP, t):
        return True
    q = A.parse(t)
    if re.match(SOFT_LEAD, t) and not _measure(q, slots):
        return True
    return len(t.split()) <= 4 and 'metric' not in q.named and bool(q.named or slots) and not re.search(r'\bplans?\b|\bforecast|\bwhy\b|\bfree\b', t)


def respond(question, ctx, lab):
    """Answer one question. ctx: new_context() or the context returned last time. Returns (Reply, new context)."""
    ctx = ctx or new_context()
    text = str(question or '').strip()
    t = tidy(text)
    if not t:
        return clarify('Type a question, or pick an example.'), ctx
    if len(t.split()) > MAX_WORDS or len(t) > 400:
        return clarify('That is long for me. Ask one thing at a time, in a sentence.'), ctx
    for pattern, message in PRIVATE:
        if re.search(pattern, t):
            return decline(message, SAFE_FOLLOW, private=True, topic='private'), ctx
    if re.match(HELP, t):
        return help_(), ctx
    if re.fullmatch(r'(and\s*)?how\s*(many|much)(\s*(is|are|was|were)\s*(it|that|there|they))?', t):
        return clarify('How many of what? Name a measure, for example orders, late orders or repeat customers.', [('Orders at night',) * 2, ('Late orders at night',) * 2]), ctx
    fact = known_fact(t) or not_in_data(t, lab) or when(t, ctx, lab)
    if fact:
        return fact, ctx
    other = re.search(A.OTHER_CITIES, t)
    if other:
        return decline(f'{other.group(0).title()} is not in the data. The night service was studied in {words_of(CITIES)}.', ['Which city needs the most attention?']), ctx
    typo = misspelt_city(t)
    if typo:
        fixed, wrong, right, more = t, [], [], typo
        while more:
            fixed = re.sub(rf'\b{more[0]}\b', more[1], fixed)
            wrong.append(f'“{more[0]}”')
            right.append(more[1])
            more = misspelt_city(fixed.lower()) if len(right) < 4 else None
        fixed = re.sub(r'\b(' + '|'.join(A.CITY_ALIASES) + r')\b', lambda m: m.group(0).title(), fixed)
        return clarify(f'I do not know {words_of(wrong)}. Did you mean {words_of(right)}?', [(f'Yes, {words_of(right)}', fixed[0].upper() + fixed[1:])], follow=[]), ctx
    d = definition(t)
    if d:
        return d, ctx
    slots = slots_of(t)
    follow = _follow_up(t, slots, ctx)
    topic = topic_of(t, slots)
    if follow and (topic is None or topic in ('plan', 'fee', 'why_other', 'whatif') or re.match(r'^\s*(and|what\s*about|how\s*about|under|compare)\b', t) and topic in ('compare',)):
        done = _continue(t, slots, topic, ctx, lab)
        if done:
            return done
    if topic == 'rider_and_delay':
        return clarify('These are two different what-ifs: the data does not link delivery minutes to money. Which one first?', [(f'What happens if rider costs rise ₹{slots["amount"]:g} per order?',) * 2, (f'What happens if deliveries take {slots["minutes"]:g} minutes longer?',) * 2]), ctx
    if topic == 'whatif' and re.search(r'\b(order\s*values?|baskets?|aov|commission|discounts?|packag\w+|rent|prices?|staff|wages?|salar\w+|electricity)\b', t):
        return decline('That change was not modelled. A what-if can move demand, delivery fee, open stores, rider cost, or the orders and store cost kept after a closure.', ['What happens if demand falls 10%?', 'What happens if rider costs increase by ₹5?', 'What is the contribution at a ₹35 fee?'], topic='whatif'), ctx
    if topic == 'whatif':
        return clarify('I can test one change at a time. Which one do you mean?', [('Rider cost', 'What happens if rider costs increase by ₹5?'), ('Delivery time', 'What happens if deliveries take two minutes longer?'), ('Delivery fee', 'What is the contribution at a ₹35 fee?'), ('Demand', 'What happens if demand falls 10%?')]), ctx
    if topic:
        carried = {}
        if (re.match(LEAD, t) or re.search(r'\bon\s*top\b|\bas\s*well\b|\btoo$|\balso\b|\b(for|of|with|in|to)\s*(that|this|it)\b|\b(is|are|does|do|would|will|can|could)\s*(it|that|this)\b|\b(that|this|same)\s*(plan|set-?up|option|configuration)\b', t)) and 'plans' not in slots and topic in ('rider', 'workload', 'demand', 'closure', 'saving', 'response', 'breakeven') and ctx['slots'].get('plans'):
            carried = {k: ctx['slots'][k] for k in ('plans', 'fee', 'cases') if k in ctx['slots'] and k not in slots}      # "and with rider cost up ₹3?" keeps the plan
        return _topic(t, {**carried, **slots}, topic, ctx, lab, carried)
    return _lookup(t, t, None, ctx, lab)


def _topic(t, slots, topic, ctx, lab, carried, q=None):
    q = q or A.parse(t, strict=False)
    if q.problem and re.search(r'outside the data|Nothing is left', q.problem):
        return clarify(q.problem), ctx
    if topic in ('breakeven', 'forecast') and {'percent', 'amount', 'minutes'} & set(slots):
        return clarify('I can test one change on a plan’s contribution, but not on this result. Which one do you mean?', [('Demand', 'What happens if demand falls 10%?'), ('Rider cost', 'What happens if rider costs increase by ₹5?'), ('Break-even as it stands', 'Will demand be enough to break even?')]), ctx
    if topic in SCENARIO:
        bad = _scenario_scope(q)
        if bad:
            return bad, ctx
        odd = unused_number(t, slots, topic)
        if odd:
            if re.fullmatch(r'\d{4}', odd):
                return clarify(f'“{odd}” is not an operating plan I can test. The four digits are stores in Bengaluru, Gurugram, Hyderabad and Mumbai, from 1 to 4 each.', [('3 stores per city', 'What is the contribution of 3333?'), ('Current operation', 'What does the current operation earn?')]), ctx
            return clarify(f'I did not understand what “{odd}” refers to, so I have not answered. Say what the number is, for example a ₹35 fee, 10% of orders or 2 minutes.', follow=['What does the recommended pilot earn?']), ctx
        closing = re.search(r'\bclos|\bshut|\bremov', t)
        if topic in ('plan', 'recommend') and len(slots.get('city', [])) > 1 and not closing:
            return clarify('Which city should I show? I can show one city of a plan, or all four together.', [(c, f'What does the recommended pilot earn in {c}?') for c in slots['city']]), ctx
        if topic not in ('rider', 'plan', 'workload', 'closure', 'recommend', 'demand', 'saving', 'response') and slots.get('city') and not closing:
            return clarify(f'Plans are set for all four cities together, so I cannot limit this to {words_of(slots["city"])}. Ask it for the network, or ask about that city’s own figures.',
                           [(f'Why is {slots["city"][0]} losing money at night?',) * 2, (f'Contribution per order in {slots["city"][0]} by week',) * 2]), ctx
    if topic == 'delay' and (q.values['wk'] or q.values['arm'] or 'Day' in q.values['band'] or q.add or q.only):
        return decline('A delay can be tested on all recorded night orders, in total or for one city. Weeks, daytime, test groups and exclusions are not available for it.', ['What happens if deliveries take two minutes longer?']), ctx
    if topic in ('attention', 'why_loss', 'better', 'why_other'):
        many = next((k for k in ('wk', 'arm', 'band') if len(q.values[k]) > 1), None)
        if many:
            return clarify(f'One at a time, please. Which {A.DIM_LABEL[many].lower()} should I use?', [(A.name(many, v), f'{t} {A.name(many, v).split(" ·")[0].replace("W", "week ") if many == "wk" else A.name(many, v)}') for v in q.values[many]] if many != 'wk' else []), ctx
    unread = unread_words(t)
    r = HANDLERS[topic](lab, t, slots, q)
    if unread and r.kind == 'answer':
        ask_ = CANONICAL.get(topic, CANONICAL['recommend'])
        return clarify(f'I did not understand {words_of("“" + x + "”" for x in unread[:3])}, so I have not answered: leaving words out could change the meaning. Is this what you mean?', [(ask_, ask_), ('What can I ask?', 'help')], topic=topic), ctx
    if topic in SCENARIO and r.kind == 'answer' and r.reading:
        r.reading.setdefault('Period', FORECAST_PERIOD)
    r.kept = [SAY[k](v) for k, v in carried.items() if k in SAY] + r.kept
    if r.kept and topic in TOPIC_NAME and carried:
        r.kept.insert(0, TOPIC_NAME[topic])
    if r.kind == 'unsupported':
        return r, ctx
    seen = {'plans': (ctx['seen'].get('plans', []) if carried else []) + [p for p in slots.get('plans', [])]}
    q.text = q.rest = ''
    return r, {'topic': topic, 'slots': slots, 'query': None, 'seen': seen, 'about': q}


def _lookup(t, text, prior, ctx, lab):
    r, q = lookup(lab, t, text, prior)
    if q is None:
        return r, ctx
    if r.kind == 'answer' and re.search(r'\bper\s*(active\s*|night\s*)?(customer|buyer|user|shopper)\b', t) and not {'freq', 'cm_customer'} & set(q.metrics):
        return clarify('Per customer, I can show orders and contribution only. Which one do you mean?', [('Orders per active customer',) * 2, ('Contribution per active customer',) * 2]), ctx
    seen = {k: list(v) for k, v in ctx['seen'].items()} if prior is not None else {}
    for k in ('city', 'band', 'wk', 'arm'):
        new = q.values[k] or ([q.highlight] if q.key == k and q.highlight is not None else [])
        seen[k] = [v for v in seen.get(k, []) if v not in new] + list(new)
    q.rest = ''
    q.text = ''                                            # the words of a question are not needed for a follow-up
    return r, {'topic': 'lookup', 'slots': {}, 'query': q, 'seen': seen, 'about': None}


def _continue(t, slots, topic, ctx, lab):
    """A follow-up: fill what is missing from the earlier question. Returns None when it is really a new question."""
    last = ctx['topic']
    q = A.parse(t)
    if last is None:
        if q.problem and 'recognised' not in q.problem:
            return None
        if topic in ('plan', 'fee', 'whatif'):
            return None
        if 'metric' in q.named or (topic is None and not re.match(LEAD, t) and not re.match(SOFT_LEAD, t)):
            return None
        return clarify('There is no earlier question to build on. Ask the full question, for example with a measure and a city.', [('Contribution per order in Mumbai',) * 2, ('Orders by week',) * 2]), ctx
    if re.fullmatch(r'(and\s*|but\s*)?why(\s*(is|was)\s*(that|this|it))?(\s*so)?', t):
        if last == 'lookup':
            p = ctx['query']
            if set(p.metrics) & A.CONTRIBUTION and not p.add and not p.only and len(p.values['city']) < 2 and not p.values['band'] == ['Day']:
                city = p.values['city'] or ([p.highlight] if p.key == 'city' and p.highlight else [])
                full = f"why did {city[0] if city else 'night operations'} lose money" + (f' in week {p.values["wk"][0]}' if len(p.values['wk']) == 1 else '')
                r, new = _topic(full, slots_of(full), 'why_loss', ctx, lab, {})
                r.kept = [A.METRICS[p.metrics[0]][0], *city] + r.kept
                return r, new
            return decline('The records show what happened, not why it happened.', ['Why are night operations losing money?', 'Which city needs the most attention?']), ctx
        if last == 'attention':
            d = lab.df[(lab.df.city != 'All') & (lab.df.band == 'Night') & (lab.df.wk == 0) & (lab.df.arm == 'All')]
            city = d.loc[d.unit.idxmin()].city
            full = f'why did {city} lose money'
            r, new = _topic(full, slots_of(full), 'why_loss', ctx, lab, {})
            r.kept = [f'{city}, which loses most per order']
            return r, new
        if last in ('plan', 'recommend', 'best', 'compare', 'expand'):
            r, new = _topic('why is the pilot recommended', {}, 'why_plan', ctx, lab, {})
            r.kept = ['the recommended pilot']
            return r, new
        return clarify('What should I explain?', [(x, x) for x in ('Why are night operations losing money?', 'Why is the pilot recommended?')]), ctx
    both = bool(re.search(r'\b(both|them|these|those|the\s*two)\b', t))
    if last == 'lookup' or _measure(q, slots):
        prior = ctx['query']
        if prior is None:
            return None if 'metric' in q.named else (_other(last), ctx)
        if topic in ('plan', 'fee'):
            return None
        if both:
            for k in ('city', 'band', 'wk', 'arm'):
                pair = ctx['seen'].get(k, [])[-2:]
                if len(pair) == 2 and not prior.values[k][1:]:
                    p = replace(prior, values={**prior.values, k: pair}, key=None, second=None, highlight=None, rank=None, add={}, only={})
                    words = re.sub(r'\b(both|them|these|those|the\s*two)\b', '', t)
                    return _lookup(words, words, p, ctx, lab)
            if not any(len(v) > 1 for v in prior.values.values()):
                return clarify('Which two should I compare? Only one has been mentioned so far.', [('Contribution per order: Mumbai vs Bengaluru',) * 2, ('Orders at night vs day',) * 2]), ctx
        words = re.sub(r'^\s*(and|also|then|plus|now|but|no\b,?|sorry,?|actually,?|instead|rather|ok(ay)?,?|i\s*meant?|i\s*mean)\s*', '', re.sub(FIX + r'\W*', '', t) if re.match(FIX, t) else t)
        swap = re.fullmatch(SWAP, words.strip())
        if swap:                                           # the same measure as a total, or per order
            back = {v: k for k, v in A.PER_ORDER_MAP.items()}
            m = (back if swap.group(1) in ('total', 'overall') else A.PER_ORDER_MAP).get(prior.metrics[0], prior.metrics[0])
            if m == prior.metrics[0]:
                return clarify(f'{A.METRICS[m][0]} cannot be shown that way. Which measure should I use?', follow=['Contribution per order by city', 'Orders by city']), ctx
            name = 'sales' if m == 'gmv' else A.METRICS[m][0].lower()
            return _lookup(name, name, prior, ctx, lab)
        words = re.sub(r'\b(instead|please)\b', '', words)
        if re.search(r'\b(share|percent\w*|proportion|rate)\b', words) and not re.search(r'\b(late|on[\s-]*time|repeat)\b', words) and prior.metrics[0] not in ('orders', 'share'):
            pair = {'late': 'late rate', 'late_rate': 'late rate', 'ontime': 'on-time rate', 'service': 'on-time rate', 'repeaters': 'repeat rate', 'active': 'repeat rate'}.get(prior.metrics[0])
            if not pair or prior.metrics[0] == 'active':
                return clarify(f'A share of what? I cannot turn {A.METRICS[prior.metrics[0]][0].lower()} into a share here.', [('Per order instead', 'Rider cost per order'), ('Share of orders placed at night', 'What share of orders come at night?')]), ctx
            words = re.sub(r'\b(as\s*)?(a\s*|the\s*)?(share|percent\w*|proportion|rate)(\s*of\s*(all\s*|the\s*|total\s*)?(orders|deliveries))?\b', pair, words)
        other = A.parse(words)
        if re.match(r'^\s*(?:and\s*)?(?:compared?\s*(?:it\s*|that\s*)?(?:to|with)|vs\.?|versus|against|than)\b', t):    # "versus Mumbai?" adds to the city already asked about
            for k in ('city', 'wk'):
                if len(prior.values[k]) == 1 and len(other.values[k]) == 1 and other.values[k] != prior.values[k]:
                    words += f' and {"week " if k == "wk" else ""}{prior.values[k][0]}'.lower()
        fresh = A.parse(words)
        if not fresh.named and not fresh.add and not fresh.only:
            return clarify('I did not find a city, week, hours, group or measure in that follow-up.', follow=['Show that by week', 'What about daytime?']), ctx
        r, new = _lookup(words, words, prior, ctx, lab)
        got = r.lookup.query if r.lookup is not None else None
        if got is not None and 'key' in fresh.named and fresh.key not in (got.key, got.second):
            measure, dim = A.METRICS[got.metrics[0]][0], A.DIM_LABEL[fresh.key].lower()
            plain = {'control': 'paid delivery', 'free_delivery': 'free delivery'}
            return clarify(f'I can compare one thing at a time. Which one should I show by {dim}?', [(f'{A.name(got.key, v)}, by {dim}', f'{measure} by {dim} for {f"week {v}" if got.key == "wk" else plain.get(v, v)}') for v in got.values[got.key][:4]]), ctx
        return r, new
    if last == 'experiment' and (q.named & set(A.KEY) | ({'wk'} if q.key == 'wk' else set())):
        r, new = _topic(t, slots, 'experiment', ctx, lab, {})
        r.kept = ['experiment']
        return r, new
    if last == 'forecast' and q.key == 'wk':
        r, new = _topic('forecast ' + t, slots, 'forecast', ctx, lab, {})
        r.kept = ['demand forecast']
        return r, new
    if last in ('why_loss', 'attention') and q.named & set(A.KEY) and ctx.get('about') is not None:
        about = A.parse(re.sub(LEAD, '', t).strip() or t, ctx['about'])
        about.named -= {'metric'}
        r, new = _topic(t, slots, last, ctx, lab, {}, about)
        r.kept = [TOPIC_NAME.get(last, 'which city needs attention')]
        return r, new
    allowed = KEEPS.get(last)
    new = {k: v for k, v in slots.items() if allowed and k in allowed}
    if not allowed or not new:
        if both and last in ('plan', 'compare') and len(ctx['seen'].get('plans', [])) >= 2:
            s = {'plans': ctx['seen']['plans'][-2:]}
            return _topic(t, s, 'compare', ctx, lab, s)
        if last == 'rider' and re.search(r'\b\d+\b', t):
            new = {'amount': number(re.search(r'\b\d+(?:\.\d+)?\b', t).group(0))}
        elif last == 'delay' and re.search(rf'\b{N}\b', t):
            new = {'minutes': number(re.search(rf'\b{N}\b', t).group(1))}
        else:
            return _other(last), ctx
    if last in ('plan', 'recommend', 'compare') and both and len(ctx['seen'].get('plans', [])) >= 2:
        s = {'plans': ctx['seen']['plans'][-2:]}
        return _topic(t, s, 'compare', ctx, lab, s)
    old = {k: v for k, v in ctx['slots'].items() if k not in {**slots, **new} and k in (allowed or ()) + ('minutes', 'amount', 'way', 'lost', 'faster')}
    new = {**new, **{k: slots[k] for k in ('way', 'lost', 'faster') if k in slots}}
    if 'amount' in new:
        old.pop('percent', None)
    if 'plans' in new and 'fee' not in new and last in ('plan', 'compare', 'recommend') and new['plans'][0][1] is None and not new['plans'][0][2] and ctx['slots'].get('fee') is None:
        own = next((p[1] for p in ctx['slots'].get('plans', []) if p[2]), 35 if last == 'recommend' else None)
        if own is not None:
            old['fee'] = own
    if last == 'fee' and 'plans' in new:
        last = 'plan'
    last = 'plan' if last == 'recommend' else last
    return _topic(t, {**old, **new}, last, ctx, lab, old)


def _other(last):
    hint = {'experiment': 'The experiment is read for all cities together, by week or for daytime buying.', 'forecast': 'The forecast covers night orders, in total or by city.'}.get(last, '')
    return clarify(f'I am not sure how that changes the last question. {hint} Please ask it in full.'.replace('  ', ' '), follow=['What does the recommended pilot earn?', 'Orders by week'])
