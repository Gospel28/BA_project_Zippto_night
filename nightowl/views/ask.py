import streamlit as st
from ..ask import METRICS, answer, fmt, name
from ..charts import bars
from ..ui import cards, download
from ..explain import ASK_LIMITS

EXAMPLES = ['Which city has the lowest contribution per order?',
            'Average order value: Mumbai vs Hyderabad',
            'Night orders by week in Bengaluru',
            'On-time rate free delivery vs paid delivery',
            'What share of orders come at night?',
            'Rider cost per order day vs night']
HELP = ('Ask about orders, sales, basket value, revenue, delivery fees, discounts, rider, packaging or '
        'store costs, contribution, on-time and late deliveries, and repeat customers. Narrow by city, night or day, '
        'week 1–8, or free vs paid delivery. Or ask by city, by week, or for a ranking.')


def _use(question):
    st.session_state['ask_question'] = question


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


def render(df):
    question = st.text_input('Ask a question', key='ask_question', placeholder=EXAMPLES[0],
                             help='Type in plain English, or click an example below.')
    st.caption('Try an example')
    cols = st.columns(3)
    for i, example in enumerate(EXAMPLES):
        cols[i % 3].button(example, key=f'ask_example_{i}', on_click=_use, args=(example,), width='stretch')
    with st.expander('Limitations'):
        st.markdown('\n'.join('- ' + x for x in ASK_LIMITS))
    if not question.strip():
        st.info(HELP)
        return
    a = answer(df, question)
    if not a.ok:
        st.warning(a.headline)
        st.caption(HELP)
        return
    st.subheader(a.headline)
    st.caption(a.scope)
    with st.expander('How the question was read', expanded=False):
        st.dataframe([{'Part': k, 'Reading': v} for k, v in a.reading.items()], hide_index=True)
    if a.key is None:
        r = a.table.iloc[0]
        cards([(METRICS[m][0], fmt(m, r[m])) for m in a.metrics])
    else:
        labels = {METRICS[m][0]: m for m in a.metrics}
        shown = st.radio('Chart', list(labels), horizontal=True, key='ask_chart') if len(labels) > 1 else next(iter(labels))
        m = labels[shown]
        pct = METRICS[m][1] == 'pct'
        chart = a.table.assign(_y=a.table[m] * (100 if pct else 1))
        if a.key != 'wk':
            chart[a.key] = [name(a.key, v) for v in chart[a.key]]
        bars(chart, a.key, '_y', shown + (' (%)' if pct else ''))
    for note in a.notes:
        st.caption('• ' + note)
    st.dataframe(_display(a.table, a.key), hide_index=True)
    download(a.table, 'ask_the_data')
