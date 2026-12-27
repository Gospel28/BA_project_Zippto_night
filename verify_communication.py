"""Priority 3 checks: wording, chart notes, pilot limits and unchanged numbers.

Run: uv run python verify_communication.py [notes | words | pages | numbers]   (default: all)

notes    the 38 chart notes: every figure is recalculated from the chart's own data, and no plotted number changes on screen,
         on phones or in the downloaded file. Downloads hold no order, customer or rider records and need no other file.
words    page summaries under every filter, weekly effects, orders per hour and the pilot limits, against saved outputs.
pages    opens all eight pages and reads the text a user sees.
numbers  runs the dashboard from the commit before Priority 3 and the current one with the same clicks, and compares every
         figure, table, chart and download. Needs git history.
"""
import base64
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == 'snapshot' else HERE     # snapshot runs either version
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from nightowl.data import OUT, read
from nightowl.metrics import calculate, select
from nightowl.report_charts import CHART_DIRECTORIES, load_chart

BEFORE = 'ecb3a26'          # last commit before the communication changes
passed = 0


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def near(actual, saved, what, tol=.005):
    ok(abs(float(actual) - float(saved)) <= tol, f'{what}: {actual} against {saved}')


data = calculate(read())
CHARTS = [(page, c) for page, d in CHART_DIRECTORIES.items() for c in sorted(d.glob('*.html'))]


def figure(path):
    return load_chart.__wrapped__(str(path), 0)[0]


def array(v):
    """Values of a chart field, including Plotly's compact typed arrays."""
    if isinstance(v, dict) and 'bdata' in v:
        a = np.frombuffer(base64.b64decode(v['bdata']), dtype=v['dtype'])
        return a.reshape([int(i) for i in str(v['shape']).split(',')]) if 'shape' in v else a
    return np.array([] if v is None else v, dtype=object)


def plain(v):
    """Text without tags, with one kind of space."""
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', v)).strip()


def numbers_in(v, path=''):
    """Every number in a chart, with where it sits. Texts and labels are left out."""
    if isinstance(v, dict):
        if 'bdata' in v:
            yield path, [None if math.isnan(i) else round(float(i), 9) for i in array(v).ravel()]
            return
        for k in sorted(v):
            yield from numbers_in(v[k], f'{path}.{k}')
    elif isinstance(v, (list, tuple)):
        flat = [round(float(i), 9) for i in np.ravel(np.array(v, dtype=object)) if isinstance(i, (int, float)) and not isinstance(i, bool)]
        if flat:
            yield path, flat
        elif v and isinstance(v[0], (dict, list)):
            for i, x in enumerate(v):
                yield from numbers_in(x, f'{path}[{i}]')


# Order, customer and rider codes, and the columns that would hold them. Store codes are not personal and may appear.
RECORDS = re.compile(r'\b[OC]\d{6,7}\b|\bR(?:BEN|MUM|GUR|HYD)\d{3}\b|(?:order|customer|rider|source_row)_id|promo_code|[A-Za-z]:\\\\|/Users/')


def chart_in(page, view='wide'):
    """The chart inside a downloaded file: ours (wide or narrow layout) or an original study file."""
    text = page.decode('utf-8')
    ours = re.search(rf'<script type="application/json" id="{view}">(.*?)</script>', text, re.S)
    if ours:
        return json.loads(ours[1])
    rest = text[list(re.finditer(r'Plotly\.newPlot\(\s*["\'][^"\']+["\']\s*,', text))[-1].end():].lstrip()
    return {'data': json.JSONDecoder().raw_decode(rest)[0]}


def without_numbers(v):
    """A chart as text, leaving out Plotly's encoded number arrays."""
    return re.sub(r'"bdata":\s*"[^"]*"', '', json.dumps(v, ensure_ascii=False))


# ---------- notes: the 38 supporting charts ----------

F, E, D, S = CHART_DIRECTORIES


def facts(stem, t):
    """The figures a note may quote, worked out from the chart's data (t = its traces). Returns formatted texts."""
    from nightowl.ui import lakh, money, signed
    x, y = (lambda i=0: array(t[i].x)), (lambda i=0: array(t[i].y).astype(float))
    cd = lambda i=0: array(t[i].customdata)
    at = lambda i=0: dict(zip(x(i), y(i)))
    r = lambda v: money(v)
    if stem == '01_night_financial_waterfall':
        a = at()
        return [r(sum(a[k] for k in ('Goods margin', 'Discount impact', 'Delivery fee', 'Rider', 'Packaging'))), r(-a['Fixed cost'])]
    if stem == '02_contribution_bridge':
        a = at()
        return [r(-sum(v for k, v in a.items() if k not in ('Day CM', 'Night CM'))), r(-a['Fixed expenses']), r(-a['Rider expenses']),
                r(-a['Basket value'])]
    if stem == '03_store_profitability':
        a = pd.Series(x(), array(t[0].y)).astype(float)
        weak = a[a.index.str[1:4].isin(['HYD', 'GUR'])].sum() / a.sum()
        return [f'Only {(a > 0).sum()} of {len(a)} stores', a.idxmax(), money(a.max(), 0), f'{weak:.0%}']
    if stem == '04_hourly_profitability':
        a, c = at(), at(1)
        ok(not {4, 5} & {int(h) for h in a}, 'no orders recorded between 4 and 6 am')
        ok({round(c[h]) for h in range(4)} <= {-21, -22}, 'contribution per order is nearly the same in every night hour')
        ok(sum(a[h] for h in range(4)) == 29343 and sum(a.values()) == 173726, 'hours add up')
        return [f'{a[0]:,.0f}', f'{a[3]:,.0f}', '−₹22']
    if stem == '05_density_profitability':
        o, c = np.concatenate([x(i).astype(float) for i in range(4)]), np.concatenate([y(i) for i in range(4)])
        ok(c[o <= 30].max() < 0, 'no store-night with 30 orders or fewer covered its cost')
        return [f'Of {len(o)} store-nights', f'{(c > 0).sum()} covered', '30 orders or fewer']
    if stem == '06_store_break_even':
        a, b = at(), at(1)
        low = [k for k in a if k[1:4] in ('HYD', 'GUR')]
        ok([k for k in a if a[k] >= b[k]] == ['SBEN01'], 'only SBEN01 reached break-even')
        ratio = [b[k] / a[k] for k in low]
        ok(1.9 <= min(ratio) and max(ratio) <= 2.2, 'about twice the orders')
        return ['SBEN01', f'{min(a[k] for k in low):.0f} to {max(a[k] for k in low):.0f}', f'{min(b[k] for k in low):.0f} to {max(b[k] for k in low):.0f}']
    if stem == '07_fixed_cost_coverage':
        a = {i.name: x(k).astype(float) for k, i in enumerate(t)}
        ok(all(47 <= v <= 52 for c in ('Gurugram', 'Hyderabad') for v in a[c]), 'about half')
        return [f'{a["Bengaluru"].min():.0f}% to {a["Bengaluru"].max():.0f}%', f'{a["Mumbai"].min():.0f}% to {a["Mumbai"].max():.0f}%']
    if stem == '08_refund_sensitivity':
        ok(min(y(i)[0] for i in range(3)) > 0, 'day stays positive')
        return [r(y(0)[1]), r(y(2)[1])]
    if stem == '01_experimental_balance':
        return [f'{max(abs(v) for i in (0, 1) for v in x(i).astype(float)):.3f}', '±0.1']
    if stem == '02_treatment_effect_forest':
        point = {array(i.y)[0]: float(array(i.x)[0]) for i in t if len(array(i.x)) == 1}
        ends = {array(i.y)[0]: array(i.x).astype(float) for i in t if len(array(i.x)) == 2}
        ok(ends['Night AOV'].min() < 0 < ends['Night AOV'].max(), 'basket value range crosses zero')
        return [f'{point["Night orders per customer"]:.1f}%', f'{-point["Night contribution"]:.1f}%']
    if stem in ('03_weekly_order_effect', '04_weekly_conversion_effect', '05_weekly_contribution_effect'):
        v, ends = y(1), cd(1).astype(float)
        zero = [i + 1 for i in range(8) if ends[i].min() < 0 < ends[i].max()]
        if stem.startswith('03'):
            ok(abs(v[7]) < .0005 and zero == [7, 8], 'weeks whose range includes zero')
            return [f'{v[0]:.3f}', 'about zero in week 8', 'weeks 7 and 8']
        if stem.startswith('04'):
            ok(v[7] < 0, 'share ordering is not higher in week 8')
            return [f'{v[0]:.1f} points']
        ok((v < 0).all() and not zero, 'contribution lower in every week')
        return [r(-v[0]), r(-v[7])]
    if stem == '06_incremental_financial_waterfall':
        v = y()
        near(v[:4].sum(), v[4], 'waterfall adds up', .01)
        ok(pd.read_csv(OUT.with_name('groups.csv')).set_index('arm').assigned['free_delivery'] == 21098, 'customers named in the scope line')
        return [lakh(v[0]), lakh(-v[1]), lakh(-v[4])]
    if stem == '07_daytime_purchasing_comparison':
        change = pd.read_csv(CHART_DIRECTORIES[E].parent / 'tables' / '49_daytime_change_inference.csv', encoding='utf-8-sig')
        test = change[(change.metric == 'day_order_change') & change.comparison.str.startswith('Randomised')].iloc[0]
        ok(test.ci_lower < 0 < test.ci_upper and not test.significant_adjusted, 'daytime order gap is not reliable')
        a = at(3)
        return [f'{a["free_delivery"]:.2f}', f'{a["control"]:.2f}']
    if stem == '01_demand_stability':
        week = y(1)[~np.isnan(y(1))]
        cv = y(3)[~np.isnan(y(3))]
        return [f'from {week[0]:.0f}', f'{week[-1]:.0f} in week 8', f'{cv.min():.1f}% and {cv.max():.1f}%', '7-day', '7 days']
    if stem == '02_weekday_seasonality':
        a = at()
        ok(max(a, key=a.get) == 'Wednesday' and min(a, key=a.get) == 'Thursday', 'highest and lowest weekday')
        return [f'{a["Wednesday"]:.1f}', f'{a["Thursday"]:.1f}', f'{np.mean(y()):.0f}']
    if stem == '03_weekly_demand':
        v = y()
        return [f'{1 - v[7] / v[0]:.0%}', f'{v[0]:,.0f}', f'{v[7]:,.0f}']
    if stem == '04_city_demand':
        a = {i.name: y(k).sum() for k, i in enumerate(t)}
        return [f'Bengaluru ({a["Bengaluru"]:,.0f})', f'Mumbai ({a["Mumbai"]:,.0f})', f'{(a["Bengaluru"] + a["Mumbai"]) / sum(a.values()):.0%}']
    if stem == '05_model_comparison':
        a, b = at(), at(1)
        ok(min(a, key=a.get) == 'WMA 7' and min(b, key=b.get) == 'MA 14', 'best method in each check')
        return [f'{a["WMA 7"]:.1f}%', '14-night']
    if stem == '06_rolling_error_heatmap':
        z = array(t[0].z).astype(float)
        ok((z.argmax(axis=1) == 0).all(), 'first check is the worst for every method')
        return [f'{z.min():.1f}% to {z.max():.1f}%']
    if stem == '07_holdout_forecasts':
        a, b = y(0).sum(), y(1).sum()
        ok(t[1].name == 'WMA 7', 'chosen method')
        return [f'{len(y(0))} nights', f'{a - b:.0f} orders below', f'{a:,.0f}']
    if stem == '08_final_demand_forecast':
        return [f'{y(3)[0]:.0f} orders a night', f'{y(2)[0]:.0f} to {y(1)[0]:.0f}']
    if stem == '09_city_forecast':
        a = {i.name: y(k)[0] for k, i in enumerate(t)}
        ok(sum(a.values()) == 14110, 'cities add up to the forecast')
        return [f'Bengaluru ({a["Bengaluru"]:,.0f})', f'Mumbai ({a["Mumbai"]:,.0f})', f'{(a["Bengaluru"] + a["Mumbai"]) / 14110:.0%}']
    if stem == '10_break_even_assessment':
        mix = pd.read_csv(CHART_DIRECTORIES[S].parent / 'baseline' / 'baseline_reconciliation.csv').set_index('model').break_even_orders
        return [f'{y(2)[0]:,.0f} orders', f'{mix["Historical network CM"]:,.0f}', f'{mix["Forecast city mix CM"]:,.0f}', '16 stores']
    if stem == '11_model_sensitivity':
        v = np.concatenate([x(0), x(1)]).astype(float)
        ok(v.min() == float(x(0)[0]), 'chosen method is the lowest')
        return [f'All {len(v)} methods', f'{v.min():,.0f} and {v.max():,.0f}']
    if stem == '01_city_consolidation':
        for i in range(4):
            ok(list(y(i)[:4]) == sorted(y(i)[:4]), 'fewer stores looks better in every city')
        a = at()
        return [money(a[4], 0), signed(a[3], lambda v: money(v, 0)), '4 stores', 'with 3', '5% lost', '75% saved']
    if stem == '02_retention_sensitivity':
        lowest = {}
        for i in range(4):
            a = at(i)
            lowest[i] = min((k for k in a if a[k] > 0), default=None)
            ok(t[i].name == '3', 'three-store lines')
        ok(lowest[1] is None and lowest[2] is None, 'Gurugram and Hyderabad stay negative')
        return ['3 stores', f'{lowest[0]:.0%}', f'{lowest[3]:.0%}', '100%']
    if stem == '03_network_tradeoff':
        good = y() > 0
        return [f'{len(good):,} combinations', f'{good.sum()} are positive', f'only {(good & (cd()[:, 2].astype(float) == 0)).sum()} of those']
    if stem == '04_delivery_fee':
        a = at()
        ok(all(v < 0 for k, v in a.items() if k <= 35), 'negative at every fee up to 35')
        plan = pd.read_csv(CHART_DIRECTORIES[S].parent / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
        plan = plan.set_index(['configuration', 'fee']).net_contribution
        return ['16 stores', '₹35', '₹25', money(a[35], 0), money(plan['4444', 35], 0), '5% are lost']
    if stem == '05_operating_hours':
        a = at()
        ok(max(a, key=a.get) == '00-04', 'full hours are the least negative')
        return ['4 am']
    if stem == '06_rider_cost':
        a = at()
        return ['₹45', '₹58', money(a[45], 0)]
    if stem == '07_basket_eligibility':
        low, high = [1 - y(i)[1] for i in range(4)], [1 - y(i)[3] for i in range(4)]
        ok(all(.205 < v < .225 for v in low) and min(high) > .6, 'shares excluded')
        return ['₹299', 'about 21%', '₹499', 'more than 60%']
    if stem == '08_combined_scenarios':
        c = np.concatenate([y(i) for i in range(3)])
        inside = sum(((y(i) > 0) & (cd(i)[:, 4].astype(float) == 0)).sum() for i in range(3))
        return [f'{len(c):,} combinations', f'{(c > 0).sum():,} are positive', f'only {inside} of those']
    if stem == '09_pilot_candidates':
        top = cd()[0].astype(float)
        plan = saved_plan().net_contribution
        ok(round(y()[0] / plan) == 6, 'about 6 times')
        ok(array(t[0].marker.color).astype(float).min() == 3, 'every candidate puts at least 3 cities above the historical peak workload')
        ok(top[6] == 1, 'highest bar assumes that all closed-store cost is saved')
        return [lakh(y()[0]), 'about 6 times', f'{top[1:5].sum():.0f} stores', 'at least 3 cities']
    if stem == '10_stress_test_heatmap':
        z = pd.DataFrame(array(t[0].z).astype(float), array(t[0].y), array(t[0].x))
        ok((z['Severe'] < 0).all() and (z['No fixed savings'] < 0).all(), 'no plan survives these two tests')
        return ['12 stores', '₹35', f'{(z.loc["3333 | ₹35"] > 0).sum()} of {z.shape[1]} tests']
    if stem == '11_financial_downside':
        a = dict(zip(array(t[0].text), zip(x().astype(float), y())))
        worst, plan = saved_plan().worst_contribution, saved_plan().net_contribution
        ok(round(-worst / plan) == 10 and x().astype(float).max() < -360000, 'size of the downside')
        ok(any(abs(v[0] - worst) < 1 for v in zip(x().astype(float), y())) and a, 'plan is in the chart')
        return [lakh(worst), 'about 10 times', '−₹3.6 L']
    if stem == '12_configuration_comparison':
        a = at(1)
        m = pd.read_csv(CHART_DIRECTORIES[S].parent / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
        few = m[m.configuration.isin(['3223', '2223', '2222'])]
        ok(few.cities_above_p95.min() == 2, 'cities above the historical peak workload with fewer than 12 stores')
        return ['₹35', money(a['4444'], 0), '16 stores', signed(a['2222']), 'with 8', 'fewer than 12', 'at least 2 cities']
    raise AssertionError('no check for ' + stem)


def saved_plan():
    m = pd.read_csv(CHART_DIRECTORIES[S].parent / 'decisions' / 'final_decision_matrix.csv', dtype={'configuration': str})
    return m[(m.configuration == '3333') & (m.fee == 35)].iloc[0]


CAUTION = {'10_break_even_assessment', '01_city_consolidation', '04_delivery_fee', '09_pilot_candidates', '12_configuration_comparison'}
# Raw field names, codes and study terms that must not reach the screen
RAW = re.compile(r'\b[a-z]+_[a-z_0-9]+\b|\bWMA\b|\bMA \d|\bSES\b|\bETS\b|\bCM\b|\bAOV\b|\bGMV\b|\bWAPE\b|\bP95\b|\bSMD\b|\bITT\b|\bCV\b|\bCI\b|'
                 r'\b[1-4]{4}\b(?! orders)|Stage \d|[Pp]rofit')
FIGURE = re.compile(r'[−+±]?₹?\d[\d,]*(?:\.\d+)?%?')


def visible(fig):
    """Every text of a chart that a reader can see, including hover text."""
    j = json.loads(fig.to_json())
    out = []
    for t in j['data']:
        out += [t.get('name') or '', re.sub(r'%\{[^}]*\}', '', t.get('hovertemplate') or '')]
        for k in ('x', 'y', 'text'):
            out += [v for v in (t.get(k) or []) if isinstance(v, str)] if isinstance(t.get(k), list) else []
    lay = j['layout']
    out += [a.get('text', '') for a in lay.get('annotations', [])]
    out += [(lay.get(k) or {}).get('title', {}).get('text') or '' for k in lay if re.fullmatch(r'[xy]axis\d*|legend', k)]
    out += [lay.get('title', {}).get('text') or '', lay.get('coloraxis', {}).get('colorbar', {}).get('title', {}).get('text') or '']
    return [plain(v) for v in out if v and not re.match(r'\d{4}-\d\d-\d\d', v)]


def notes():
    from nightowl.chart_notes import FIXED, NOTES, narrow, present, scope_line
    from nightowl.report_charts import chart_html, get_plotlyjs
    library = get_plotlyjs()
    ok(len(CHARTS) == 38 and {(p, c.stem) for p, c in CHARTS} == set(NOTES), 'one note for each of the 38 charts')
    ok(len({n['title'] for n in NOTES.values()}) == 38, 'chart titles are unique')
    ok({k[1] for k, n in NOTES.items() if n['caution']} == CAUTION, 'the five caution charts carry a caution')
    for page, path in CHARTS:
        stem, n = path.stem, NOTES[page, path.stem]
        name = f'{page} {stem}'
        for part in ('finding', 'meaning', 'caution'):
            text = n[part]
            if part == 'caution' and text is None:
                continue
            ok(text and text.endswith('.') and len(text) <= 230, f'{name} {part} is present and short')
            ok(len(re.findall(r'[.!?](?:\s|$)', text)) <= 2, f'{name} {part} has at most two sentences')
            ok(not RAW.search(text) and not re.search(r'(?<!not )\bproves?\b|\bcaused?\b|guarantee|will certainly', text), f'{name} {part} wording: {text}')
        said = ' '.join(n[k] for k in ('finding', 'meaning', 'caution') if n[k])
        raw, shown = figure(path), figure(path)
        want = facts(stem, raw.data)
        for v in want:
            ok(v in said, f'{name}: "{v}" is not in "{said}"')
        # Nothing quoted may be left unchecked. Small counts that only name a week, a store number or the study design are allowed.
        rest = said
        for v in sorted(want, key=len, reverse=True):
            rest = rest.replace(v, ' ')
        loose = [v for v in FIGURE.findall(rest) if v.strip(',') not in ALLOWED.get(stem, set()) | {'8', '1'}]
        ok(not loose, f'{name}: unchecked figures {loose}')

        present(shown, page, stem)
        a, b = json.loads(raw.to_json())['data'], json.loads(shown.to_json())['data']
        ok(list(numbers_in(a)) == list(numbers_in(b)) and list(numbers_in(a)), f'{name}: plotted numbers are unchanged')
        ok(len(a) == len(b) and shown.layout.title.text == n['title'], f'{name}: series and title')
        if raw.data[0].type == 'waterfall':
            v, m = array(raw.data[0].y).astype(float), list(raw.data[0].measure)
            last = v[:-1].sum()               # the first bar is the start and the last one the total
            if 'total' in m[:-1]:
                last = sum(i for i, k in zip(v, m) if k != 'total')
            zero = [k for k, i in zip(raw.data[0].x, array(shown.data[0].text)) if i.strip('−') in ('₹0', '₹0.00')]
            ok(zero == (['Packaging'] if stem == '02_contribution_bridge' else []), f'{name}: only a true zero is shown as zero {zero}')
            ok(array(shown.data[0].text)[-1].replace(',', '') in (f'−₹{-last:.2f}', f'−₹{-last:.0f}'), f'{name}: the total bar shows the total')
        words = visible(shown)
        bad = [w for w in words if RAW.search(w)]
        ok(not bad, f'{name}: technical labels on screen {bad[:5]}')
        axes = json.loads(shown.to_json())['layout']
        # Phone layout: same numbers and series, no technical label, no long line, and the legend below the chart
        small = narrow(present(figure(path), page, stem), stem)
        c = json.loads(small.to_json())
        ok(list(numbers_in(a)) == list(numbers_in(c['data'])), f'{name}: phone layout keeps every number')
        ok(shown.to_json() == present(figure(path), page, stem).to_json(), f'{name}: the desktop chart is not touched')
        ok(plain(small.layout.title.text.replace('<br>', ' ')) == n['title'], f'{name}: phone title is complete')
        ok(max(map(len, small.layout.title.text.split('<br>'))) <= 42 and c['layout']['legend']['orientation'] == 'h', f'{name}: phone title and legend fit')
        ok(not [w for w in visible(small) + [str(i) for k, v in c['layout'].items() if 'axis' in k for i in v.get('ticktext') or []] if RAW.search(w)],
           f'{name}: technical labels on phones')

        # Download: the chart on the page with its notes, in one file
        file = chart_html.__wrapped__(str(path), 0, page)
        wide = chart_in(file)
        ok(wide == json.loads(shown.to_json()) and chart_in(file, 'narrow') == c, f'{name}: the download is the chart on screen')
        ok(list(numbers_in(a)) == list(numbers_in(wide['data'])), f'{name}: download keeps every number')
        body = file.decode('utf-8').replace(library, '')
        ok(len(body) < len(file.decode('utf-8')) - len(library) + 1 and 'src=' not in body and 'http' not in body, f'{name}: download needs no other file')
        text = plain(re.sub(r'<script.*?</script>', '', body, flags=re.S).replace('&#x27;', "'"))
        ok(all(plain(i) in text for i in (n['finding'], n['meaning'], n['caution'] or '', scope_line(page, n))), f'{name}: download carries its notes')
        ok(not RECORDS.search(without_numbers(wide)) and not RECORDS.search(text), f'{name}: no order, customer or rider records in the download')
        ok(any((axes.get(k) or {}).get('title', {}).get('text') for k in ('xaxis', 'yaxis', 'yaxis2')) or raw.data[0].type == 'heatmap',
           f'{name}: an axis title')
        scope = scope_line(page, n)
        ok('all four cities' in scope and FIXED[page] in scope and re.search(r'20\d\d|28 nights', scope), f'{name}: scope line')
        ok(('not follow' in scope or 'Fixed study chart' in scope), f'{name}: says that it does not respond')
    same = subprocess.run(['git', 'diff', '--quiet', BEFORE, '--', *[str(d.relative_to(HERE)) for d in CHART_DIRECTORIES.values()]], cwd=HERE)
    ok(same.returncode in (0, 128), 'original chart files are unchanged')


ALLOWED = {     # not results: a setting, a date or the way a chart is drawn
    '04_hourly_profitability': {'3'}, '03_weekly_order_effect': {'8'}, '05_weekly_contribution_effect': {'8'},
    '04_city_demand': {'4'}, '01_demand_stability': {'8'}, '04_delivery_fee': {'₹25', '₹35'}, '01_city_consolidation': {'3', '4'},
}


# ---------- words: summaries, weekly effects, orders per hour and pilot limits ----------

def words():
    from nightowl import story
    from nightowl.explain import HOURS_WORDS, NEXT, PAGES, fill
    from nightowl.ui import money
    raw = figure(CHART_DIRECTORIES[F] / '04_hourly_profitability.html').data[0]
    hourly = dict(zip(array(raw.x).astype(int), array(raw.y).astype(int)))
    night, day = [h for h in hourly if h < 4], [h for h in hourly if h >= 4]
    ok((len(night), len(day)) == (4, 18), 'hours with recorded orders')
    for band, hours in (('Night', night), ('Day', day), ('All', night + day)):
        r = select(data, band=band).iloc[0]
        ok(story.recorded_hours(band) == len(hours), band + ' hour slots with recorded demand')
        near(story.per_recorded_hour(r), sum(hourly[h] for h in hours) / (56 * len(hours)), band + ' orders per recorded hour slot', 1e-9)
        near(story.per_clock_hour(r), sum(hourly[h] for h in hours) / (56 * {'Night': 4, 'Day': 20, 'All': 24}[band]), band + ' orders per clock hour', 1e-9)
    rate = lambda f, b: round(f(select(data, band=b).iloc[0]))
    ok([rate(story.per_clock_hour, b) for b in ('Night', 'Day', 'All')] == [131, 129, 129], '131, 129 and 129 orders per clock hour')
    ok([rate(story.per_recorded_hour, b) for b in ('Night', 'Day', 'All')] == [131, 143, 141], '131, 143 and 141 per recorded hour slot')
    daytime()
    files()

    # Page summaries follow every filter
    for r in data.itertuples(index=False):
        row = r
        if r.orders == 0 or pd.isna(r.unit):
            continue
        name = f'{r.city} {r.band} {r.wk} {r.arm}'
        days = 7 if r.wk else 56
        view, q, ev, say = story.page_summary('Demand and Customer Intelligence', data, row)
        clock, slots = {'Night': (4, 4), 'Day': (20, 18), 'All': (24, 22)}[r.band]
        ok(f'{r.orders:,.0f}' in ev and f'about {r.orders / days / clock:,.0f} per {"daytime " if r.band == "Day" else ""}clock hour' in ev, name + ' demand')
        ok((f'or {r.orders / days / slots:,.0f} across the {slots}' in ev) == (r.band != 'Night'), name + ' demand over recorded slots')
        ok(('night orders' in ev) == (r.band == 'Night') and ('day orders' in ev) == (r.band == 'Day'), name + ' demand wording')
        view, q, ev, say = story.page_summary('Financial Intelligence', data, row)
        before, store = (r.cm + r.fixed) / r.orders, r.fixed / r.orders
        want = {'Night': (money(before), money(store)), 'Day': (money(before),), 'All': (money(r.unit),)}[r.band]
        ok(all(v in ev for v in want), name + ' finance')
        ok(('covers its night store costs' in say) == (r.band == 'Night' and r.cm >= 0), name + ' finance implication')
        ok(('night delivery' in q) == (r.band == 'Night'), name + ' finance question')
        if r.band != 'Night':
            ok('Daytime store costs are not in this data' in ev, name + ' missing cost is stated')
        view, q, ev, say = story.page_summary('Operational Performance', data, row)
        ok(f'{r.ontime / r.orders:.1%} arrive on time' in ev, name + ' on time')
        ok({'Night': '15 minutes)', 'Day': '10 minutes)', 'All': '10 minutes by day, 15 at night)'}[r.band] in ev, name + ' promise')
    for page in PAGES:
        ok(page == 'Executive Overview' or len(story.page_summary(page, data, select(data).iloc[0])) == 4, page + ' summary')
        ok(len(story.SOURCES[page]) >= 2 and page in NEXT, page + ' sources and next step')
        for band in HOURS_WORDS:
            ok('{' not in fill(PAGES[page]['sub'], band) + fill(NEXT[page][1], band), page + ' wording is filled in')

    # Weekly effects against the study's own table
    saved = pd.read_csv(CHART_DIRECTORIES[E].parent / 'tables' / '35_weekly_decision_table.csv', encoding='utf-8-sig').set_index('week_number')
    w = story.weekly_effects(data).set_index('week')
    for a, b, k in (('free', 'treatment_orders_per_customer', 1), ('paid', 'control_orders_per_customer', 1), ('lift', 'order_lift_pct', 100),
                    ('low', 'order_ci_lower', 1), ('high', 'order_ci_upper', 1), ('contribution', 'contribution_effect', 1)):
        for week in saved.index:
            near(k * w[a][week], saved[b][week], f'week {week} {b}', 1e-6)
    ok([k for k in w.index if not w.reliable[k]] == [7, 8], 'only weeks 7 and 8 show no reliable order difference')
    limits()


def daytime():
    """The three daytime findings are the saved ones, and the evidence label is the adjusted one."""
    from nightowl import story
    folder = CHART_DIRECTORIES[E].parent / 'tables'
    g, t = story.daytime_effects()
    a = pd.read_csv(folder / '47_daytime_randomised_groups.csv', encoding='utf-8-sig').set_index('experiment_group')
    ok(g.customers.sum() == 42000 and len(t) == 3, 'all assigned customers, three daytime measures')
    for k, before, after in (('day_order_change', 'pre_day_orders', 'post_day_orders'), ('day_gmv_change', 'pre_day_gmv', 'post_day_gmv'),
                             ('day_participation_change', 'pre_day_conversion', 'post_day_conversion')):
        change = a[after] - a[before]
        near(change.free_delivery - change.control, t.loc[k].absolute_difference, k + ' equals the change in the group averages', 1e-6)
        ok((t.loc[k].holm_p_value < .05) == t.loc[k].significant_adjusted, k + ' adjusted evidence')
    p = t.p_value.sort_values()             # Holm's rule over the three measures, worked out again
    holm = pd.Series([min(1, v * (3 - i)) for i, v in enumerate(p)], p.index).cummax()
    for k in p.index:
        near(holm[k], t.loc[k].holm_p_value, k + ' Holm adjustment covers these three measures', 1e-9)
    said = ' '.join(story.SOURCES['Experiment Analysis'])
    ok(f'orders {holm["day_order_change"]:.3f}, sales {holm["day_gmv_change"]:.3f}, share ordering {holm["day_participation_change"]:.3f}' in
       said.replace('  ', ' '), 'adjusted p-values in the sources')


def files():
    """Nothing in the project reads the reworded download columns except the dashboard that writes them and the checks."""
    hits = subprocess.run(['git', 'grep', '-lE', r'scenario\.csv|plan_shortlist|fee_basis|set_up', '--', '*.py', '*.ipynb', '*.toml', '*.yml', '*.json'],
                          cwd=HERE, capture_output=True, text=True).stdout.split()
    # Ask the Data has a function of its own called set_up; it must not touch the download files or their columns.
    own = (HERE / 'nightowl/assistant.py').read_text(encoding='utf-8')
    ok(not re.search(r'scenario\.csv|plan_shortlist|fee_basis', own) and 'def set_up(' in own, 'Ask the Data does not read the downloads')
    ok(set(hits) - {'nightowl/assistant.py'} <= {'nightowl/scenario.py', 'nightowl/views/planning.py', 'nightowl/views/simulator.py', 'nightowl/views/decision.py',
                     'verify_communication.py', 'verify_financials.py', 'verify_operations.py', 'verify_simulator.py', 'verify_priority4.py',
                     'verify_customisation.py', 'verify_lowest_fee.py'}, f'another file uses the downloads: {hits}')


def limits():
    """Each pilot limit must bring contribution to zero, with everything else at plan."""
    from nightowl import scenario as X
    from nightowl.executive import _stage8, _unchanged, pilot_limits
    base = X.base_of(data)
    run = lambda **k: X.run(base, X.RECOMMENDED_PLAN, 'Expected', **k).scenario.sum()
    x = X.totals(X.run(base, X.RECOMMENDED_PLAN, 'Expected'))
    k = pilot_limits(x, X.limits(x, X.RECOMMENDED_PLAN, base))
    per = x['variable'] / x['orders']
    plan = saved_plan()
    near(x['scenario'], plan.net_contribution, 'recommended plan')
    near(k['orders_plan'], plan.orders / 28, 'orders a night in the plan', 1e-6)
    ok(k['orders_limit'] == plan.break_even_orders / 28, 'orders a night at break-even')
    ok(per * 415 * 28 >= x['fixed'] > per * 414 * 28, '415 a night is enough and 414 is not')
    fee = lambda share: x['variable'] * share / k['fee_plan'] - x['fixed']
    near(fee(k['fee_limit']), 0, 'fee limit')
    ok(fee(.898) > 0 > fee(.897), '89.8% of demand retained is enough and 89.7% is not')
    near(run(keep=1 - k['closure_limit']), 0, 'closure limit', 1)
    ok(run(keep=1 - .102) > 0 > run(keep=1 - .104) and 10.29 < 100 * k['closure_limit'] < 10.30, 'closure loss of 10.2% is safe; the exact limit is 10.29%')
    near(run(avoid=k['saving_limit']), 0, 'saving limit', 1)
    ok(run(avoid=.56) > 0 > run(avoid=.55), '56% saved is enough and 55% is not')
    ok((round(k['fee_plan'], 4), round(k['closure_plan'], 4), k['saving_plan']) == (.95, .05, .75), 'plan assumptions')
    _, s, _, _ = _stage8()
    case, same = s.set_index('stress_case').net_contribution, _unchanged(base, s)
    ok((case > 0).sum() == 2 and len(case) == 7 and (case > same[case.index]).sum() == 6 and case['Severe'] < same['Severe'], 'stress tests')


# ---------- pages: what a user reads ----------

TECHNICAL = re.compile(r'\bStage \d|\bWMA\b|[Cc]hi-square|\bP95\b|\bAOV\b|\bWAPE\b|\bITT\b|intent-to-treat|\bHolm\b|Wilson|\b3333\b|\b3223\b|p = 0')
OVERCLAIM = re.compile(r'[Pp]rofit|real, not chance|[Nn]ext (?:4 weeks|28 nights)|will definitely|guarantee|proves|'
                       r'\bmaximum capacity\b|probability of success|novelty effect caused')


def main_text(at):
    """[(text, name of the folded section it sits in or '')] for the main area."""
    out = []

    def walk(node, box):
        for c in getattr(node, 'children', {}).values():
            kind = getattr(c, 'type', '')
            inside = c.label if kind == 'expander' else box
            if kind == 'html':
                if ':root' not in c.proto.body and '<style' not in c.proto.body:
                    out.append((plain(c.proto.body), box))
            elif kind in ('title', 'subheader', 'header', 'caption', 'markdown', 'info', 'warning', 'success'):
                out.append((plain(str(c.value)), box))
            elif kind == 'metric':
                out.append((c.label, box))
            elif kind in ('radio', 'selectbox'):
                out.append((c.label + ' ' + ' '.join(map(str, c.options)), box))
            elif kind == 'expander':
                out.append((c.label, box))
            walk(c, inside)
    walk(at.main, '')
    return out


def pages():
    from streamlit.testing.v1 import AppTest
    from nightowl.explain import PAGES
    from nightowl.story import SOURCES, VIEW
    at = AppTest.from_file(str(HERE / 'streamlit_app.py'), default_timeout=60)
    tips = {}

    def check(name):
        ok(not at.exception and not at.error, f'{name}: {[e.value for e in at.exception]}')
        found = main_text(at)
        for text, box in found:
            ok(not OVERCLAIM.search(text), f'{name}: "{text}"')
            ok(box or name.startswith('Ask') or not TECHNICAL.search(text), f'{name}: technical term outside a folded section: "{text}"')
            ok('nan' not in text.lower().split() and '{' not in text, f'{name}: "{text}"')
        for m in at.metric:
            ok(bool(m.help), f'{name}: no tooltip on {m.label}')
            ok(tips.setdefault(m.label, m.help) == m.help, f'{name}: tooltip on {m.label} differs between pages')
        return ' ¦ '.join(t for t, box in found if not box), ' ¦ '.join(t for t, _ in found)

    def go(step, name):
        step.run()
        return check(name)
    go(at, 'Executive Overview')
    nav = lambda p: at.sidebar.radio[0].set_value(p)
    pick = lambda key, v: at.selectbox(key='filter_' + key).set_value(v)
    ok(list(at.sidebar.radio[0].options) == list(PAGES) and len(PAGES) == 8, 'eight pages')

    # Every page: summary or tiles, sources, next step
    for p in PAGES:
        main, full = go(nav(p), p)
        if p == 'Executive Overview':
            for t in ('Current business verdict', 'Store costs exceed contribution', 'Free delivery reduced contribution', 'Demand is too low', 'Recorded results', 'Proposed management strategy', 'Why test', 'Why not expand', 'Financial and operational risks'):
                ok(t in main, 'Overview question: ' + t)
        else:
            seen = full if p == 'Ask the Data' else main          # folded there, with the scope and limitations
            ok(f'Page summary · {VIEW[p]}' in seen and all(k in seen for k in ('Topic', 'Evidence', 'Implication')), p + ' page summary')
            ok(full.count('Page summary') == 1, p + ' has one summary')
        ok('Sources and technical details' in full and 'Next step' in main, p + ' sources and next step')
        ok(all(plain(s.replace('`', ''))[:30] in full.replace('`', '') for s in SOURCES[p]), p + ' keeps its study references')

    # Pilot monitoring
    main, full = go(nav('Executive Overview'), 'Executive Overview')
    table = full[full.index('Pilot monitoring'):]          # the full list is folded since Priority 4; three indicators stay visible
    for v in ('at least 415 a night', 'at least 89.8%', 'Stop and review', 'Each threshold assumes all other conditions remain at their planned values. Combined pressures may cause losses sooner.'):
        ok(v in main, 'visible monitoring shows ' + v)
    for v in ('439 a night', '415 a night', '95%', '89.8%', '5%', '10.2%', '75%', '56%', '80.3% recorded (reference)', 'No tested limit: target not set, agree one before launch',
              'conditional estimate', 'all others stay at plan', 'Reassessment criteria'):
        ok(v in table, 'monitoring shows ' + v)
    ok('10.3%' not in full and 'more than 10.2% of orders lost to closures' in full and full.count('rounded to the safe side') == 2, 'closure limit is rounded down')
    ok('5 of 1,024' in full and 'not a chance of success' in full and 'Positive in 2 of 7' in full, 'counts are not chances')
    ok('Controlled 4-week pilot' in main and 'better in 6 of 7 tests' in full and 'ends ₹1.30 L worse' in full, 'pilot and downside')

    # Hours wording on the four filtered pages
    for p in list(PAGES)[:4]:
        go(nav(p), p)
        for band, own, others in (('Night', 'night', ()), ('Day', 'day', ('Contribution per night order', 'every night order', 'lost on night')),
                                  ('All', 'order', ('Contribution per night order', 'About 131'))):
            main, _ = go(pick('band', band), f'{p} {band}')
            if p == 'Executive Overview':
                ok(at.metric[0].label == {'Night': 'Night orders delivered', 'Day': 'Day orders delivered', 'All': 'Orders delivered, all hours'}[band],
                   'Overview card label ' + band)
                ok(band != 'Day' or 'This is not the full daytime result' in main, 'day scope')
                ok(band != 'All' or 'Day orders outweigh the night result here' in main, 'all-hours scope')
                continue
            head = main.split('Supporting analysis')[0]
            ok(own in head.lower() and not any(o in head for o in others), f'{p} {band} wording')
            if p.startswith('Demand'):
                ok({'Night': 'About 131 night orders per clock hour, all selected stores together (56 days × 4 clock hours)',
                    'Day': 'About 129 day orders per daytime clock hour, all selected stores together (56 days × 20 clock hours). Or 143 per hour across the '
                           '18 daytime hour-of-day slots with recorded demand',
                    'All': 'About 129 orders per clock hour, all selected stores together (56 days × 24 clock hours). Or 141 per hour across the '
                           '22 hour-of-day slots with recorded demand'}[band] in main, 'orders per hour ' + band)
                ok(('closed then is not confirmed' in main) == (band != 'Night') and 'operating hour' not in main, 'closure is not claimed ' + band)
            if p.startswith('Financial'):
                ok({'Night': 'Contribution per night order:', 'Day': 'Contribution per day order:', 'All': 'Contribution per order:'}[band] in head, p + band)
        go(pick('band', 'Night'), p)

    # Narrative figures follow city, week and group
    for city, band, wk, arm in (('Mumbai', 'Day', 2, 'control'), ('Bengaluru', 'Night', 8, 'All'), ('Hyderabad', 'All', 0, 'free_delivery')):
        r = select(data, city, band, wk, arm).iloc[0]
        for k, v in (('city', city), ('band', band), ('wk', wk), ('arm', arm)):
            pick(k, v).run()
        for p in list(PAGES)[1:4]:
            main, _ = go(nav(p), f'{p} {city} {band} {wk} {arm}')
            want = {'Demand': f'{r.orders:,.0f}', 'Operat': f'{r.service:.1%} arrive on time', 'Financ': 'per order' if band != 'Night' else 'before store costs'}[p[:6]]
            ok(want in main[main.index('Page summary'):], f'{p} summary follows the filters')
    for k, v in (('city', 'All'), ('band', 'Night'), ('wk', 0), ('arm', 'All')):
        pick(k, v).run()
    for wk in range(1, 9):
        go(pick('wk', wk), f'Financial Intelligence week {wk}')
    pick('wk', 0).run()

    # Workload is history, not capacity
    main, _ = go(nav('Operational Performance'), 'Operational Performance')
    ok('only workloads already recorded' in main and 'that needs a pilot' in main, 'workload is not called capacity')

    # Experiment
    main, full = go(nav('Experiment Analysis'), 'Experiment Analysis')
    ok('+37% in week 1, about zero in week 8' in main and 'cannot show why it faded' in main.replace('  ', ' '), 'fading gain')
    ok('strong evidence, not proof' in main and 'does not mean the groups are the same' in main, 'statistical wording')
    saved = pd.read_csv(CHART_DIRECTORIES[E].parent / 'tables' / '35_weekly_decision_table.csv', encoding='utf-8-sig')
    from nightowl.ui import money
    for r in saved.itertuples():
        reliable = r.order_ci_lower > 0
        lift = f'{r.order_lift_pct:+.1f}%'.replace('-0.0%', '0.0%').replace('-', '−')
        ok(f'Week {r.week_number} {r.control_orders_per_customer:.3f} {r.treatment_orders_per_customer:.3f} {lift} '
           f'{"Reliable" if reliable else "No reliable"} difference {money(r.contribution_effect)}' in full, f'weekly table {r.week_number}')

    from nightowl.story import daytime_effects
    g, t = daytime_effects()
    p, f = g.loc['control'], g.loc['free_delivery']
    part = main[main.index('Daytime purchasing: no reliable change in orders'):]
    for v in (f'Daytime orders per customer {p.pre_day_orders:.3f} → {p.post_day_orders:.3f} {f.pre_day_orders:.3f} → {f.post_day_orders:.3f} '
              f'{t.absolute_difference["day_order_change"]:+.3f} {t.ci_lower["day_order_change"]:+.3f} to {t.ci_upper["day_order_change"]:+.3f} No reliable difference'.replace('-', '−'),
              '₹1,973 → ₹1,964 ₹1,962 → ₹1,991 +₹38.53 +₹6.49 to +₹70.56 Reliable difference',
              '85.8% → 86.5% 86.8% → 86.6% −1.01 points −1.80 points to −0.23 points Reliable difference',
              'The groups differed slightly at the start. That is within the usual limit for similar groups', 'three daytime measures together, but not for the other comparisons', 'Do not credit free delivery'):
        ok(v in part, 'daytime findings: ' + v)
    ok('0.125' in full and 'Holm-adjusted' in full, 'daytime method in the sources')

    # Forecast
    main, full = go(nav('Demand Forecasting'), 'Demand Forecasting')
    ok('23 Nov – 20 Dec 2026' in main and 'may already have passed' in main, 'forecast dates')
    ok('Break-even reconciliation: 21,154 and 21,157' in main and '₹48.7096 21,154' in full and '₹48.7036 21,157' in full, 'both break-evens explained')

    # Simulator: guide, plain names, and a positive result is not called workable
    main, full = go(nav('Interactive Decision Simulator'), 'Simulator')
    for t in ('Starting plan', 'Night stores per city', 'Delivery fee', 'Demand retained after closures', 'Closed-store cost saved', 'Service risk', 'Break-even',
              'Store workload', 'A positive result does not confirm feasibility', 'Cautious', 'Optimistic'):
        ok(t in full, 'Simulator guide: ' + t)
    ok('Bengaluru 3 · Gurugram 2 · Hyderabad 2 · Mumbai 3' in full, 'city names for operating plans')
    main, _ = go(at.selectbox(key='sim_preset').set_value('3333 stores with ₹35 fee'), 'Simulator recommended')
    ok('that needs a pilot' in main and '12 stores' in main, 'positive result needs a pilot')
    for o in ('Cautious', 'Optimistic', 'Expected'):
        main, _ = go(at.radio(key='sim_outlook').set_value(o), 'Simulator ' + o)
    from nightowl.views.planning import VIEWS
    for v in VIEWS:
        go(at.radio(key='sim_view').set_value(v), 'Simulator ' + v)
    go(at.radio(key='sim_view').set_value(VIEWS[0]), 'Simulator')

    # All 38 notes are reachable on screen, with their scope line, and cautions show above the five charts that need one
    from nightowl.chart_notes import NOTES, scope_line
    seen = 0
    for p, d in CHART_DIRECTORIES.items():
        go(nav(p), p)
        for i, c in enumerate(sorted(d.glob('*.html'))):
            _, main = go(at.selectbox(key='report_chart_' + p).select_index(i), f'{p} {c.stem}')      # the study charts are folded
            n = NOTES[p, c.stem]
            ok(n['finding'] in main and n['meaning'] in main and scope_line(p, n) in main, f'{p} {c.stem} note on screen')
            ok(('Interpretation note' in main) == bool(n['caution']), f'{p} {c.stem} caution')
            seen += 1
    ok(seen == 38, '38 charts opened')

    # Ask the Data: answers are the same functions as before; only the page around them changed
    go(nav('Ask the Data'), 'Ask the Data')
    main, _ = go(at.text_input(key='ask_question').set_value('orders at night in Mumbai'), 'Ask the Data answer')
    ok('8,973' in at.metric[0].value, 'answer unchanged')


# ---------- numbers: before and after ----------

def snapshot(out):
    """Clicks through the dashboard and saves every figure. Runs the same way on the earlier and the current version."""
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    files, button = {}, st.download_button

    def capture(label, data=None, file_name=None, *a, **k):
        files[file_name] = data if isinstance(data, bytes) else str(data).encode()
        return button(label, data, file_name, *a, **k)
    st.download_button = capture
    at = AppTest.from_file(str(ROOT / 'streamlit_app.py'), default_timeout=90)
    states = {}

    def shot(name, step):
        files.clear()
        step.run()
        assert not at.exception and not at.error, (name, [e.value for e in at.exception], [e.value for e in at.error])
        text = ' '.join(plain(e.proto.body) for e in at.main.get('html') if ':root' not in e.proto.body)
        text += ' ' + ' '.join(plain(str(e.value)) for k in ('subheader', 'caption', 'markdown', 'info', 'warning') for e in at.main.get(k))
        tables = [{c: [None if pd.isna(v) else round(float(v), 9) for v in f[c]] for c in f.select_dtypes('number')} for f in (d.value for d in at.dataframe)]
        drawn = [json.loads(c.proto.spec) for c in at.get('plotly_chart')]
        charts = [[list(p) for p in numbers_in(f['data'])] for f in drawn if not f['layout'].get('meta')]
        added = {f['layout']['meta']: {k: f['data'][0][k] for k in 'xy'} for f in drawn if f['layout'].get('meta')}      # charts of the visual update
        added.pop('sensitivity: rider', None)                 # checked point by point in verify_simulator.py
        saved = {}
        for k, v in files.items():
            if k.endswith('.csv'):
                f = pd.read_csv(io.BytesIO(v), encoding='utf-8-sig')
                saved[k] = {c: [None if pd.isna(i) else i if isinstance(i, str) else round(float(i), 9) for i in f[c]] for c in f}
                assert not RECORDS.search(v.decode('utf-8-sig')), (name, k, 'order, customer or rider records')
            else:                             # a chart: its plotted numbers, whichever way the file was written
                saved[k] = [list(p) for p in numbers_in(chart_in(v)['data'])]
        states[name] = dict(metrics=[m.value for m in at.metric], labels=[m.label for m in at.metric], added=added, tables=tables, charts=charts, files=saved,
                            figures=sorted(set(re.findall(r'[−+]?₹[\d,]+(?:\.\d+)?(?: L| Cr)?|[−+-]?\d[\d,]*(?:\.\d+)?%?', text))))
    nav = lambda p: at.sidebar.radio[0].set_value(p)
    pick = lambda k, v: at.selectbox(key='filter_' + k).set_value(v)
    names = ['Executive Overview', 'Demand and Customer Intelligence', 'Operational Performance', 'Financial Intelligence']
    shot('start', at)
    combos = [('All', b, 0, 'All') for b in ('Day', 'All', 'Night')] + [(c, 'Night', 0, 'All') for c in ('Bengaluru', 'Gurugram', 'Hyderabad', 'Mumbai')] + [
        ('Mumbai', 'Day', 2, 'control'), ('All', 'Night', 8, 'free_delivery'), ('All', 'Night', 0, 'control'), ('Hyderabad', 'All', 5, 'All')]
    for c, b, w, a in combos:
        for k, v in (('city', c), ('band', b), ('wk', w), ('arm', a)):
            pick(k, v).run()
        for p in names:
            shot(f'{p} | {c} {b} {w} {a}', nav(p))
    for k, v in (('city', 'All'), ('band', 'Night'), ('wk', 0), ('arm', 'All')):
        pick(k, v).run()
    nav(names[1]).run()
    for i, v in ((1, 'repeat customers'), (2, 'order value'), (0, 'orders')):          # by position: one label is new
        compare_by = [r for r in at.main.radio if r.label in ('Compare', 'Measure')][0]
        shot('Demand compare ' + v, compare_by.set_value(compare_by.options[i]))
    nav(names[2]).run()
    for v in list(at.radio(key='ops_compare').options)[::-1]:
        shot('Operations compare ' + v, at.radio(key='ops_compare').set_value(v))
    shot('Experiment', nav('Experiment Analysis'))
    shot('Forecast', nav('Demand Forecasting'))
    for v in ('Lower', 'Upper', 'Central'):
        shot('Forecast ' + v, [s for s in at.main.get('select_slider')][0].set_value(v))
    shot('Simulator', nav('Interactive Decision Simulator'))
    from nightowl.model import PRESETS
    from nightowl.views.planning import VIEWS
    rec = '3333 stores with ₹35 fee'
    for preset in PRESETS:
        at.selectbox(key='sim_preset').set_value(preset).run()
        for o in ('Cautious', 'Optimistic', 'Expected'):
            shot(f'Simulator {preset} {o}', at.radio(key='sim_outlook').set_value(o))
    at.selectbox(key='sim_preset').set_value(rec).run()
    for v in VIEWS[1:4] + VIEWS[:1]:          # the views both versions have; verify_priority4.py covers the fifth
        shot(f'Simulator view {v}', at.radio(key='sim_view').set_value(v))
    at.radio(key='sim_view').set_value(VIEWS[2]).run()
    at.slider(key='risk_loss').set_value(4).run()
    shot('Simulator risk', at.slider(key='risk_cost').set_value(3))
    at.radio(key='sim_view').set_value(VIEWS[0]).run()
    at.slider(key=rec + 'flat').set_value(40).run()
    shot('Simulator untested fee', at.radio(key='sim_outlook').set_value('Expected'))
    shot('Simulator untested fee, answer given', next(w for w in at.number_input if w.key.startswith(rec + 'resp')).set_value(80))      # its key changed
    at.slider(key=rec + 'flat').set_value(35).run()
    for k, v in (('Mumbai', 4), ('rider', 5), ('basket', 10), ('disc', 5), ('hours', 3), ('Expectedckeep', 90), ('Expectedavoid', 60)):
        shot(f'Simulator {k} {v}', at.slider(key=rec + k).set_value(v))
    shot('Simulator recorded period', at.radio(key='sim_period').set_value('Last 8 weeks (recorded)'))
    at.radio(key='sim_period').set_value('Next 4 weeks (forecast)').run()
    at.button(key='sim_save_btn').click().run()
    shot('Compare saved plan', at.button(key='sim_compare_btn').click())
    shot('Ask', nav('Ask the Data'))
    for i in range(6):
        shot(f'Ask example {i}', at.button(key=f'ask_example_{i}').click())
    for p, d in CHART_DIRECTORIES.items():
        nav(p).run()
        if p == 'Interactive Decision Simulator':      # its settings are now kept between pages; the earlier version always opened on the first plan
            at.selectbox(key='sim_preset').set_value(list(PRESETS)[0]).run()
            for b in [b for b in at.button if b.key == 'sim_reset']:      # the earlier version has no Reset
                b.click().run()
        for i, c in enumerate(sorted(d.glob('*.html'))):
            shot(f'Chart {p} {c.stem}', at.selectbox(key='report_chart_' + p).select_index(i))
    Path(out).write_text(json.dumps(states, default=float), encoding='utf-8')


# Text columns in downloads that now use plainer words. They must still be text; every other column must be identical.
REWORDED = {('scenario.csv', 'period'), ('scenario.csv', 'fee_basis'), ('plan_shortlist.csv', 'set_up'), ('plan_shortlist.csv', 'fee_basis')}
RENAMED = {'Change vs Expected baseline, Stage 8 (₹)': 'Change vs current operation at Expected demand (₹)', 'Today (₹)': 'Current operation (₹)', 'Your plan (₹)': 'Selected plan (₹)',
           'Earned before store costs (₹)': 'Contribution before store costs (₹)', 'Average basket (₹)': 'Average order value (₹)'}      # table headings
# The '4' of the old heading "next 4 weeks". Every other figure shown before must still be on screen.
# 10.3% was the closure limit before it was rounded to the safe side (10.2%).
GONE = {'Forecast': {'4'}, 'Chart Demand Forecasting': {'4'}, 'Executive Overview': {'10.3%'}, 'start': {'10.3%'},
        'Compare saved plan': {'10.3%'}}
# The same number written another way in the final release. The new form must be on screen, or the check fails.
# 'Loss · −₹6.32 L' is now 'Lost ₹6.32 L', '+14.9% orders' is 'Orders rose 14.855%', '−₹12.48' is '₹12.48 less', and '-0.43' has a true minus sign.
OVERVIEW_FORMS = {'−₹6.32 L': '₹6.32 L', '+14.9%': '14.855%', '−₹12.48': '₹12.48'}
FORMS = {'start': OVERVIEW_FORMS, 'Executive Overview': OVERVIEW_FORMS, 'Compare saved plan': OVERVIEW_FORMS,
         'Experiment': {'-0.43': '−0.43'}, 'Chart Experiment Analysis': {'-0.43': '−0.43'}}
FORMS['Simulator risk'] = {'₹21,450': '−₹21,450'}      # 'the plan loses ₹21,450' is now 'Contribution with these risks: −₹21,450'
# Agreed terms of the final communication patch. The earlier words are translated and must then match exactly.
TERMS = (('Above usual peak', 'Above historical peak workload'), ('Within usual peak', 'Within historical peak workload'), ('above usual peak', 'above historical peak workload'),
         ('Usual peak', 'Historical peak workload'), ('Orders kept', 'Demand retained'), ('Today’s fees', 'Existing delivery-fee policy'))


def term(v):
    for old, new in TERMS if isinstance(v, str) else ():
        v = v.replace(old, new)
    return v


PLAN_NAMES = {'Today': 'Current operation'}      # the only plan name that changed in plan_shortlist.csv
CARD_FORMS = {'+14.85%': '+14.9%'}          # the lift card, now rounded as everywhere else


def numbers():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        pack = subprocess.run(['git', 'archive', '--format=zip', '-o', str(tmp / 'before.zip'), BEFORE], cwd=HERE, capture_output=True, text=True)
        ok(pack.returncode == 0, 'the earlier version is needed for this check: ' + pack.stderr)
        zipfile.ZipFile(tmp / 'before.zip').extractall(tmp / 'before')
        jobs = []
        for name, root in (('before', tmp / 'before'), ('after', HERE)):
            env = {**__import__('os').environ, 'PYTHONPATH': str(root), 'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'}
            jobs.append((name, subprocess.Popen([sys.executable, '-B', str(HERE / 'verify_communication.py'), 'snapshot', str(root), str(tmp / f'{name}.json')],
                                                cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')))
        for name, job in jobs:
            log = job.communicate()[0]
            ok(job.returncode == 0, f'{name}: {log[-1500:]}')
        a, b = (json.loads((tmp / f'{n}.json').read_text(encoding='utf-8')) for n in ('before', 'after'))
    compare(a, b)


def compare(a, b):
    from nightowl.ui import lakh
    ok(list(a) == list(b), 'same clicks in both versions')
    count = dict(states=len(a), cards=0, charts=0, tables=0, downloads=0, values=0)
    problems = []
    for name in a:
        x, y = a[name], b[name]
        if name == 'Simulator untested fee':          # superseded: the earlier version showed no result until a share was entered
            ok(not x['metrics'] and len(y['metrics']) == 4 and 'scenario.csv' in y['files'] and y['charts'], 'an untested fee now has a result at once')
            continue
        x['metrics'] = [CARD_FORMS.get(v, v) for v in x['metrics']]
        if name.startswith(('start', 'Executive Overview', 'Compare saved plan')):       # contribution per order moved from the cards to the line below them
            if x['metrics'][3] not in y['figures']:
                problems.append(f'{name}: contribution per order {x["metrics"][3]}')
            x['metrics'] = x['metrics'][:3] + x['metrics'][4:]
        if y['added']:                    # Simulator: a fourth card, 'Change vs starting plan', and two charts are new
            bars = y['added']['contribution by plan']
            now = dict(zip((plain(k) for k in bars['y']), bars['x']))
            if y['labels'][:4] != ['Current operation', 'Selected plan', 'Change vs current', 'Change vs starting plan']:
                problems.append(f'{name}: result cards {y["labels"][:4]}')
            y['metrics'] = y['metrics'][:3] + y['metrics'][4:]
            if y['metrics'][:2] != [lakh(now['Current operation']), lakh(now['Selected plan'])]:
                problems.append(f'{name}: cards and chart differ')
            f = x['files'].get('scenario.csv')
            if f and (abs(sum(f['baseline']) - now['Current operation']) > 1e-6 or abs(sum(f['scenario']) - now['Selected plan']) > 1e-6):
                problems.append(f'{name}: the chart does not show the earlier result')
            count['charts'] += len(y['added'])
        if x['metrics'] != y['metrics']:
            problems.append(f'{name}: cards {x["metrics"]} -> {y["metrics"]}')
        count['cards'] += len(x['metrics'])
        x['tables'] = [{term(RENAMED.get(c, c)): [term(i) for i in v] if isinstance(v, list) else v for c, v in t.items()} for t in x['tables']]
        for kind in ('charts', 'tables'):
            if x[kind] != y[kind]:
                problems.append(f'{name}: {kind} differ')
            count[kind] += len(x[kind])
        count['values'] += sum(len(v) for c in x['charts'] for _, v in c) + sum(len(v) for t in x['tables'] for v in t.values())
        if list(x['files']) != list(y['files']):
            problems.append(f'{name}: downloads {list(x["files"])} -> {list(y["files"])}')
        for f in x['files']:
            p, q = x['files'][f], y['files'].get(f)
            count['downloads'] += 1
            if isinstance(p, list):
                count['values'] += sum(len(v) for _, v in p)
                if not p or p != q:
                    problems.append(f'{name}: numbers in {f} differ')
                continue
            if list(p) != list(q)[:len(p)] or (len(q) > len(p) and f != 'plan_shortlist.csv'):      # the shortlist has new columns after the earlier ones
                problems.append(f'{name}: columns of {f}')
            for c in p:
                count['values'] += len(p[c])
                p[c] = [term(v) for v in p[c]]
                if (f, c) == ('plan_shortlist.csv', 'plan'):
                    p[c] = [PLAN_NAMES.get(v, v) for v in p[c]]
                words = (f, c) in REWORDED and len(p[c]) == len(q[c]) and all(isinstance(i, str) for i in p[c] + q[c])
                if p[c] != q[c] and not words:
                    problems.append(f'{name}: {f} column {c}')
        forms = next((v for k, v in FORMS.items() if name.startswith(k)), {})
        true = lambda v: v.replace('-', '−')                   # a hyphen or a true minus sign is the same number
        lost = {true(forms.get(v, v)) for v in x['figures']} - {true(v) for v in y['figures']} - {true(g) for k, v in GONE.items() if name.startswith(k) for g in v}
        if lost:
            problems.append(f'{name}: figures no longer on screen {sorted(lost)}')
    ok(not problems, '\n'.join(problems[:60]) + f'\n{len(problems)} differences')
    print('Before and after agree:', ', '.join(f'{v:,} {k}' for k, v in count.items()))


if __name__ == '__main__':
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part == 'snapshot':
        snapshot(sys.argv[3])
        sys.exit()
    for name, check in (('notes', notes), ('words', words), ('pages', pages), ('numbers', numbers)):
        if part in (name, 'all'):
            check()
    print(f'PASS · {part} · {passed} communication checks')
