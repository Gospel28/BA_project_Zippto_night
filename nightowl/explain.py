"""Plain-English text for the dashboard: page headers, KPI tooltips, filter help and glossary.

Text only. No numbers are calculated here; validated figures are read on each page.
Style: short, scannable, no abbreviations a business reader would have to look up.
{Orders}, {orders} and {an_order} follow the Hours filter, so night wording never appears over daytime figures.
"""

HOURS_WORDS = {
    'Night': dict(Orders='Night orders', orders='night orders', an_order='an average night order'),
    'Day': dict(Orders='Day orders', orders='day orders', an_order='an average day order'),
    'All': dict(Orders='Orders at all hours', orders='orders', an_order='an average order'),
}


def fill(text, band='Night'):
    """Put the words for the selected hours into a text."""
    return text.format(**HOURS_WORDS[band])

# sub = one-line statement shown under the page name in the header band
PAGES = {
    'Executive Overview': dict(sub='Night delivery did not cover its costs.'),
    'Demand and Customer Intelligence': dict(sub='{Orders}, average order value and repeat customers by city and week.'),
    'Operational Performance': dict(sub='How long orders take against the promised time, how often they are late, and by how much.'),
    'Financial Intelligence': dict(sub='What {an_order} earns, what it costs, and the contribution left.'),
    'Experiment Analysis': dict(sub='Free vs paid delivery at night, tested on 42,000 customers split at random.'),
    'Demand Forecasting': dict(sub='Night orders forecast for 23 Nov – 20 Dec 2026, from orders recorded up to 22 Nov.'),
    'Interactive Decision Simulator': dict(sub='Test fees, store numbers and costs before committing.'),
    'Ask the Data': dict(sub='Ask in plain English. Every answer shows its evidence, its limits and where it comes from.'),
}

# "Next step" card at the end of each page: (page to open, why)
NEXT = {
    'Executive Overview': ('Financial Intelligence', 'See what each night order earns and costs'),
    'Demand and Customer Intelligence': ('Operational Performance', 'Check whether {orders} arrive on time'),
    'Operational Performance': ('Financial Intelligence', 'See what {orders} earn and cost'),
    'Financial Intelligence': ('Experiment Analysis', 'See whether free delivery at night paid for itself'),
    'Experiment Analysis': ('Demand Forecasting', 'See what night demand was forecast'),
    'Demand Forecasting': ('Interactive Decision Simulator', 'Test the recommended plan against this demand'),
    'Interactive Decision Simulator': ('Executive Overview', 'Back to the recommendation'),
    'Ask the Data': ('Executive Overview', 'Back to the recommendation'),
}

# KPI tooltips, keyed by the card title shown on screen
TIPS = {
    'Night orders delivered': 'Orders delivered between midnight and 4 am in the selected cities, weeks and group.',
    'Day orders delivered': 'Orders delivered between 4 am and midnight in the selected cities, weeks and group.',
    'Orders delivered, all hours': 'Day and night orders in the selected cities, weeks and group.',
    'Sales (GMV)': 'Total value of goods bought, before discounts.',
    'Average contribution per order': 'Average left per order after rider pay, packaging and night store costs. '
                                      'An average: single orders can be above or below it.',
    'Repeat customers': 'Share of customers who ordered at least twice.',
    'Delivered on time': 'Share of orders delivered by the promised time.',
    'Orders': 'Delivered orders in this selection.',
    'Delivered within promise': 'Orders that arrived on or before the promised time.',
    'Late orders': 'Orders that arrived after the promised time.',
    'Typical delivery time': 'Half of orders arrive within this time (the median).',
    'Delay when late': 'Average minutes past the promised time, counting late orders only.',
    'With these risks': 'Your plan’s contribution after the further losses and costs you entered.',
    'Break-even order loss': 'Further share of orders the plan can lose before it reaches zero, at the further cost you set. Rounded down.',
    'Max extra per order': 'Further cost per order the plan can carry before it reaches zero, at the further loss you set. Rounded down.',
    'Max extra spend': 'The same limit as one amount for the whole period, for example for extra riders or support. Rounded down.',
    'Stressed result': 'The plan’s contribution over 4 weeks with every value set on the left.',
    'Unchanged': 'Contribution with today’s 16 stores and fees, at the same number of orders in the market.',
    'Vs break-even': 'How far the plan’s orders are above (+) or below (−) the number needed to cover its costs.',
    'Set-ups screened': 'Every mix of 1 to 4 stores in each city, with each of 4 fee policies.',
    'Positive contribution': 'Set-ups with a contribution above zero in the Expected case.',
    'Within usual peak': 'Set-ups where the average busiest hour stays within the busiest 5% of past store-hours in every city.',
    'Pass both checks': 'Set-ups that meet both conditions.',
    'Earned before store costs': 'Commission + delivery fees − rider pay − packaging.',
    'Night store costs': 'Fixed cost of keeping night stores open, including nights with no orders.',
    'Contribution after store costs': 'What is left after rider pay, packaging and night store costs. Company overheads '
                                            'and daytime store costs are not included.',
    'Customers in the test': 'Customers split at random between paid delivery and free delivery.',
    'Extra orders per customer': 'How many more orders free-delivery customers placed than paid-delivery customers.',
    'Contribution change per customer': 'Free-delivery contribution per customer minus paid-delivery contribution per customer, '
                                        'over 56 nights, before store costs.',
    'Low demand': 'Low-demand planning case for the 28 nights from 23 Nov to 20 Dec 2026.',
    'Expected demand': 'Expected orders for the 28 nights from 23 Nov to 20 Dec 2026.',
    'High demand': 'High-demand planning case for the 28 nights from 23 Nov to 20 Dec 2026.',
    'Orders in scenario': 'Orders after your demand, hours and store settings.',
    'Break-even orders': 'Orders needed to cover all night store costs.',
    'Orders needed per store-hour': 'Break-even orders ÷ nights ÷ open stores ÷ open hours.',
    'Today': 'Contribution if nothing changes: 16 stores, current fees, same demand and nights.',
    'Your plan': 'Simulated contribution with your settings, after rider pay, packaging and night store costs. Company overheads are not included.',
    'Change': 'Your plan minus today, both in the same case. Positive = better.',
    # Ask the Data metric labels
    'Delivered orders': 'Orders delivered in the selection.',
    'Gross GMV': 'Total value of goods bought, before discounts.',
    'Contribution before store costs': 'Commission + delivery fees − rider pay − packaging.',
    'Rider, packaging and store costs': 'Rider pay + packaging + night store costs. Company overheads and daytime store costs are not included.',
    'Average orders per night or day': 'Orders in the selection ÷ recorded days.',
    'Orders per store per night': 'Night orders ÷ store-nights. Every city has 4 night stores.',
    'Contribution per active customer': 'Contribution ÷ customers who ordered at least once in the selection.',
    'Average delivery time': 'Average minutes from order to delivery.',
    'Delay when late': 'Average minutes past the promised time, for late orders only.',
    'Typical delivery time': 'Half of the orders arrive within this time.',
    'Nine in ten orders arrive within': 'Minutes within which 90% of orders arrive.',
    'Contribution per order': 'Average left per order after rider pay, packaging and night store costs. Company overheads '
                              'and daytime store costs are not included.',
    'Average order value': 'Average value of goods per order.',
    'On-time rate': 'Share of orders delivered by the promised time.',
    'Repeat-buyer rate': 'Share of customers who ordered at least twice.',
    'Contribution': 'What is left after rider pay, packaging and night store costs. Company overheads and daytime store '
                    'costs are not included.',
}

FILTER_HELP = {
    'city': 'One city, or All for the four-city network.',
    'band': 'Night = midnight to 4 am (the focus). Day = 4 am to midnight, for comparison.',
    'wk': 'One week of the 8-week study, or All.',
    'arm': 'Paid delivery = usual fee (control group). Free delivery = no fee (test group).',
    'breakdown': 'Splits the chart by a filter left on All.',
}

# Simulator: starting plans (keys are the model's preset names; city order Bengaluru, Gurugram, Hyderabad, Mumbai)
PLAN_NAME = {
    'Observed policy': 'Today · 16 stores, current fees',
    'Universal free delivery': 'Free delivery for all · 16 stores',
    'Universal paid delivery': '₹25 fee for all · 16 stores',
    '3333 stores with ₹35 fee': 'Recommended · 3 stores per city, ₹35 fee',
    '3223 stores with ₹35 fee': 'Alternative · 10 stores, ₹35 fee',
}
PRESET_HELP = {
    'Observed policy': '4 stores in every city. Fees as customers actually paid.',
    'Universal free delivery': '4 stores in every city. No customer pays a delivery fee.',
    'Universal paid delivery': '4 stores in every city. Every customer pays ₹25, the fee tested on customers.',
    '3333 stores with ₹35 fee': 'Bengaluru, Gurugram, Hyderabad and Mumbai keep 3 stores each (12 in total). Every customer pays ₹35.',
    '3223 stores with ₹35 fee': 'Bengaluru 3 · Gurugram 2 · Hyderabad 2 · Mumbai 3. Higher projected contribution, but busier stores.',
}

SIM_STEPS = [
    ('Pick a plan', 'Start from today or the recommendation'),
    ('Pick a case', 'Expected = the main planning case'),
    ('Move stores or fee', 'They change the result most'),
    ('Read the verdict', 'The result updates as you change settings'),
]

# Simulator guide: (setting, what it means, what it trades off)
SIM_GUIDE = [
    ('Starting plan', 'A ready-made mix of stores and fee. Load one, then change it.', 'None: it only fills in the settings.'),
    ('Night stores per city', 'Stores kept open from midnight. Today every city has 4.',
     'Fewer stores cut cost, but lose some orders and make the rest busier.'),
    ('Delivery fee', 'What each customer pays per order. ₹25 was tested; ₹35 is a planning assumption.',
     'A higher fee earns more per order, but fewer customers may order.'),
    ('Orders kept after closures (retention)', 'Share of a city’s orders that stay when a store there closes.',
     'If too few stay, the saving from closing the store is lost.'),
    ('Closed-store cost saved (avoidability)', 'Share of a closed store’s cost that Zippto really stops paying.',
     'Rent or contracts may continue, so confirm it with finance.'),
    ('Service risk', 'Orders lost and costs added if delivery gets worse. Set it under “Look closer”.',
     'Slower delivery can cancel out what the plan gains.'),
    ('Break-even', 'Orders at which contribution is exactly zero.', 'The closer the plan is to it, the less can go wrong.'),
    ('Store workload', 'Orders per open store per hour, against the busiest 5% of past hours.',
     'Past workload is a benchmark, not proof of what a store can handle.'),
]

# Names of the stress tests on screen (keys as in the Stage 8 files)
STRESS_NAME = {'Conservative': 'Cautious', 'Planning': 'Expected', 'Demand stress': 'Weak demand', 'Service stress': 'Poor service',
               'No fixed savings': 'No store savings'}

# Stage 8 decision recommendation (docs/Zippto_Stage_8_Scenario_Simulation.md), ₹35 fee
STAGE8_RANK = {
    '3333': 'Recommended',
    '3223': 'Alternative · busier stores',
    '2223': 'Needs more checks',
    '2222': 'Not advised · beyond past peaks',
}

DEMAND_WORD = {15012: 'High demand', 14110: 'Expected demand', 13208: 'Low demand'}


def stress_terms(r):
    """Plain-English summary of one Stage 8 stress case (a row of stress_assumptions.csv). Text only."""
    t = [DEMAND_WORD.get(int(r.demand), f'{r.demand:,.0f} orders')]
    t.append('no orders lost where a store closes' if r.retention >= 1 else f'{1 - r.retention:.0%} of orders lost where a store closes')
    t.append('all closed-store costs saved' if r.avoidable >= 1 else 'no closed-store costs saved' if r.avoidable <= 0
             else f'{r.avoidable:.0%} of closed-store costs saved')
    if r.service < 1:
        t.append(f'{1 - r.service:.0%} fewer orders from slower delivery')
    if r.extra > 0:
        t.append(f'+₹{r.extra:.0f} cost per order')
    if r.response35 < 1:
        t.append(f'{1 - r.response35:.0%} fewer orders at ₹35')
    return ' · '.join(t)


INPUT_HELP = {
    'view': 'Key drivers = what moves the result. Store workload = how busy stores get. Service risk = room for lost orders and '
            'extra cost. Plan screening = every set-up checked against two rules. Compare plans and risks = '
            'downside cases, your own limits and a combined stress test.',
    'stores': 'Night stores open in this city. Today: 4.',
    'observed': 'Use the fees customers actually paid.',
    'flat': 'One delivery fee on every night order.',
    'keep': 'Share of a city’s night orders kept once a store there closes. 100% = every customer switches to a nearby store.',
    'basket': 'Change in average order value. +10% = customers spend 10% more.',
    'discount': 'Extra discount per order, paid by Zippto.',
    'rider': 'Change from today’s rider pay per order. +₹5 = riders cost ₹5 more per order.',
    'fee': 'One delivery fee on every night order. ₹25 is the fee already tested on customers. For ₹35 the study made a '
           'planning assumption. For any other fee there is no result until you enter how many orders stay.',
    'response': 'Of the orders left once everyone pays for delivery, the share that stays at this fee. 90% = 1 in 10 is lost. '
                'The same share is used in all three cases.',
    'outlook': 'Cautious, Expected or Optimistic: sets demand, how customers react to fees and closures, and cost risks.',
    'period': 'Forecast period uses the demand forecast for 28 nights. Recorded period replays the 56 nights of the study.',
    'hours': 'Hours open from midnight. 4 = midnight to 4 am. Shorter hours keep the share of orders recorded in those hours.',
    'avoid': 'Share of a closed store’s cost actually saved. 100% = all of it.',
}

ASK_LIMITS = [
    'It follows fixed rules and is not an AI chatbot. If it does not know a word, it asks instead of guessing.',
    'Recorded results cover 28 Sep – 22 Nov 2026, by city, week, night or day, and test group. There is no split by hour, store, product or customer.',
    'The forecast covers night orders for 23 Nov – 20 Dec 2026. What-ifs change one assumption at a time and use the Simulator’s calculation.',
    'It cannot say how likely a planning case is, or why something happened unless the figures show it.',
]

GLOSSARY = [
    ('GMV', 'Total value of goods bought, before discounts.'),
    ('Average order value (AOV)', 'GMV ÷ orders.'),
    ('Commission', 'Zippto keeps 22% of order value after discounts.'),
    ('Rider pay', 'Paid to delivery riders per order.'),
    ('Packaging', '₹7 per order.'),
    ('Night store cost', '₹2,300 per store per night, even with no orders.'),
    ('Contribution (CM)', 'What is left after rider pay, packaging and night store costs. Company overheads are not included.'),
    ('Break-even', 'Orders needed for contribution to reach zero, with the same costs and mix of cities.'),
    ('Paid delivery (control)', 'Test customers who paid the usual fee.'),
    ('Free delivery (test)', 'Test customers who paid no fee.'),
    ('Lift', 'Change versus the paid-delivery group.'),
    ('Likely range (95%)', 'Values that fit the data well. Built so that about 19 in 20 such ranges contain the true value.'),
    ('Reliable difference', 'Larger than chance alone would usually produce. Strong evidence, not proof.'),
    ('Planning range', 'Low / expected / high demand. Estimates, not limits.'),
    ('Orders kept (retention)', 'Share of orders that stay after a store closes or a fee changes.'),
    ('Closed-store cost saved (avoidability)', 'Share of a closed store’s nightly cost that Zippto really stops paying.'),
    ('Usual peak (P95)', 'Orders per store-hour exceeded in only about 5% of past store-hours. A benchmark, not a measured capacity.'),
    ('Recorded · Forecast · Simulated', 'What happened · what was projected · what-if results.'),
]
