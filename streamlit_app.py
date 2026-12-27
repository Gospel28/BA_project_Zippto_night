from contextlib import nullcontext
import streamlit as st
from nightowl.data import read,OUT
from nightowl.metrics import calculate,select,drill
from nightowl.filters import filters
from nightowl.ui import headline,download,brand,glossary,chips,label,next_step,sources,summary
from nightowl.theme import apply
from nightowl.explain import FILTER_HELP
from nightowl.executive import conditions,risks,strategy,verdict
from nightowl.views import overview,demand,operations,finance,experiment,forecast,simulator
from nightowl.views import ask
from nightowl.report_charts import render_report_charts
from nightowl.story import SOURCES,page_summary
from nightowl.browser import close_menu_on_change
st.set_page_config(page_title='Zippto · Night Owl',layout='wide')
apply()
@st.cache_data(show_spinner=False)
def load(version):
    return calculate(read())

pages={'Executive Overview':overview,'Demand and Customer Intelligence':demand,
       'Operational Performance':operations,'Financial Intelligence':finance,
       'Experiment Analysis':experiment,'Demand Forecasting':forecast,
       'Interactive Decision Simulator':simulator,'Ask the Data':ask}
COLUMNS={'city':'City','band':'Hours','wk':'Week','arm':'Experiment group','orders':'Orders','gmv':'GMV (₹)',
         'discounts':'Discounts (₹)','fees':'Delivery fees (₹)','riders':'Rider pay (₹)','ontime':'On-time orders',
         'active':'Active customers','repeaters':'Repeat customers','fixed':'Night store costs (₹)',
         'revenue':'Platform revenue (₹)','packaging':'Packaging (₹)','cm':'Contribution (₹)','aov':'Average order value (₹)',
         'unit':'Contribution per order (₹)','service':'On-time share','repeat_rate':'Repeat-customer share'}
with st.sidebar:
    brand()
title=st.sidebar.radio('Navigation',list(pages),key='nav')
page=pages[title]
close_menu_on_change(title)
if st.session_state.get('_shown')!=title:          # page changed: open it at the top, not where the last page was scrolled
    st.session_state['_shown']=title
    with st.sidebar:
        st.iframe('<script>/*'+title+'*/const d=window.parent.document;'
                        '[d.querySelector("[data-testid=stMain]"),d.querySelector("[data-testid=stAppViewContainer]"),'
                        'd.querySelector("section.main"),d.scrollingElement].forEach(e=>e&&e.scrollTo&&e.scrollTo(0,0));</script>',height=1)
if not OUT.exists():
    st.error('Build the local summary with uv run python -m nightowl.build')
    st.stop()
df=load(OUT.stat().st_mtime_ns)
band,row='Night',None            # hours that the page's wording describes
if page in (forecast,experiment,simulator,ask):
    headline(title,{forecast:'FORECAST',experiment:'EXPERIMENT',simulator:'SCENARIO',ask:'QUESTION'}[page])
    page.render(df)
else:
    f=filters(df)
    band='Night' if page is overview else f['band']       # the Overview's own message is always about the night service
    headline(title,'SUMMARY' if page is overview else 'RECORDED   /   28 SEP – 22 NOV 2026',band)
    row=select(df,**f)
    said=[('City',label('city',f['city'])),('Hours',label('band',f['band'])),('Week',label('wk',f['wk'])),('Group',label('arm',f['arm']))]
    if page is overview:         # only the recorded results follow the filters; the verdict, the strategy and its risks never do
        verdict(df)
        if not row.empty:
            overview.history(row.iloc[0],', '.join(v for _,v in said),f!=dict(city='All',band='Night',wk=0,arm='All'))
        strategy(df)
        risks(df)
        conditions(df)
    else:
        chips(said)
    if row.empty:
        st.info('No deliveries match this selection. Set one or more filters to All.')
        with st.sidebar:
            glossary()
        st.stop()
    choices=[k for k,v in f.items() if v in ('All',0)]
    key=st.sidebar.selectbox('Compare by',choices,format_func={'city':'City','wk':'Week','arm':'Experiment group','band':'Hours'}.get,
                             help=FILTER_HELP['breakdown']) if choices else None
    detail=drill(df,f,key) if key else row
    if not key:
        key='city'
        st.caption('Single selection. Set any filter to All to compare categories.')
    with st.expander('Recorded results breakdown') if page is overview else nullcontext():
        page.render(row.iloc[0],detail,key)
    with st.expander('Data table and definitions'):
        st.write('Repeat customers placed at least two orders within this selection. On time includes orders delivered '
                 'exactly at the promised minute. Night store costs include nights with zero orders and are shared '
                 'between experiment groups by each group’s share of night orders in that city and week.')
        st.dataframe(detail.round(4).rename(columns=COLUMNS),hide_index=True)
    download(row,'night_owl_summary')
render_report_charts(title)
story=page_summary(title,df,None if row is None else row.iloc[0])
if story and page is not ask:          # Ask the Data shows its own with the scope and limitations
    summary(*story)
next_step(title,band)
sources(SOURCES[title])
with st.sidebar:
    glossary()
