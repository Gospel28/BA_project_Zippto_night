import streamlit as st
from nightowl.data import read,OUT
from nightowl.metrics import calculate,select,drill
from nightowl.filters import filters
from nightowl.ui import headline,download
from nightowl.views import overview,demand,operations,finance,experiment,forecast,simulator
from nightowl.views import ask
from nightowl.report_charts import render_report_charts
st.set_page_config(page_title='Zippto · Night Owl',layout='wide')
@st.cache_data(show_spinner=False)
def load(version):
    return calculate(read())

pages={'Executive Overview':overview,'Demand and Customer Intelligence':demand,
       'Operational Performance':operations,'Financial Intelligence':finance,
       'Experiment Analysis':experiment,'Demand Forecasting':forecast,
       'Interactive Decision Simulator':simulator,'Ask the Data':ask}
st.sidebar.title('Night Owl')
title=st.sidebar.radio('Workspace',list(pages))
page=pages[title]
if not OUT.exists():
    st.error('Build the local summary with uv run python -m nightowl.build')
    st.stop()
df=load(OUT.stat().st_mtime_ns)
if page in (forecast,experiment,simulator,ask):
    headline(title,{forecast:'FORECAST',experiment:'EXPERIMENT',simulator:'SCENARIO',ask:'QUESTION   /   OBSERVED'}[page])
    page.render(df)
else:
    f=filters(df)
    headline(title,'OBSERVED   /   28 SEP – 22 NOV 2026')
    st.caption(f"{df.source.iloc[0]} · {f['city']} · {f['band']} · Week {f['wk'] or 'All'} · {f['arm']}")
    row=select(df,**f)
    if row.empty:
        st.info('No matching deliveries. Broaden the selection.')
        st.stop()
    choices=[k for k,v in f.items() if v in ('All',0)]
    key=st.sidebar.selectbox('Break down by',choices,format_func={'city':'City','wk':'Week','arm':'Experiment group','band':'Hour band'}.get) if choices else None
    detail=drill(df,f,key) if key else row
    if not key:
        key='city'
        st.caption('Single selection · select All in a filter to compare categories.')
    page.render(row.iloc[0],detail,key)
    with st.expander('Selection details and definitions'):
        st.write('Repeat buyers placed at least two deliveries within this selection. On time includes equality with the promised minutes. Night store costs include zero-order nights and are allocated to groups by city-week night order share.')
        st.dataframe(detail.round(4),hide_index=True)
    download(row,'night_owl_summary')
render_report_charts(title)