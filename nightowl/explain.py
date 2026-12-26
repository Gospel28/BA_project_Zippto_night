"""Plain-English text for the dashboard: page headers, KPI tooltips, filter help and glossary.

Text only. No numbers are calculated here; validated figures are read on each page.
Style: short, scannable, no abbreviations a business reader would have to look up.
"""

# sub = one-line statement shown under the page name in the header band
PAGES = {
    'Executive Overview': dict(sub='Night delivery loses money. Recommended: a 4-week pilot with 3 stores per city '
                                   'and a ₹35 delivery fee.'),
    'Demand and Customer Intelligence': dict(sub='Night orders, basket size and repeat customers by city and week.'),
    'Operational Performance': dict(sub='How often night orders arrive on time, by city and week.'),
    'Financial Intelligence': dict(sub='How each order’s revenue turns into profit or loss.'),
    'Experiment Analysis': dict(sub='Free vs paid delivery, tested on 42,000 customers chosen at random.'),
    'Demand Forecasting': dict(sub='Night orders expected over the next 4 weeks, with a low and high case.'),
    'Interactive Decision Simulator': dict(sub='Test fees, store numbers and costs before committing.'),
    'Ask the Data': dict(sub='Quick answers from recorded results.'),
}

# "Next step" card at the end of each page: (page to open, why)
NEXT = {
    'Executive Overview': ('Financial Intelligence', 'See where each order loses money'),
    'Demand and Customer Intelligence': ('Operational Performance', 'Check whether night orders arrive on time'),
    'Operational Performance': ('Financial Intelligence', 'See what the night service costs'),
    'Financial Intelligence': ('Experiment Analysis', 'See whether free delivery paid for itself'),
    'Experiment Analysis': ('Demand Forecasting', 'See how many orders to expect next'),
    'Demand Forecasting': ('Interactive Decision Simulator', 'Test the recommended plan against this demand'),
    'Interactive Decision Simulator': ('Executive Overview', 'Back to the recommendation'),
    'Ask the Data': ('Executive Overview', 'Back to the recommendation'),
}

# KPI tooltips, keyed by the card title shown on screen
TIPS = {
    'Night orders delivered': 'Orders delivered in the selected cities, hours, weeks and group.',
    'Sales (GMV)': 'Total value of goods bought, before discounts.',
    'Average basket': 'Average value of goods in one order.',
    'Average basket value': 'Average value of goods in one order.',
    'Profit or loss per order': 'What each order leaves after all costs, including night stores. Negative = loss.',
    'Repeat customers': 'Share of customers who ordered at least twice.',
    'Delivered on time': 'Share of orders delivered by the promised time.',
    'Orders': 'Delivered orders in this selection.',
    'Delivered within promise': 'Orders that arrived on or before the promised time.',
    'Late orders': 'Orders that arrived after the promised time.',
    'Earned before store costs': 'Commission + delivery fees − rider pay − packaging.',
    'Night store costs': 'Fixed cost of keeping night stores open, including nights with no orders.',
    'Profit after all costs': 'What is left after every cost. Negative = the night service lost money.',
    'Customers in the test': 'Customers split at random between paid delivery and free delivery.',
    'Extra orders per customer': 'How many more orders free-delivery customers placed than paid-delivery customers.',
    'Profit change per customer': 'Free-delivery profit per customer minus paid-delivery profit per customer, '
                                  'before store costs.',
    'Lower': 'Low-demand planning case for the next 28 nights.',
    'Central': 'Expected demand for the next 28 nights.',
    'Upper': 'High-demand planning case for the next 28 nights.',
    'Expected deliveries per night': 'Selected 28-night case ÷ 28.',
    'Today (baseline)': 'Profit if nothing changes: 16 stores, current fees, same demand.',
    'Your scenario': 'Simulated profit with your chosen settings.',
    'Change vs today': 'Your scenario minus today. Positive = better.',
    'Orders in scenario': 'Orders after your demand, hours and store settings.',
    'Break-even orders': 'Orders needed to cover all night store costs.',
    'Orders needed per store-hour': 'Break-even orders ÷ nights ÷ open stores ÷ open hours.',
    'Today': 'Profit if nothing changes: 16 stores, current fees, same demand and nights.',
    'Scenario': 'Simulated profit with your settings.',
    'Change': 'Scenario minus today. Positive = better.',
    # Ask the Data metric labels
    'Delivered orders': 'Orders delivered in the selection.',
    'Gross GMV': 'Total value of goods bought, before discounts.',
    'Contribution per order': 'Profit or loss per order after all costs.',
    'Average order value': 'Average value of goods per order.',
    'On-time rate': 'Share of orders delivered by the promised time.',
    'Repeat-buyer rate': 'Share of customers who ordered at least twice.',
    'Contribution': 'Profit or loss after all costs.',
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
    '3333 stores with ₹35 fee': '3 stores in every city (12 in total). Every customer pays ₹35.',
    '3223 stores with ₹35 fee': 'Bengaluru 3 · Gurugram 2 · Hyderabad 2 · Mumbai 3. More profit, but busier stores.',
}

# Outlook = demand case + how many customers stay when a store closes + how much of its cost is saved.
# Values mirror the Stage 8 Conservative / Planning / Optimistic stress cases (metadata/stress_assumptions.csv).
OUTLOOK = {
    'Cautious': ('Lower', 85, 75, 'Low demand · 15% of a closed store’s customers lost · 75% of its cost saved'),
    'Expected': ('Central', 95, 75, 'Expected demand · 5% of a closed store’s customers lost · 75% of its cost saved'),
    'Optimistic': ('Upper', 100, 100, 'High demand · no customers lost · all of a closed store’s cost saved'),
}

SIM_STEPS = [
    ('Pick a plan', 'Start from today or the recommendation'),
    ('Pick an outlook', 'Expected is the fair test'),
    ('Move stores or fee', 'They move profit most'),
    ('Read the verdict', 'Right-hand panel updates live'),
]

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
    t.append('all closed-store orders kept' if r.retention >= 1 else f'{1 - r.retention:.0%} of closed-store orders lost')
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
    'stores': 'Night stores open in this city. Today: 4.',
    'observed': 'Use the fees customers actually paid.',
    'flat': 'One delivery fee on every night order.',
    'keep': 'Share of night orders kept once any store closes. 100% = every customer switches to a nearby store.',
    'basket': 'Change in basket value. +10% = customers spend 10% more.',
    'discount': 'Extra discount per order, paid by Zippto.',
    'rider': 'Change from today’s rider pay per order. +₹5 = riders cost ₹5 more per order.',
    'fee': 'One delivery fee on every night order. ₹25 is the fee already tested on customers.',
    'outlook': 'Cautious, Expected or Optimistic: sets demand and what happens when a store closes.',
    'period': 'Next 4 weeks uses the demand forecast. Last 8 weeks replays recorded demand.',
    'hours': 'Hours open from midnight. 4 = midnight to 4 am.',
    'avoid': 'Share of a closed store’s cost actually saved. 100% = all of it.',
    'horizon': 'Observed = 56 recorded nights. Lower / Central / Upper = 28-night forecast.',
}

ASK_LIMITS = [
    'Reads set phrases about the metrics listed above. It is a rule-based lookup, not an AI chatbot.',
    'Answers recorded results only (28 Sep – 22 Nov 2026): no forecasts and no what-ifs. '
    'Use Demand Forecasting or the Simulator for those.',
    'One city, week, hour band or customer group at a time, or a comparison across one of them.',
    'Planned for a later stage: a conversational assistant for free-form, follow-up questions.',
]

GLOSSARY = [
    ('GMV', 'Total value of goods bought, before discounts.'),
    ('Basket value (AOV)', 'Average order value: GMV ÷ orders.'),
    ('Commission', 'Zippto keeps 22% of basket value after discounts.'),
    ('Rider pay', 'Paid to delivery riders per order.'),
    ('Packaging', '₹7 per order.'),
    ('Night store cost', '₹2,300 per store per night, even with no orders.'),
    ('Contribution (CM)', 'Profit after rider pay, packaging and store costs.'),
    ('Break-even', 'Orders needed for profit to reach zero.'),
    ('Paid delivery (control)', 'Test customers who paid the usual fee.'),
    ('Free delivery (test)', 'Test customers who paid no fee.'),
    ('Lift', 'Change versus the paid-delivery group.'),
    ('Likely range', 'Where the true effect almost certainly lies (95%).'),
    ('Planning range', 'Low / expected / high demand. Estimates, not guarantees.'),
    ('Peak workload (P95)', 'Orders per store-hour exceeded on only 5% of past nights.'),
    ('Actual · Forecast · Simulated', 'Recorded · projected · what-if.'),
]
