"""Business titles, readable labels and short interpretations for the 38 supporting charts.

Display only. The study files in reports/ are never changed: present() relabels the copy shown on screen and leaves every
plotted number as it is. Figures quoted in the notes are checked against the chart data by verify_communication.py.

Each note: title, x and y axis titles, one finding, one implication, what kind of figures it holds and which period.
caution = shown above the chart when its figures could be mistaken for the recommendation.
"""
import base64
import re
import textwrap

import numpy as np

from .explain import STRESS_NAME

RECORDED, EXPERIMENT, FORECAST, SIMULATED = 'Recorded results', 'Experiment', 'Forecast', 'Simulated'
WEEKS = '28 Sep – 22 Nov 2026'
AHEAD = '23 Nov – 20 Dec 2026'
FIXED = {'Financial Intelligence': 'This chart does not follow the sidebar filters.',
         'Experiment Analysis': 'Fixed study chart.',
         'Demand Forecasting': 'Fixed study chart: it does not follow the demand case chosen above.',
         'Interactive Decision Simulator': 'This chart does not follow your simulator settings.'}

MIX_KEY = 'B, G, H and M = stores open in Bengaluru, Gurugram, Hyderabad and Mumbai'
HALFWAY = 'Dotted line = halfway point'

F, E, D, S = FIXED


def _n(title, x, y, finding, meaning, kind, period, caution=None, **k):
    return dict(title=title, x=x, y=y, finding=finding, meaning=meaning, kind=kind, period=period, caution=caution, **k)


NOTES = {
    # ---------- Financial Intelligence ----------
    (F, '01_night_financial_waterfall'): _n(
        'Revenue and costs of an average night order', None, 'Rupees per order (₹)',
        'An average night order earns ₹48.71 before store costs, then carries ₹70.23 of night store cost.',
        'Store cost is the largest single item, so orders per store and the number of open stores deserve attention first.',
        RECORDED, WEEKS + ', night orders'),
    (F, '02_contribution_bridge'): _n(
        'Contribution difference between night and day orders', None, 'Rupees per order (₹)',
        'Contribution per order is ₹118.70 lower at night: ₹70.23 is store cost, ₹23.19 rider pay and ₹22.05 smaller baskets.',
        'Read the gap with care: daytime store costs are not in the data, so day and night are not fully like for like.',
        RECORDED, WEEKS + ', day and night orders'),
    (F, '03_store_profitability'): _n(
        'Night contribution by store', 'Contribution over 8 weeks (₹)', 'Store code',
        'Only 1 of 16 stores covered its night costs: SBEN01 in Bengaluru, by ₹637. '
        'Hyderabad and Gurugram stores make up 84% of the network loss.',
        'Review store numbers there first, but check whether customers would use another store.',
        RECORDED, WEEKS + ', night orders'),
    (F, '04_hourly_profitability'): _n(
        'Orders and contribution by hour of the day', 'Hour of day (IST)', ['Orders over 8 weeks', 'Contribution per order (₹)'],
        'Night orders fall from 12,281 in the hour after midnight to 2,963 in the hour after 3 am.',
        'Night store cost is shared out by orders, so every night hour shows about −₹22. This chart cannot show which hour to close.',
        RECORDED, WEEKS + ', all hours with orders (none between 4 am and 6 am)'),
    (F, '05_density_profitability'): _n(
        'Contribution of each store-night by number of orders', 'Orders in one store on one night', 'Contribution that night (₹)',
        'Of 896 store-nights, 141 covered their costs, and none of them had 30 orders or fewer.',
        'Busier stores cover more of their cost, but past busy nights do not prove that a store has spare capacity.',
        RECORDED, WEEKS + ', night orders'),
    (F, '06_store_break_even'): _n(
        'Orders per store against the break-even level', 'Store code', 'Orders per store per night',
        'Only SBEN01 reached its break-even level. Hyderabad and Gurugram stores average 22 to 24 orders a night and need 46 to 51.',
        'Those stores would need about twice the orders at today’s contribution per order before store costs, so growth alone is a weak answer.',
        RECORDED, WEEKS + ', night orders'),
    (F, '07_fixed_cost_coverage'): _n(
        'Share of night store cost covered, by store', 'Store cost covered (%)', 'Store code',
        'Bengaluru stores cover 95% to 100% of their store cost and Mumbai 80% to 89%. Gurugram and Hyderabad cover about half.',
        'The size of the problem differs by city, so follow any pilot city by city.',
        RECORDED, WEEKS + ', night orders'),
    (F, '08_refund_sensitivity'): _n(
        'Sensitivity of contribution to refunds', None, 'Contribution per order (₹)',
        'If Zippto bore every refund in full, night contribution would fall from −₹21.52 to −₹34.44 per order. Day would stay positive.',
        'This dashboard leaves refunds out, so confirm with finance who bears them.',
        'Recorded results with two assumed refund treatments', WEEKS),

    # ---------- Experiment Analysis ----------
    (E, '01_experimental_balance'): _n(
        'Similarity of the two groups before the test', 'Difference between groups (standardised)', None,
        'The largest difference before launch is 0.031, well inside the usual ±0.1 limit for similar groups.',
        'Later differences are therefore unlikely to come from who was placed in each group.',
        EXPERIMENT, 'before 28 Sep 2026', legend='Compared on'),
    (E, '02_treatment_effect_forest'): _n(
        'Effects of free delivery, with likely ranges', 'Free delivery compared with paid (%)', None,
        'Free delivery raised night orders per customer by 14.9%, but cut night contribution per customer by 31.0%.',
        'The extra orders did not replace the fees given up. Where a range crosses zero, as for average order value, no change is established.',
        EXPERIMENT, WEEKS + ', per customer, before store costs'),
    (E, '03_weekly_order_effect'): _n(
        'Night order uplift from free delivery, by week', 'Week of the test', 'Additional orders per customer',
        'The gain fell from 0.029 orders per customer in week 1 to about zero in week 8. The ranges for weeks 7 and 8 include zero.',
        'This fits a novelty effect, but the test cannot show the reason. Do not plan on a lasting gain.',
        EXPERIMENT, WEEKS + '. ' + HALFWAY),
    (E, '04_weekly_conversion_effect'): _n(
        'Increase in customers ordering at night, by week', 'Week of the test', 'Difference in share ordering (percentage points)',
        'The share of customers ordering was 2.0 points higher in week 1 and no longer higher in week 8.',
        'By the end of the test, free delivery was not bringing in more night customers than paid delivery.',
        EXPERIMENT, WEEKS + '. ' + HALFWAY),
    (E, '05_weekly_contribution_effect'): _n(
        'Contribution change from free delivery, by week', 'Week of the test', 'Contribution change per customer (₹)',
        'Contribution per customer was lower in every week: by ₹0.77 in week 1 and by ₹2.17 in week 8.',
        'The cost grew while the order uplift declined, which weakens the case for keeping free delivery on the same terms.',
        EXPERIMENT, WEEKS + ', before store costs. ' + HALFWAY),
    (E, '06_incremental_financial_waterfall'): _n(
        'Contribution impact of the additional orders', None, 'Change in contribution (₹)',
        'Free delivery added ₹2.12 L of goods margin but gave up ₹3.43 L in fees. After rider pay and packaging, contribution fell by ₹2.63 L.',
        'Any future offer should be judged on contribution, not on orders alone.',
        EXPERIMENT, WEEKS + ', estimate for the 21,098 free-delivery customers, before store costs'),
    (E, '07_daytime_purchasing_comparison'): _n(
        'Daytime orders before and after launch', None, 'Daytime orders per customer',
        'After launch, free-delivery customers placed 3.45 daytime orders each and paid-delivery customers 3.42. The gap is not reliable.',
        'Daytime orders show no reliable loss to night orders. The night-buyer panel was not randomised, so it only describes.',
        EXPERIMENT, 'before launch and ' + WEEKS),

    # ---------- Demand Forecasting ----------
    (D, '01_demand_stability'): _n(
        'Night orders per day and their variability', None, ['Night orders per day', 'Variation (%)'],
        'The 7-day average fell from 564 orders a night in week 1 to 505 in week 8. Variation within any 7 days stayed between 1.5% and 7.3%.',
        'Demand is steady enough for a short forecast, but it shows no growth to rely on.',
        RECORDED, WEEKS),
    (D, '02_weekday_seasonality'): _n(
        'Average night orders by weekday', None, 'Average night orders',
        'Wednesday is highest at 538.5 orders a night and Thursday lowest at 509.5, against an average of 524.',
        'Weekdays differ little, so demand gives no strong reason to open differently by weekday.',
        RECORDED, WEEKS),
    (D, '03_weekly_demand'): _n(
        'Night orders per week since launch', 'Week since launch', 'Night orders in the week',
        'Weekly orders fell 10%, from 3,946 in week 1 to 3,538 in week 8.',
        'Plan on recent weeks rather than on the launch week.',
        RECORDED, WEEKS),
    (D, '04_city_demand'): _n(
        'Night orders per day by city', None, 'Night orders per day',
        'Bengaluru (10,070) and Mumbai (8,973) placed 65% of all recorded night orders.',
        'Every city has 4 night stores, so stores in Gurugram and Hyderabad share out far fewer orders.',
        RECORDED, WEEKS),
    (D, '05_model_comparison'): _n(
        'Accuracy by forecasting method', 'Forecasting method', 'Average error (%)',
        'The chosen method had the lowest error in the four-week check, at 2.9%. A plain 14-night average did slightly better in the weekly checks.',
        'Several methods perform alike, so the forecast does not hinge on this choice.',
        'Forecast checks on recorded orders', WEEKS, legend='Check'),
    (D, '06_rolling_error_heatmap'): _n(
        'Forecast error in each weekly check', 'Weekly check (1 = earliest)', 'Forecasting method',
        'Errors ranged from 1.4% to 7.8%, and every method did worst in the first check.',
        'Use the planning range rather than a single figure: one week can miss by several percent.',
        'Forecast checks on recorded orders', WEEKS),
    (D, '07_holdout_forecasts'): _n(
        'Forecast against actual orders in a four-week check', None, 'Night orders per day',
        'Over the 28 nights checked, the chosen method was 15 orders below the actual total of 14,280.',
        'Totals over four weeks are more dependable than the figure for any single night.',
        'Forecast checks on recorded orders', '26 Oct – 22 Nov 2026'),
    (D, '08_final_demand_forecast'): _n(
        'Recorded night orders and the four-week forecast', None, 'Night orders per day',
        'The forecast is a level 504 orders a night, with a daily planning range of about 459 to 549.',
        'It assumes fees and stores stay as they were. Update it with newer orders before setting pilot targets.',
        'Recorded results and forecast', '28 Sep – 20 Dec 2026'),
    (D, '09_city_forecast'): _n(
        'Forecast night orders by city', None, 'Night orders, 28 nights',
        'Bengaluru (4,877) and Mumbai (4,437) make up 66% of the forecast.',
        'Set pilot targets by city: one network average would hide the smaller cities.',
        FORECAST, AHEAD),
    (D, '10_break_even_assessment'): _n(
        'Forecast orders against break-even', None, 'Night orders, 28 nights',
        'Even the high-demand case (15,012 orders) stays below break-even.',
        'Higher demand within this range would not cover today’s 16 stores.',
        FORECAST, AHEAD,
        caution='This chart draws break-even at 21,154, from the recorded city mix; the dashboard uses 21,157, from the forecast city mix. '
                'Both are valid and lead to the same conclusion.', legend='Demand case'),
    (D, '11_model_sensitivity'): _n(
        'Four-week forecast from each method', 'Night orders, 28 nights', None,
        'All 11 methods give between 14,110 and 14,672 orders. The chosen one is the lowest.',
        'Choosing another method would not change the conclusion: all stay far below break-even.',
        FORECAST, AHEAD, legend='Chosen method'),

    # ---------- Interactive Decision Simulator ----------
    (S, '01_city_consolidation'): _n(
        'Contribution by city and number of open stores (ideal assumptions)', 'Open stores', 'Contribution over 28 nights (₹)',
        'Fewer stores looks better in every city. Bengaluru, for example, moves from −₹16,712 with 4 stores to +₹47,688 with 3.',
        'Use it to see where store cost weighs most, not to choose the number of stores.',
        SIMULATED, '28 nights at expected demand, the existing delivery-fee policy',
        caution='Ideal assumptions: no orders are lost and all of a closed store’s cost is saved. The recommended plan assumes '
                '5% lost and 75% saved.', legend='City'),
    (S, '02_retention_sensitivity'): _n(
        'Order retention required after a store closure', 'Demand retained', 'Contribution (₹)',
        'With 3 stores, Bengaluru stays positive if it keeps 85% of orders and Mumbai needs 95%. Gurugram and Hyderabad stay negative even at 100%.',
        'Before closing a store, check whether its customers would use another one.',
        SIMULATED, '28 nights, the existing delivery-fee policy, all closed-store cost saved', legend='Open stores'),
    (S, '03_network_tradeoff'): _n(
        'Orders and contribution for every store mix, under the existing delivery-fee policy', 'Orders over 28 nights', 'Contribution over 28 nights (₹)',
        'Of 5,625 combinations, 914 are positive, but only 31 of those keep every city within its highest recorded hour.',
        'Closing stores without changing the fee rarely gives a plan that is both positive and within past workloads.',
        SIMULATED, '28 nights, the existing delivery-fee policy'),
    (S, '04_delivery_fee'): _n(
        'Contribution at five delivery fees, 16 stores', 'Delivery fee per order (₹)', 'Contribution over 28 nights (₹)',
        'With all 16 stores open, contribution is negative at every fee shown up to ₹35.',
        'A higher fee alone is not enough at ₹35, and customers have not been tested above ₹25.',
        SIMULATED, '28 nights, 16 stores',
        caution='It assumes no further orders are lost above ₹25, so ₹35 shows −₹48,000. The Overview assumes 5% are lost, which gives '
                '−₹97,120 for the same 16 stores.'),
    (S, '05_operating_hours'): _n(
        'Contribution for shorter opening hours', 'Opening hours', 'Contribution over 28 nights (₹)',
        'Every shorter window is more negative than midnight to 4 am.',
        'Shorter hours lose orders but still carry the full store cost here. They could help only if that cost also fell.',
        SIMULATED, '28 nights, 16 stores, ₹25 fee'),
    (S, '06_rider_cost'): _n(
        'Contribution at different rider pay per order', 'Rider pay per order (₹)', 'Contribution over 28 nights (₹)',
        'Even at ₹45 per order instead of today’s ₹58, contribution is still −₹7,139.',
        'Lower rider pay alone would not cover store costs, and its effect on riders is not in the data.',
        SIMULATED, '28 nights, 16 stores, ₹25 fee'),
    (S, '07_basket_eligibility'): _n(
        'Share of past orders that would meet a minimum basket', 'Minimum basket (₹)', 'Orders that qualify',
        'A ₹299 minimum would exclude about 21% of past orders. A ₹499 minimum would exclude more than 60%.',
        'A high minimum puts many orders at risk. The chart does not count customers who would add items to qualify.',
        RECORDED, WEEKS + ', night orders', legend='City'),
    (S, '08_combined_scenarios'): _n(
        'Orders and contribution across many combined settings', 'Orders over 28 nights', 'Contribution over 28 nights (₹)',
        'Of the 10,000 combinations shown, 7,426 are positive, but only 180 of those keep every city within its historical peak workload.',
        'These counts describe the settings tested, not the chance of success.',
        SIMULATED, '28 nights, a sample of pre-selected settings'),
    (S, '09_pilot_candidates'): _n(
        'Early screening candidates (not recommendations)', 'Candidate', 'Contribution over 28 nights (₹)',
        'The highest bar projects ₹3.07 L, about 6 times the recommended plan’s projection.',
        'A higher projection is not a better plan when the remaining stores would be busier than they usually get.',
        SIMULATED, '28 nights, ₹25 and ₹35 fees',
        caution='The highest bar has 9 stores and assumes all closed-store cost is saved. Every candidate here puts at least 3 cities '
                'above their historical peak workload.'),
    (S, '10_stress_test_heatmap'): _n(
        'Stress tests for 12 plans (₹ thousand)', 'Stress test', 'Plan',
        'The recommended plan (12 stores, ₹35) is positive in 2 of 7 tests. No plan is positive in the severe test or when closing stores saves nothing.',
        'Confirm with finance what closing a store really saves before launch.',
        SIMULATED, '28 nights. ' + MIX_KEY),
    (S, '11_financial_downside'): _n(
        'Expected result against the worst stress test, by plan', 'Worst stress test (₹)', 'Expected contribution, 28 nights (₹)',
        'In its worst test the recommended plan ends at −₹5.17 L, a loss about 10 times its expected gain. No plan’s worst test is better than −₹3.6 L.',
        'The downside is much larger than the gain, which is why a limited pilot comes first.',
        SIMULATED, '28 nights'),
    (S, '12_configuration_comparison'): _n(
        'Contribution by number of stores, ₹25 against ₹35', None, 'Contribution over 28 nights (₹)',
        'At ₹35, the projection rises from −₹97,120 with 16 stores to +₹2.43 L with 8.',
        'Fee and store numbers work together, but each closure makes the remaining stores busier.',
        SIMULATED, '28 nights, expected demand. ' + MIX_KEY,
        caution='This chart does not show how busy the remaining stores become. Plans with fewer than 12 stores put at least 2 cities above '
                'their historical peak workload.', legend='Delivery fee'),
}


def note_for(page, stem):
    return NOTES[page, stem]


def scope_line(page, n):
    return f'{n["kind"]} · all four cities · {n["period"]}. {FIXED[page]}'


# ---------- Relabelling the copy shown on screen ----------

MODELS = {'WMA 7': 'Weighted 7-night average (chosen)', 'MA 7': '7-night average', 'MA 14': '14-night average', 'MA 21': '21-night average',
          'WMA 14': 'Weighted 14-night average', 'SES': 'Exponential smoothing', 'Seasonal ETS': 'Weekly smoothing',
          'Seasonal Naive': 'Same night last week', 'Naive': 'Last night repeated', 'Historical Mean': 'Average of all nights',
          'Holt Damped': 'Fading trend'}
MIX = {'4444': '16 stores (4 per city)', '3443': '14 stores (B3 G4 H4 M3)', '3333': '12 stores (3 per city)', '3223': '10 stores (B3 G2 H2 M3)',
       '2223': '9 stores (B2 G2 H2 M3)', '2222': '8 stores (2 per city)'}
VALUES = {
    'Goods margin': 'Commission (22%)', 'Discount impact': 'Discounts', 'Delivery fee': 'Delivery fees', 'Revenue': 'Platform revenue',
    'Rider': 'Rider pay', 'Variable CM': 'Before store costs', 'Fixed cost': 'Night store cost', 'Final CM': 'Contribution',
    'Day CM': 'Day contribution', 'Night CM': 'Night contribution', 'Rider expenses': 'Rider pay', 'Fixed expenses': 'Night store cost',
    'Official CM': 'Without refunds (as in this dashboard)', '22% refund impact': 'Zippto loses its 22% commission',
    'Full refund impact': 'Zippto bears the full refund',
    'Contribution/order': 'Contribution per order', 'Actual orders/night': 'Actual orders per night',
    'Break-even orders/night': 'Orders needed to break even',
    'Geography': 'City', 'Pre-launch behaviour': 'Behaviour before launch', 'Pre-launch buyer proportion': 'Share who ordered before launch',
    'Pre-launch orders per customer': 'Orders per customer before launch', 'Pre-launch GMV per customer': 'Sales per customer before launch',
    'Pre-launch checkout value per customer': 'Checkout value per customer before launch',
    'Night net revenue': 'Night platform revenue', 'Night AOV': 'Night average order value', 'Overall contribution': 'Day and night contribution',
    'Night conversion': 'Customers who ordered at night', 'Night repeat purchasing': 'Customers who ordered twice or more',
    'Orders per night buyer': 'Orders per customer who ordered', 'Night GMV per customer': 'Night sales per customer',
    'Treatment effect': 'Free minus paid', '95% confidence interval': 'Likely range (95%)',
    'Additional merchandise margin': 'Extra goods margin', 'Delivery fees sacrificed': 'Delivery fees given up',
    'Additional rider cost': 'Extra rider pay', 'Additional packaging cost': 'Extra packaging',
    'Incremental night contribution': 'Change in contribution',
    'control': 'Paid delivery', 'free_delivery': 'Free delivery', 'Night buyer': 'Ordered at night', 'Non-night buyer': 'Did not order at night',
    'Pre-launch': 'Before launch', 'Post-launch': 'After launch',
    'Actual demand': 'Actual orders', 'Rolling CV (%)': 'Variation over 7 days (%)', 'Historical demand': 'Recorded orders',
    'Empirical daily range': 'Daily planning range', 'WMA 7 forecast': 'Forecast',
    'holdout_wape_pct': 'Four-week check', 'mean_wape_pct': 'Average of weekly checks',
    'Lower planning range': 'Low demand', 'Point forecast': 'Expected demand', 'Upper planning range': 'High demand',
    'True': 'Yes', 'False': 'No', 'Actual': 'Actual orders',
    '00-01': 'Midnight–1 am', '00-02': 'Midnight–2 am', '00-03': 'Midnight–3 am', '00-04': 'Midnight–4 am (today)',
    '01-03': '1–3 am', '01-04': '1–4 am', '02-04': '2–4 am',
    **STRESS_NAME, 'Base': 'Expected', 'Lower': 'Low', 'Upper': 'High', '25': '₹25 fee', '35': '₹35 fee', **MODELS, **MIX,
    **{f'{k} | ₹{f}': f'{v}, ₹{f}' for k, v in MIX.items() for f in (25, 35)},
}
TEXTS = {'Break-even': 'Break-even', 'Full recovery': 'All store cost covered', 'Overall average': 'Average',
         'Observed purchasing segments': 'By whether they ordered at night (not randomised)',
         'Randomised experimental groups': 'By test group (randomised)',
         'Daily Demand and Moving Averages': 'Night orders per day', 'Seven-Day Rolling Coefficient of Variation': 'Variation over 7 days',
         '28-day break-even requirement': 'Break-even, recorded city mix: 21,154',
         'forecast_case=Base': 'Expected demand', 'forecast_case=Lower': 'Low demand', 'forecast_case=Upper': 'High demand'}
FIELDS = {      # raw column names in hover text, legends and colour bars
    'operating_stores': 'Open stores', 'net_contribution': 'Contribution (₹)', 'city_standardised': 'City', 'city': 'City', 'store_id': 'Store',
    'orders_per_night': 'Orders per night', 'fixed_cost_coverage_pct': 'Store cost covered (%)', 'Fixed-cost coverage (%)': 'Store cost covered (%)',
    'profitable_nights_pct': 'Nights that covered their cost (%)', 'night_date': 'Night', 'active_riders': 'Active riders',
    'average_delivery_time': 'Average delivery time (min)', 'within_15_minutes_pct': 'Delivered within 15 minutes (%)',
    'actual_orders_per_night': 'Orders per night', 'be_orders_per_night': 'Orders needed to break even', 'absolute_smd': 'Size of difference',
    'Covariate type': 'Compared on', 'Standardised mean difference': 'Difference between groups', 'weekday': 'Weekday',
    'mean_orders': 'Average night orders', 'deviation_pct': 'Difference from average (%)', 'week_number': 'Week', 'total_orders': 'Night orders',
    'demand_date': 'Date', 'night_orders': 'Night orders', 'evaluation': 'Check', 'WAPE (%)': 'Average error (%)', 'Validation Fold': 'Weekly check',
    'Model': 'Method', 'Forecasting Model': 'Method', 'forecast_orders': 'Night orders', 'demand_case': 'Demand case', 'selected': 'Chosen method',
    'forecast_total': 'Night orders', 'model': 'Method', 'retention': 'Demand retained after closures', 'orders': 'Orders', 'configuration': 'Store mix',
    'avoidable_fraction': 'Closed-store cost saved', 'avoidable': 'Closed-store cost saved', 'cities_beyond_peak': 'Cities above highest recorded hour',
    'delivery_fee': 'Delivery fee (₹)', 'window': 'Opening hours', 'rider_cost': 'Rider pay per order (₹)', 'minimum_basket': 'Minimum basket (₹)',
    'eligibility_factor': 'Orders that qualify', 'forecast_case': 'Demand', 'cities_above_p95': 'Cities above historical peak workload', 'fee': 'Fee (₹)',
    'candidate_id': 'Candidate', 'service_retention': 'Demand retained after slower delivery', 'stress_case': 'Stress test', 'scenario_label': 'Plan',
    'worst_contribution': 'Worst stress test (₹)', 'stores': 'Open stores', 'profitable_tests': 'Tests with a positive result',
    'break_even_orders': 'Break-even orders', 'price_response': 'Demand retained at this fee', 'extra_cost': 'Extra cost per order (₹)',
    'basket_change': 'Order value change', 'discount': 'Extra discount (₹)', 'net_cm': 'Contribution per order (₹)',
    'color': 'Delivery fee', 'fixed_cost_coverage': 'Store cost covered', 'fixed_cost': 'Night store cost (₹)',
}


def _values(v):
    """Relabel category names. Numbers, dates and typed arrays pass through unchanged."""
    if v is None or isinstance(v, (str, dict)) or not len(v) or not any(isinstance(i, str) for i in v):
        return None
    return [VALUES.get(i, i) if isinstance(i, str) else i for i in v]


def _hover(text, numeric):
    """Raw field names to words, and at most two decimals where the value is a number."""
    out = []
    for part in text.replace('<extra></extra>', '').split('<br>'):
        m = re.match(r'(.+?)(=|: )(.*)$', part)
        if m and m[1] in FIELDS:
            part = f'{FIELDS[m[1]]}: {VALUES.get(m[3], m[3])}'
        elif part.startswith('='):
            part = part[1:]
        else:
            part = part.replace('=', ': ', 1)
        out.append(part)
    t = '<br>'.join(out).replace('Effect:', 'Difference:').replace('95% CI:', 'Likely range (95%):')
    for k in ('Night AOV', 'Night GMV per customer', 'Night net revenue', 'Overall contribution', 'Night conversion', 'Orders per night buyer',
              'Night repeat purchasing'):
        t = t.replace(k, VALUES[k])
    t = re.sub(r':\.[56]f\}', ':.3f}', t)
    return re.sub(r'%\{([^}:]+)\}', lambda m: f'%{{{m[1]}:,.2~f}}' if numeric(m[1]) else m[0], t) + '<extra></extra>'


def _numbers(v):
    """Values of a numeric chart field, also when Plotly stores it as a compact array."""
    return np.frombuffer(base64.b64decode(v['bdata']), dtype=v['dtype']) if isinstance(v, dict) else np.asarray(v, dtype=float)


def _step_labels(trace):
    """Labels for a step chart. The study files print ₹0.00 on every total bar; a total is the running sum shown by its height."""
    out, run = [], 0.0
    for kind, v in zip(trace.measure, _numbers(trace.y)):
        run = v if kind == 'absolute' else run if kind == 'total' else run + v
        shown = run if kind == 'total' else v
        out.append(f'{"−" if round(shown, 2) < 0 else ""}₹{abs(shown):,.2f}')
    return out


def _side(name, fee):
    """Where a plan's label sits in the stress-test chart. Two circles nearly touch, so their labels go to the open sides."""
    return {('16 stores', 35): 'middle right', ('14 stores', 25): 'middle left'}.get((name, fee), 'middle left' if fee == 35 else 'middle right')


def _tidy(fig, stem):
    """Layout fixes for single charts: tick marks, label size and overlap. No plotted number is changed."""
    ticks = {'08_combined_scenarios': [0, 25, 35, 45], '09_pilot_candidates': [3, 4], '11_financial_downside': [25, 35]}.get(stem)
    if ticks:
        fig.layout.coloraxis.colorbar.update(tickmode='array', tickvals=ticks)
    for t in fig.data:
        if t.type == 'waterfall' and t.texttemplate:
            t.update(texttemplate=None, text=_step_labels(t))
        elif t.type == 'bar' and t.texttemplate:
            t.texttemplate = t.texttemplate.replace(':.0f', ':,.0f')
        elif stem == '03_weekly_demand':
            t.texttemplate = '%{y:,.0f}'
        elif stem == '11_financial_downside':
            names = [i.split(' (')[0] for i in t.text]
            t.update(text=names, textposition=[_side(i, f) for i, f in zip(names, _numbers(t.marker.color))])
    if stem == '11_financial_downside':
        fig.update_xaxes(range=[-640000, 25000])          # room for the labels
    if stem == '04_hourly_profitability':
        fig.update_layout(xaxis_range=[-.6, 23.6], yaxis2=dict(tickmode='auto', showgrid=False))


def _is_number(trace):
    """Does a hover reference such as y, customdata[2] or marker.color hold numbers? Typed arrays always do."""
    def first(v, i=None):
        if isinstance(v, dict):                 # Plotly's compact numeric array
            return 0.0
        if v is None or isinstance(v, str) or not hasattr(v, '__len__'):
            return v
        return None if not len(v) else v[0] if i is None else v[0][i]

    def check(ref):
        if ref == 'z':
            return True
        if ref.startswith('customdata['):
            v = first(trace.customdata, int(ref[11:-1]))
        else:
            v = first(getattr(trace.marker, ref[7:]) if ref.startswith('marker.') else getattr(trace, ref, None))
        return not isinstance(v, (str, bytes, bool)) and isinstance(v, (int, float))
    return check


def present(fig, page, stem):
    """Apply the business title, axes, legend and hover text to the on-screen copy. No plotted number is changed."""
    n = note_for(page, stem)
    for t in fig.data:
        if t.name:
            t.name = VALUES.get(t.name, t.name)
            if n.get('legend') == 'Open stores':
                t.name = {'1': '1 store', '2': '2 stores', '3': '3 stores'}.get(t.name, t.name)
        for axis in ('x', 'y', 'text'):
            new = _values(getattr(t, axis, None))
            if new is not None:
                if axis == 'text':
                    new = [i.replace('₹-', '−₹') if isinstance(i, str) else i for i in new]
                setattr(t, axis, new)
        if getattr(t, 'hovertemplate', None):
            t.hovertemplate = _hover(t.hovertemplate, _is_number(t))
        if t.type == 'heatmap' and 'stress' in stem:
            t.hovertemplate = '%{x}<br>%{y}<br>Contribution: ₹%{z:,.1f} thousand<extra></extra>'
        elif t.type == 'heatmap':
            t.hovertemplate = '%{y}<br>Weekly check %{x}<br>Average error: %{z:.1f}%<extra></extra>'
    for a in fig.layout.annotations or ():
        a.text = TEXTS.get(a.text, (a.text or '').removeprefix('city='))
    for side in 'xy':
        names = sorted(k for k in fig.layout.to_plotly_json() if re.fullmatch(side + r'axis\d*', k))
        want = n[side]
        for i, name in enumerate(names):
            ax = fig.layout[name]
            title = want[i] if isinstance(want, list) else want if ax.title.text or len(names) == 1 else None
            ax.title.text = title or ''
            ax.automargin = True
            if ax.categoryarray is not None:
                ax.categoryarray = _values(ax.categoryarray) or ax.categoryarray
            if title and '(₹)' in title and 'per ' not in title:
                ax.tickformat = ',~r'
            if title in ('Demand retained', 'Orders that qualify'):
                ax.tickformat = '.0%'
    _tidy(fig, stem)
    legend = fig.layout.legend.title.text
    fig.update_layout(title_text=n['title'], legend_title_text=n.get('legend') or FIELDS.get(legend, legend or ''),
                      font_family='Inter, "Segoe UI", -apple-system, Roboto, Helvetica, Arial, sans-serif')
    bar = fig.layout.coloraxis.colorbar.title.text
    if bar:
        fig.layout.coloraxis.colorbar.title.text = FIELDS.get(bar, 'Contribution (₹)' if bar == 'Total contribution (₹)' else bar)
    return fig


# ---------- The same chart on a narrow screen ----------

def _lines(text, width):
    """Break a text at spaces so that no line is longer than width, where words allow it."""
    return '<br>'.join(textwrap.wrap(text, width, break_long_words=False, break_on_hyphens=False)) if text else text


def _categories(fig, side, ref):
    """Category names on one axis (ref = x, x2, y …), in the order in which they first appear."""
    seen = {}
    for t in fig.data:
        v = getattr(t, side, None)
        if v is not None and not isinstance(v, dict) and (getattr(t, side + 'axis', None) or side) == ref:
            seen.update({i: 1 for i in v if isinstance(i, str) and not re.match(r'\d{4}-\d\d', i)})
    return list(seen)


def _headroom(fig, trace):
    """Room above and below a step chart for its upright labels."""
    run, ends = 0.0, [0.0]
    for kind, v in zip(trace.measure, _numbers(trace.y)):
        run = v if kind == 'absolute' else run if kind == 'total' else run + v
        ends.append(run)
    pad = (.24 if max(map(abs, ends)) < 1000 else .45) * (max(ends) - min(ends))      # long amounts need more room
    fig.update_yaxes(range=[min(ends) - pad, max(ends) + pad])


def _stack(fig, order, height):
    """Put side-by-side panels below each other. order = panel numbers from top to bottom."""
    n, gap = len(order), .13 if len(order) == 2 else .08
    size = (1 - gap * (n - 1)) / n
    for i, k in enumerate(order):
        top, k = 1 - i * (size + gap), '' if k == 1 else k
        fig.layout[f'xaxis{k}'].update(domain=[0, 1], anchor=f'y{k}', matches=None, showticklabels=True)
        fig.layout[f'yaxis{k}'].update(domain=[top - size, top], anchor=f'x{k}', matches=None, showticklabels=True)
        fig.layout.annotations[(k or 1) - 1].update(x=0, xanchor='left', y=top, yanchor='bottom', xref='paper', yref='paper')
        if i < n - 1:
            fig.layout[f'xaxis{k}'].title.text = ''
    return height


def narrow(fig, stem):
    """Layout for screens under 700 px: wrapped titles, legend and colour bar below the chart, panels stacked.

    Takes a figure from present(). Only layout, label text and marker scale change; no plotted number does.
    """
    lay = fig.layout
    height, small = 430, dict(size=11)
    if stem == '07_daytime_purchasing_comparison':
        height = _stack(fig, [2, 1], 640)                 # the randomised groups first
    elif stem == '08_combined_scenarios':
        height = _stack(fig, [1, 2, 3], 860)
    beside = any(_categories(fig, 'y', 'y'))              # names left of the chart leave less width for the x title
    for name in sorted({'xaxis', 'yaxis'} | {k for k in lay.to_plotly_json() if re.fullmatch(r'[xy]axis\d*', k)}):
        ax, side = lay[name], name[0]
        ax.update(tickfont=small, automargin=True)
        ax.title.update(text=_lines(ax.title.text, 48 if side == 'y' else 26 if beside else 40), font=dict(size=12), standoff=8)
        names = _categories(fig, side, name.replace('axis', ''))
        if side == 'x':
            ax.ticklabelstandoff = 5
        if names:
            texts = [i.split(' (')[0] + (i[i.index(', ₹'):] if ', ₹' in i else '') if ' stores (' in i else i for i in names]
            upright = side == 'x' and len(names) > 4
            ax.update(tickmode='array', tickvals=names, tickangle=90 if upright else 0,
                      ticktext=texts if upright else [_lines(i, 14 if side == 'x' else 23) for i in texts])
            if side == 'y':
                height = max(height, 170 + 30 * len(names))
    for t in fig.data:
        if t.type == 'waterfall':
            t.update(textangle=-90, constraintext='none', textfont=small, cliponaxis=False)
            _headroom(fig, t)
        elif t.type == 'heatmap':
            t.update(textfont=dict(size=9), texttemplate='%{z:.0f}' if 'stress' in stem else t.texttemplate)
        elif t.type == 'bar' and t.texttemplate:
            t.update(textangle=0, constraintext='none', textfont=dict(size=10))
    for a in lay.annotations or ():
        a.update(text=_lines(a.text, 46), font=dict(size=12))
    if stem == '04_hourly_profitability':
        lay.xaxis.update(tickmode='linear', tick0=0, dtick=4)
    elif stem == '02_retention_sensitivity':
        fig.update_xaxes(tickmode='array', tickvals=[.5, .75, 1])
    elif stem == '11_financial_downside':
        t = fig.data[0]
        t.update(text=[i.split(' ')[0] for i in t.text], textfont=dict(size=12))
        t.marker.sizeref = (t.marker.sizeref or 1) * 5
        lay.xaxis.update(range=[-580000, 25000], tickmode='auto', nticks=4)
        lay.xaxis.title.text = 'Worst stress test (₹)<br>Numbers beside the dots = open stores'
    elif stem == '10_stress_test_heatmap':
        lay.coloraxis.showscale = False                   # every cell already shows its value
    title = _lines(lay.title.text, 42)
    extra = title.count('<br>')
    top = 51 + 21 * extra + (22 if lay.annotations else 0)
    shown = [t for t in fig.data if t.showlegend is not False and t.name] if lay.showlegend is not False and len(fig.data) > 1 else []
    rows = sum(1 if len(t.name) > 18 else .5 for t in shown)
    bar = lay.coloraxis.colorbar if lay.coloraxis.colorbar.to_plotly_json() else None
    if bar is not None:
        bar.update(orientation='h', yref='container', y=0, yanchor='bottom', x=.5, xanchor='center', xref='paper', len=1, thickness=10,
                   tickfont=small, title=dict(text=(bar.title.text or '') + '<br> ', side='top', font=dict(size=12)))
        height += 70
    lay.legend.update(orientation='h', yref='container', y=0, yanchor='bottom', x=0, xanchor='left', font=small, title=dict(side='top', font=dict(size=12)))
    lay.update(height=int(height + top - 50 + 20 * rows), margin=dict(l=8, r=14, t=top, b=30),
               title=dict(text=title, font=dict(size=15), x=.02, xanchor='left', y=1, yref='container', yanchor='top', pad=dict(t=12 + 11 * extra)))
    return fig
