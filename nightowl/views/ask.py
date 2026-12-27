"""Ask the Data page. Presentation only: nightowl/assistant.py reads the question and works out the answer.

The conversation lives in st.session_state, so each visitor has their own. It holds the last few questions and what was understood.
Nothing about it is cached or written anywhere, and a question that was refused for privacy is not kept.
"""
import html

import plotly.graph_objects as go
import streamlit as st

from .. import theme as T
from ..ask import METRICS, fmt, name
from ..assistant import ASSUMED, EXAMPLES, EXPERIMENT, FORECAST, OBSERVED, SIMULATED, Lab, new_context, respond
from ..charts import bars, show, waterfall
from ..explain import ASK_LIMITS
from ..story import page_summary
from ..ui import cards, download, money, note, summary, table
from .decision import everything

KEYED = ['Which city has the lowest contribution per order?', 'Average order value: Mumbai vs Hyderabad', 'Night orders by week in Bengaluru',
         'On-time rate free delivery vs paid delivery', 'What share of orders come at night?', 'Rider cost per order day vs night']
HELP = ('Ask in plain English, or pick an example. I look up recorded results and run the dashboard’s own calculations for the experiment, '
        'the forecast and what-ifs. Narrow by city, night or day, week 1–8, or free vs paid delivery. I follow fixed rules and am not an AI chatbot: if I do not understand something, I ask.')
COLORS = {OBSERVED: (T.NAVY, '#E8EDF5'), EXPERIMENT: (T.GREEN, '#EAF6EF'), FORECAST: (T.TEAL, T.TEAL_SOFT), SIMULATED: (T.VIOLET, '#EEEBFB'), ASSUMED: (T.AMBER, '#FBF1E2')}
SHOW = {'text': str, 'int': lambda v: f'{v:,.0f}'.replace('-', '−'), 'count': lambda v: '—' if v is None or v != v else f'{v:,.0f}', 'one': lambda v: f'{v:,.1f}', 'three': lambda v: f'{v:,.3f}',
        'money0': lambda v: money(v, 0), 'money2': money, 'signed': lambda v: ('+' if v > 0 else '') + money(v, 0), 'signed0': lambda v: ('+' if v > 0 else '') + money(v, 0 if v == int(v) else 2),
        'signed2': lambda v: ('+' if v > 0 else '') + money(v), 'pct0': lambda v: f'{v:.0%}', 'pct1': lambda v: f'{v:.1%}',
        'pct1s': lambda v: '0.0%' if abs(v) < .0005 else f'{v:+.1%}'.replace('-', '−')}
TURNS = 6
QUICK = ['Why are night operations losing money?', 'Did free delivery pay for itself?', 'What happens if rider costs increase by ₹5?', 'Should management expand night operations?']
MAX_POINTS, MAX_ROWS = 3, 6          # shown directly; the rest is folded


def _use(question):
    st.session_state['ask_question'] = question


def _reset():
    st.session_state['ask_question'] = ''
    st.session_state.pop('ask_talk', None)


def _talk():
    return st.session_state.setdefault('ask_talk', {'context': new_context(), 'asked': None, 'reply': None, 'turns': []})


def _display(table, key):
    out = table.copy()
    for k in ('band', 'arm', 'wk'):
        out[k] = [name(k, v) for v in out[k]]
    out['city'] = [name('city', v) for v in out['city']]
    cols = {}
    for m in [c for c in table.columns if c in METRICS]:
        label, kind, _ = METRICS[m]
        if kind == 'pct':
            out[m] = 100 * out[m]
            label += ' (%)'
        cols[m] = label
    out = out.rename(columns={**cols, 'city': 'City', 'band': 'Hour band', 'wk': 'Week', 'arm': 'Experiment group'})
    return out.round(2)


def _examples(df):
    with st.expander('All example questions, scope and limitations'), st.container(key='no_ask_examples'):
        st.info(HELP)
        other = len(KEYED)
        for tab, (_, questions) in zip(st.tabs(list(EXAMPLES)), EXAMPLES.items()):
            with tab:
                for col, q in zip(st.columns(len(questions)), questions):
                    if q in KEYED:
                        i = KEYED.index(q)
                    else:
                        i, other = other, other + 1
                    col.button(q, key=f'ask_example_{i}', on_click=_use, args=(q,), width='stretch')
        st.caption('Scope and limitations')
        st.markdown('\n'.join('- ' + x for x in ASK_LIMITS))
        summary(*page_summary('Ask the Data', df))


def _buttons(items, key):
    """items: (text on the button, question it asks)."""
    box = st.container(key='no_' + key)
    for i, (col, (text, question)) in enumerate(zip(box.columns(len(items)), items)):
        col.button(text, key=f'{key}_{i}', on_click=_use, args=(question,), width='stretch')


def _assumed(r):
    """Always visible: what the question left open and how it was filled in, and what came from the question before."""
    open_ = [str(v) for v in r.reading.values() if 'not stated' in str(v).lower()] if r.reading and r.lookup is None else []      # recorded results say this in their own note
    parts = [f'<b>Assumed</b>{html.escape(" · ".join(open_))}'] if open_ else []
    if r.kept:
        parts.append(f'<b>Kept from your last question</b>{html.escape(", ".join(r.kept))}')
    if parts:
        st.html('<div class="no-read">' + ''.join(f'<div>{p}</div>' for p in parts) + '</div>')


def _labels(r):
    if r.labels:
        st.html('<div class="no-labels">' + ''.join(f'<span class="no-badge" style="color:{COLORS[x][0]};background:{COLORS[x][1]}"><i style="background:{COLORS[x][0]}"></i>{x.capitalize()}</span>' for x in r.labels) + '</div>')


def _cards(a):
    r = a.table.iloc[0]
    cards([(METRICS[m][0], fmt(m, r[m])) for m in a.metrics])


def _in_headline(a, headline):
    """One figure that the headline already gives: its card would only repeat it."""
    return a.key is None and len(a.metrics) == 1 and fmt(a.metrics[0], a.table.iloc[0][a.metrics[0]]) in headline


def _lookup(a, headline):
    """Cards or a chart of a recorded result. The table is folded."""
    if a.key is None:
        if not _in_headline(a, headline):
            _cards(a)
    else:
        labels = {METRICS[m][0]: m for m in a.metrics}
        shown = st.radio('Chart', list(labels), horizontal=True, key='ask_chart') if len(labels) > 1 else next(iter(labels))
        m = labels[shown]
        pct = METRICS[m][1] == 'pct'
        chart = a.table.assign(_y=a.table[m] * (100 if pct else 1))
        x = a.key
        if a.query.second:                                 # city and week together: one bar for each pair
            chart['pair'] = [f'{name(a.key, u)[:3]} W{w}' for u, w in zip(chart[a.key], chart.wk)]
            x = 'pair'
        elif a.key != 'wk':
            chart[a.key] = [name(a.key, v) for v in chart[a.key]]
        bars(chart, x, '_y', shown + (' (%)' if pct else ' (minutes)' if METRICS[m][1] == 'min' else ''))
    for text in a.notes:
        st.caption('• ' + text)


def _chart(r):
    """The chart of any other answer, drawn from the same table that is shown and downloaded."""
    c = r.chart
    if c['kind'] == 'waterfall':
        waterfall(c['row'])
        return
    d, scale = r.table, c.get('scale', 1)
    kind = next((k for col, _, k in r.columns if col == c['y']), 'count')
    base = T.TEAL if 'ontribution' in c['label'] else T.NAVY          # green and red are for money made and lost
    x = [f'{c.get("prefix", "")}{v:g}{c.get("suffix", "")}' if isinstance(v, (int, float)) else str(v) for v in d[c['x']]]
    text = [SHOW[kind](v) for v in d[c['y']]]
    fig = go.Figure(go.Bar(x=x, y=scale * d[c['y']], text=text, textposition='outside', cliponaxis=False, customdata=text, textfont=dict(size=12, color=T.INK),
                           marker=dict(color=[T.RED if v < 0 else base for v in d[c['y']]], cornerradius=4), hovertemplate='<b>%{x}</b><br>%{customdata}<extra></extra>'))
    if c.get('line'):
        at, label = float(d[c['line'][0]].iloc[0]), c['line'][1]
        fig.add_hline(y=at, line=dict(color=T.RED, dash='dash', width=1.6), annotation_text=f'{label}: {at:,.0f}', annotation_position='top left', annotation_font=dict(color=T.RED, size=12))
        fig.update_yaxes(range=[0, 1.15 * max(at, d[c['y']].max())])
    fig.update_xaxes(type='category', tickangle=0 if len(x) <= 5 else None)
    fig.update_yaxes(title_text=c['label'], tickformat=',~r')
    show(fig)


def _table(r):
    cell = lambda v, k: html.escape(SHOW[k](v))
    left = lambda text, k, i: f'<span class="l">{text}</span>' if k == 'text' and i else text
    table([left(html.escape(h), k, i) for i, (_, h, k) in enumerate(r.columns)],
          [[left(cell(row[c], k), k, i) for i, (c, _, k) in enumerate(r.columns)] for row in r.table.to_dict('records')], cls='wrap')


def _points(items):
    if items:
        st.html('<ul class="no-points">' + ''.join(f'<li>{html.escape(x)}</li>' for x in items) + '</ul>')


def _answer(r):
    if r.kind == 'answer':
        st.subheader(r.headline)
    elif r.kind == 'clarify':
        st.info(r.headline)
    else:
        st.warning(r.headline)
    _labels(r)
    if r.lookup is not None:
        st.caption(' · '.join(str(r.reading[k]) for k in ('City', 'Hour band', 'Week', 'Experiment group') if r.reading.get(k)))
    _assumed(r)
    if r.options:
        _buttons(r.options, 'ask_option')
    _points(r.evidence[:MAX_POINTS])
    folded = r.lookup is not None or bool(r.chart) or (r.table is not None and len(r.table) > MAX_ROWS)
    if r.lookup is not None:
        _lookup(r.lookup, r.headline)
    elif r.table is not None:
        if r.chart:
            _chart(r)
        if not folded:
            _table(r)
    if r.meaning:
        note(html.escape(r.meaning), 'What it means')
    if r.limits:
        note(html.escape(' '.join(r.limits)), 'Keep in mind', 'warn')
    if r.table is not None:
        download(r.lookup.table if r.lookup is not None else r.table, r.file)
    if r.follow:
        st.caption('You could ask next')
        _buttons([(q, q) for q in r.follow[:3]], 'ask_follow')
    if r.reading or r.source or folded:
        with st.expander('Underlying figures, source and calculation'):
            _details(r, folded)


def _details(r, folded):
    """The full reading of the question, the figures behind the answer and where they come from."""
    if r.lookup is not None:
        st.dataframe([{'Part': k, 'Reading': v} for k, v in r.reading.items()], hide_index=True)
    elif r.reading:
        st.html(f'<div class="no-read"><b>Read as</b>{html.escape(" · ".join(str(v) for k, v in r.reading.items() if k != "Shown by" or v))}</div>')
    _points(r.evidence[MAX_POINTS:])
    if r.lookup is not None:
        if _in_headline(r.lookup, r.headline):
            _cards(r.lookup)
        st.dataframe(_display(r.lookup.table, r.lookup.key), hide_index=True)
    elif folded:
        _table(r)
    if r.source:
        table(['Part', '<span class="l">Detail</span>'], [[html.escape(k), f'<span class="l">{html.escape(str(v))}</span>'] for k, v in r.source.items()], cls='wrap')


def render(df):
    talk = _talk()
    question = st.text_input('Ask a question', key='ask_question', placeholder='Why are night operations losing money?', max_chars=400,
                             help='Type in plain English. After an answer you can follow up, for example “and in Mumbai?”.')
    if question.strip() and question != talk['asked']:
        reply, talk['context'] = respond(question, talk['context'], Lab(df, everything))
        talk['reply'], talk['asked'] = reply, None if reply.private else question
        if not reply.private:
            talk['turns'] = (talk['turns'] + [(question.strip(), reply.headline)])[-TURNS:]
    if talk['reply'] is None:
        _buttons([(q, q) for q in QUICK], 'ask_quick')
        _examples(df)
        return
    with st.container(key='no_talk', horizontal=True, vertical_alignment='center'):
        st.caption('Type a follow-up in the box above.')
        st.button('New conversation', key='ask_reset', on_click=_reset)
    _answer(talk['reply'])
    earlier = talk['turns'][:-1] if not talk['reply'].private else talk['turns']
    if earlier:
        with st.expander(f'Earlier in this conversation ({len(earlier)})'):
            _points([f'{q} → {a}' for q, a in reversed(earlier)])
    _examples(df)
