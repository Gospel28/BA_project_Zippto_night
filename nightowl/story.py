"""Page summaries, sources, orders per hour and daytime test results. Presentation only.

Every figure is read or divided from the validated aggregates already used on the pages, so summaries follow the filters.
Five views connect the pages: what happened, why, what free delivery changed, what demand was forecast, what to consider.
"""
import pandas as pd

from . import delivery as D
from .data import OUT, RUNS
from .metrics import select
from .ui import lakh, money

NIGHTS = 56
VIEW = {
    'Demand and Customer Intelligence': 'demand and customers',
    'Operational Performance': 'delivery performance',
    'Financial Intelligence': 'cost drivers',
    'Experiment Analysis': 'experiment results',
    'Demand Forecasting': 'demand forecast',
    'Interactive Decision Simulator': 'management options',
    'Ask the Data': 'questions and answers',
}


CLOCK_HOURS = {'Night': 4, 'Day': 20, 'All': 24}        # night = 00:00 to 04:00, day = every other hour


def recorded_hours(band):
    """Hour-of-day slots with recorded demand: 4 at night, 18 by day. No order was recorded between 04:00 and 06:00.

    No source gives store opening hours, so an empty slot must not be described as closed.
    """
    return len(D.groups('hour', 'All', band))


def per_clock_hour(r):
    """Average orders per clock hour of the band, across the selected stores and customers."""
    return r.orders / ((7 if r.wk else NIGHTS) * CLOCK_HOURS[r.band])


def per_recorded_hour(r):
    """The same average over only the hour-of-day slots in which orders were recorded."""
    return r.orders / ((7 if r.wk else NIGHTS) * recorded_hours(r.band))


def daytime_effects():
    """Daytime results of the free-delivery test, as saved by the experiment stage: free minus paid, change since before launch."""
    folder = OUT.parent.parent / 'reports' / 'experiment' / RUNS['experiment'] / 'tables'
    g = pd.read_csv(folder / '47_daytime_randomised_groups.csv', encoding='utf-8-sig').set_index('experiment_group')
    t = pd.read_csv(folder / '49_daytime_change_inference.csv', encoding='utf-8-sig')
    t = t[t.comparison == 'Randomised treatment comparison'].set_index('metric')
    return g, t


def weekly_effects(df):
    """Free minus paid, week by week: extra orders (%), their likely range, and contribution change per customer before store costs."""
    size = pd.read_csv(OUT.with_name('groups.csv')).set_index('arm').assigned
    effect = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    rows = []
    for w in range(1, 9):
        f, p = (select(df, wk=w, arm=a).iloc[0] for a in ('free_delivery', 'control'))
        nf, np_ = size['free_delivery'], size['control']
        e = effect.loc[str(w)]
        rows.append({'week': w, 'free': f.orders / nf, 'paid': p.orders / np_, 'lift': (f.orders / nf) / (p.orders / np_) - 1,
                     'low': e.low95, 'high': e.high95, 'reliable': e.low95 > 0 or e.high95 < 0,
                     'contribution': (f.cm + f.fixed) / nf - (p.cm + p.fixed) / np_})
    return pd.DataFrame(rows)


def _demand(r):
    word = {'Night': 'night ', 'Day': 'day ', 'All': ''}[r.band]
    say = {'Night': 'Demand exists every night, but contribution depends on what each order earns and how many orders share a store’s cost.',
           'Day': 'Day orders are the comparison point. Night delivery has its own stores and costs, so judge it separately.',
           'All': 'Day orders dominate this view. Set Hours to Night to judge the night service on its own.'}[r.band]
    slots = '' if r.band == 'Night' else (f', or {per_recorded_hour(r):,.0f} across the {recorded_hours(r.band)} {"daytime " if r.band == "Day" else ""}'
                                          'hour-of-day slots with recorded demand')
    return ('Distribution of demand and repeat purchases',
            f'{r.orders:,.0f} {word}orders: about {per_clock_hour(r):,.0f} per {"daytime " if r.band == "Day" else ""}clock hour{slots}. '
            f'{r.repeat_rate:.0%} of customers ordered at least twice.', say)


def _operations(r):
    s = D.summary(r.city, r.band, r.wk, r.arm)
    promise = {'Night': '15 minutes', 'Day': '10 minutes', 'All': '10 minutes by day, 15 at night'}[r.band]
    say = ('Daytime figures are context only: the promise and the stores differ from the night service.' if r.band == 'Day' else
           'Use the night on-time share as the pilot’s reference. It does not show that fewer, busier stores could keep it.')
    return ('Delivery performance against the promised time',
            f'{r.service:.1%} arrive on time (promise: {promise}). Late orders are {s.late_minutes / s.late:.1f} minutes late on average.', say)


def _finance(r):
    before, store = (r.cm + r.fixed) / r.orders, r.fixed / r.orders
    if r.band == 'Day':
        return ('Contribution of a day order after direct costs',
                f'{money(before)} per order after rider pay and packaging. Daytime store costs are not in this data.',
                'Do not read this as the full daytime result, or as a like-for-like comparison with night.')
    if r.band == 'All':
        return ('Contribution per order, day and night combined',
                f'{money(r.unit)} per order after night store costs. Daytime store costs are not in this data.',
                'The larger daytime volume hides the night result. Set Hours to Night to see it.')
    if r.cm < 0:
        say = 'Closing the gap needs more earned per order, more orders per store or fewer store costs. These work together, so test them as one plan.'
    else:
        say = 'This selection covers its night store costs. One city, week or group does not show that the whole network would.'
    return ('Drivers of the night delivery result',
            f'An average order earns {money(before)} before store costs, against {money(store)} of night store cost.', say)


def _experiment(df):
    e = pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    w = weekly_effects(df)
    return ('Effect of free delivery on contribution',
            f'{e.loc["n", "free"] / e.loc["n", "control"] - 1:+.1%} orders per customer, but {money(e.loc["margin", "difference"])} contribution per '
            f'customer. The order uplift went from {w.lift.iloc[0]:+.0%} in week 1 to about zero in week 8.',
            'Judge offers on contribution, not orders. The test covers free against ₹25; it does not show how customers would react to ₹35.')


def _forecast():
    from .views.forecast import RANGE, _break_even
    be = _break_even()
    need = f' Break-even needs {be:,.0f}.' if be else ''
    return ('Forecast demand against night store costs',
            f'{RANGE["Central"]:,} orders were forecast for 28 nights, with a planning range of {RANGE["Lower"]:,} to {RANGE["Upper"]:,}.{need}',
            'Not within this range. Fees, store numbers or costs would also have to change.')


def page_summary(page, df, row=None):
    """(view, question, evidence, implication), or None where the page already opens with its own summary."""
    if page not in VIEW:
        return None
    text = {'Demand and Customer Intelligence': lambda: _demand(row), 'Operational Performance': lambda: _operations(row),
            'Financial Intelligence': lambda: _finance(row), 'Experiment Analysis': lambda: _experiment(df),
            'Demand Forecasting': _forecast,
            'Interactive Decision Simulator': lambda: (
                'Operating plan for a controlled pilot',
                'Every result here is hypothetical. It combines forecast demand with assumptions about fees, closures, costs and service.',
                'A positive projection confirms the calculation only. Stores, riders and customers still have to be tested.'),
            'Ask the Data': lambda: (
                'Evidence for a specific business question',
                'Each answer is labelled as recorded, experimental estimate, forecast, simulated or user assumption.',
                'Treat recorded answers as facts about that period, and simulated answers as something to test in a pilot.')}[page]()
    return (VIEW[page], *text)


# ---------- Where the figures come from ----------

_RUN = {k: f'run {v}' for k, v in RUNS.items()}
_CONTRIBUTION = 'Contribution (contribution margin, CM) = 22% of order value after discounts + delivery fees − rider pay − ₹7 packaging − ₹2,300 per store-night.'
SOURCES = {
    'Executive Overview': [
        'Recorded results: `nightowl/summary.parquet`, checked against Stage 3 unit economics (' + _RUN['economics'] + ').',
        'Recommendation, stress tests and store costs: Stage 8 scenario simulation (' + _RUN['scenarios'] + '), configuration 3333 at ₹35. '
        'Digits are stores in Bengaluru, Gurugram, Hyderabad and Mumbai.',
        'Forecast demand: Stage 7 (' + _RUN['forecasting'] + '). Free Delivery Experiment Results: Stage 5 (' + _RUN['experiment'] + ').',
        'Historical peak workload = 95th percentile (P95) of recorded orders per store-hour in each city.', _CONTRIBUTION],
    'Demand and Customer Intelligence': [
        'Recorded orders: `nightowl/summary.parquet`, 28 Sep – 22 Nov 2026, checked against Stage 4 (' + _RUN['business_questions'] + ').',
        'Orders per clock hour = orders ÷ days ÷ clock hours: 4 at night (00:00–04:00), 20 by day (04:00–24:00), 24 in total. The second figure '
        'divides by the hour-of-day slots with recorded demand only: 18 by day (06:00–24:00), 22 in total.',
        'No order was placed between 04:00 and 06:00 in the 16 weeks of data; only refunds were logged then. No source gives store opening '
        'hours, and the cost sheet lists a rider cost for both hours, so closure is not confirmed.',
        'Average order value (AOV) is the average value of goods in one order; sales are gross merchandise value (GMV).'],
    'Operational Performance': [
        'Delivery times: `nightowl/delivery_*.parquet`, checked against the Stage 2 exports (' + _RUN['eda'] + ').',
        'Likely ranges are 95% Wilson intervals. Differences between groups use a chi-square test of equal shares, at the 5% level.',
        'Historical peak workload = 95th percentile (P95) of recorded orders per store-hour. It describes past workload, not capacity.'],
    'Financial Intelligence': [
        'Recorded results: `nightowl/summary.parquet`, checked against Stage 3 unit economics (' + _RUN['economics'] + ').', _CONTRIBUTION,
        'Night store costs are shared between customer groups by each group’s share of night orders in that city and week.'],
    'Experiment Analysis': [
        'Stage 5 experiment (' + _RUN['experiment'] + '). All 42,000 assigned customers are included, whether or not they ordered (intent-to-treat).',
        'Likely ranges are individual 95% confidence intervals for the difference in customer averages. Average order value uses a linearised ratio.',
        'Weekly effects: `tables/35_weekly_decision_table.csv` in the same run. Contribution here is before night store costs.',
        'Daytime results: `tables/47` and `tables/49` in the same run. Each customer’s change (56 days before launch against 56 days after) is '
        'compared between groups with a Welch t-test. P-values are Holm-adjusted across the three daytime measures: orders 0.125, sales 0.037, '
        'share ordering 0.035.'],
    'Demand Forecasting': [
        'Stage 7 forecast (' + _RUN['forecasting'] + '). Method: weighted moving average over 7 nights (WMA 7), chosen from 11 methods.',
        'Its average error (WAPE) was 2.9% in a four-week check. The planning range uses the largest past four-week error; it is not a confidence interval.',
        'Break-even of 21,157 orders: Stage 8 (' + _RUN['scenarios'] + '), forecast city mix. 21,154: Stage 7, recorded city mix.'],
    'Interactive Decision Simulator': [
        'Assumptions and saved results: Stage 8 scenario simulation (' + _RUN['scenarios'] + '). Cautious, Expected and Optimistic are its '
        'Conservative, Planning and Optimistic cases.',
        'Forecast demand by city: Stage 7 (' + _RUN['forecasting'] + ').',
        'Orders = demand × fee effect × hours open × demand retained after slower delivery × demand retained after closures.',
        'Historical peak workload = 95th percentile (P95) of recorded orders per store-hour.', _CONTRIBUTION],
    'Ask the Data': [
        'Questions are read by fixed rules. No language model, external service or free-form query is used.',
        'Recorded results: `nightowl/summary.parquet` and `nightowl/delivery_*.parquet` (Stages 2 to 4). Experiment: Stage 5 (' + _RUN['experiment'] + ').',
        'Forecast: Stage 7 (' + _RUN['forecasting'] + '). Plans and what-ifs: Stage 8 calculation (' + _RUN['scenarios'] + ') and the checks of the Decision Simulator.',
        'Each answer names its analysis, period, scope and calculation.', _CONTRIBUTION],
}
