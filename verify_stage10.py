"""Stage 10 · Ask the Data verification. Run: uv run python verify_stage10.py"""
from streamlit.testing.v1 import AppTest
from nightowl.ask import answer, parse
from nightowl.data import read, OUT
from nightowl.metrics import calculate, check, select

raw = read()
check(raw)
d = calculate(raw)
passed = 0


def ok(question, **expect):
    global passed
    a = answer(d, question)
    assert a.ok, (question, a.headline)
    for k, v in expect.items():
        actual = getattr(a.query, k) if k in ('key', 'metrics', 'rank') else a.query.filters[k]
        assert actual == v, (question, k, actual, v)
    passed += 1
    return a


def near(x, y, tol=1e-9):
    assert abs(float(x) - float(y)) <= tol, (x, y)


# Single values match metrics.select and the archive checkpoints in metrics.check
n, day = select(d).iloc[0], select(d, band='Day').iloc[0]
near(ok('How many night orders in total?', metrics=['orders']).table.orders[0], n.orders)
assert n.orders == 29343
near(ok('Day orders', band='Day').table.orders[0], day.orders)
near(ok('repeat rate').table.repeat_rate[0], n.repeat_rate)
a = ok('What share of orders come at night?', metrics=['share'])
near(a.table.share[0], n.orders / select(d, band='All').iloc[0].orders)
assert round(100 * a.table.share[0], 4) == 16.8904
r = select(d, 'Mumbai', 'Day', 2, 'control').iloc[0]
a = ok('On-time rate in Mumbai week 2 for control during the day', city='Mumbai', band='Day', wk=2, arm='control')
near(a.table.service[0], r.service)
near(ok('How many repeat buyers in Gurugram?', metrics=['repeaters']).table.repeaters[0],
     select(d, city='Gurugram').iloc[0].repeaters)
g = select(d, city='Gurugram').iloc[0]
near(ok('what do we make per order in Gurugram', metrics=['unit']).table.unit[0], g.unit)
near(ok('gmv per order', metrics=['aov']).table.aov[0], n.aov)
a = ok('costs in Mumbai', metrics=['riders', 'packaging', 'fixed'])
m = select(d, city='Mumbai').iloc[0]
assert [a.table[c][0] for c in ('riders', 'packaging', 'fixed')] == [m.riders, m.packaging, m.fixed]

# Rankings agree with an independent sort; polarity flips for cost-like metrics
a = ok('Which city has the lowest contribution per order?', key='city', rank='min')
cities = d.query("city!='All' and band=='Night' and wk==0 and arm=='All'")
assert a.table.city[0] == cities.loc[cities.unit.idxmin(), 'city'] == 'Hyderabad'
assert round(a.table.unit[0], 2) == -52.14 and a.headline.startswith('Hyderabad has the lowest')
a = ok('Which city has the worst late rate?', key='city', rank='worst')
late = (cities.orders - cities.ontime) / cities.orders
assert a.table.city[0] == cities.loc[late.idxmax(), 'city']
a = ok('best week for contribution in Mumbai', key='wk', city='Mumbai')
weeks = d.query("city=='Mumbai' and band=='Night' and wk>0 and arm=='All'")
assert a.table.wk[0] == weeks.loc[weeks.cm.idxmax(), 'wk']

# Breakdowns reconcile with the all-week and all-city rollups
a = ok('Night orders by week in Bengaluru', key='wk', city='Bengaluru')
assert list(a.table.wk) == list(range(1, 9))
near(a.table.orders.sum(), select(d, city='Bengaluru').iloc[0].orders, .005)
a = ok('orders by city', key='city')
near(a.table.orders.sum(), n.orders, .005)
a = ok('Weeks 2 to 4 orders in Mumbai', key='wk', city='Mumbai')
assert list(a.table.wk) == [2, 3, 4]

# Comparisons keep the question order and report first minus second
a = ok('Compare AOV in Mumbai and Hyderabad', key='city', metrics=['aov'])
assert list(a.table.city) == ['Mumbai', 'Hyderabad']
diff = select(d, city='Mumbai').iloc[0].aov - select(d, city='Hyderabad').iloc[0].aov
assert f'{abs(diff):.2f}' in a.headline and '−' in a.headline
a = ok('AOV at night vs day', key='band')
assert [round(v, 2) for v in a.table.aov] == [475.08, 575.30]
a = ok('night vs all hours orders', key='band')
assert list(a.table.band) == ['Night', 'All']
a = ok('Rider cost per order for free delivery vs control', key='arm', metrics=['riders_po'])
for row in a.table.itertuples():
    s = select(d, arm=row.arm).iloc[0]
    near(row.riders_po, s.riders / s.orders)
a = ok('How does Mumbai compare with other cities on AOV?', key='city')
assert len(a.table) == 4 and any('Mumbai ranks' in x for x in a.notes)

# Defaults and caveats are stated rather than silent
assert any('Night · 00–04 is used' in x for x in ok('repeat rate').notes)
assert any('not normalised' in x for x in ok('orders for free delivery vs control', key='arm').notes)
assert any('No metric was named' in x for x in ok('Tell me about Hyderabad', city='Hyderabad').notes)
assert any('Per-day' in x for x in ok('orders per day in Mumbai').notes)

# Out-of-scope questions are declined with a pointer, never answered with a wrong total
declined = {'forecast December orders': 'Demand Forecasting', 'What if we close two stores?': 'Simulator',
            'Is the free delivery effect significant?': 'Experiment Analysis', 'orders at 2 am': 'hour bands',
            'orders in Delhi': 'not in the data', 'orders in October': 'weekly', 'week 12 orders': 'outside',
            '': 'Type a question', 'hello': 'No metric',
            'Mumbai vs Hyderabad in week 3 vs week 4': 'one dimension', 'Which city is best?': 'Name a metric',
            'orders by store': 'store'}
# Priority 5: exclusions used to be declined. They now add up the cities that are left, so the total is checked instead.
a = ok('orders except Mumbai')
near(a.table.orders.sum(), sum(select(d, city=c).iloc[0].orders for c in ('Bengaluru', 'Gurugram', 'Hyderabad')), .005)
for question, text in declined.items():
    a = answer(d, question)
    assert not a.ok and text in a.headline, (question, a.headline)
    passed += 1
assert parse('riders got paid well').values['arm'] == []
assert parse('orders by time of day').values['band'] == []

# App: the page renders, answers from typed and example questions, and matches the Overview card
app = AppTest.from_file(str(OUT.parents[1] / 'streamlit_app.py'), default_timeout=30).run()
assert not app.exception
for key, val in zip(['city', 'band', 'wk', 'arm'], ['Mumbai', 'Day', 2, 'control']):
    app.selectbox(key='filter_' + key).set_value(val).run()
overview_orders = app.metric[0].value
app.sidebar.radio[0].set_value('Ask the Data').run()
assert not app.exception and not app.error
assert app.title[0].value == 'Ask the Data' and app.info, 'Help shown before a question'
app.text_input(key='ask_question').set_value('orders in Mumbai during the day in week 2 for control').run()
assert not app.exception and not app.error
assert app.subheader[0].value == f'Delivered orders: {overview_orders}'
assert app.metric[0].value == overview_orders
app.button(key='ask_example_0').click().run()
assert not app.exception and not app.error
assert app.text_input(key='ask_question').value == 'Which city has the lowest contribution per order?'
assert app.subheader[0].value.startswith('Hyderabad has the lowest')
app.text_input(key='ask_question').set_value('Compare orders, AOV and on-time rate by city').run()
assert not app.exception and not app.error and app.radio(key='ask_chart')
app.radio(key='ask_chart').set_value('On-time rate').run()
assert not app.exception and not app.error
# Priority 5: the page used to send forecast questions to another page. It now answers them from the Stage 7 forecast.
# “Next month” is declined, because the only forecast covers 23 Nov – 20 Dec 2026.
app.text_input(key='ask_question').set_value('forecast next month').run()
assert not app.exception and not app.error and not app.subheader and '23 Nov – 20 Dec 2026' in app.warning[0].value
app.text_input(key='ask_question').set_value('What is the demand forecast?').run()
assert not app.exception and not app.error and app.subheader[0].value.startswith('14,110 night orders are forecast')
for page in app.sidebar.radio[0].options:
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception and not app.error, page
assert len(app.sidebar.radio[0].options) == 8
print(f'PASS · {passed} question checks, rollups, rankings, declines and eight pages including Ask the Data')
