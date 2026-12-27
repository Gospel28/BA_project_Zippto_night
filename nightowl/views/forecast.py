import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from ..ui import cards,download,note,callout,table
from ..charts import show
from .. import theme as T

RANGE={'Lower':13208,'Central':14110,'Upper':15012}
LABEL={'Lower':'Low demand','Central':'Expected demand','Upper':'High demand'}
DATES='23 Nov – 20 Dec 2026'

def _break_even():
    """Stage 8 break-even orders for 28 nights with today's 16 stores (finding S8-005), if available."""
    try:
        from ..executive import STAGE8
        f=pd.read_csv(STAGE8/'findings'/'scenario_findings_register.csv').set_index('finding_id')
        return float(f.loc['S8-005','value'])
    except Exception:
        return None

def _city_mix():
    """(break-even, contribution per order) with the recorded and the forecast city mix, from the Stage 8 reconciliation, if available."""
    try:
        from ..executive import STAGE8
        f=pd.read_csv(STAGE8/'baseline'/'baseline_reconciliation.csv').set_index('model')
        return [(int(f.loc[k,'break_even_orders']),f.loc[k,'cm']) for k in ('Historical network CM','Forecast city mix CM')]
    except Exception:
        return None

def render(df):
    st.html('<div class="no-showing"><b>Forecast</b>All four cities · night orders · '+DATES+' (28 nights)'
            '<span>method: average of the last 7 nights, recent nights count more</span></div>')
    cards([(LABEL[k],f'{v:,}') for k,v in RANGE.items()])
    be=_break_even()
    st.subheader('High-demand case remains below break-even' if be and RANGE['Upper']<be else
                 f'Expected: {RANGE["Central"]:,} night orders in 28 nights')
    fig=go.Figure(go.Bar(x=[LABEL[k] for k in RANGE],y=list(RANGE.values()),text=[f'{v:,}' for v in RANGE.values()],
        textposition='outside',cliponaxis=False,marker=dict(color=[T.REFERENCE,T.NAVY,T.REFERENCE],cornerradius=4),
        hovertemplate='<b>%{x}</b><br>%{y:,} orders in 28 nights<extra></extra>',name='Forecast'))
    if be:
        fig.add_hline(y=be,line=dict(color=T.RED,dash='dash',width=1.5),
                      annotation_text=f'Break-even with 16 stores: {be:,.0f}',annotation_position='top left',
                      annotation_font=dict(color=T.RED,size=12))
    fig.update_yaxes(title_text='Night orders, '+DATES,rangemode='tozero')
    fig.update_xaxes(type='category')
    show(fig,height=320)
    st.caption('Built from orders recorded up to 22 Nov 2026. These dates may already have passed: actual orders for them are not in this dashboard, '
               'so compare the forecast with actual orders before using it for a pilot.')
    note('The low and high cases come from the largest past four-week forecast error. They are planning estimates, not limits, and they assume '
         'fees and stores stay as they were.','Interpretation')
    if be and RANGE['Upper']<be:
        callout(f'Even the high-demand case ({RANGE["Upper"]:,}) is {be-RANGE["Upper"]:,.0f} orders short of break-even '
                f'with today’s 16 stores. Within this range, demand alone would not cover night store costs: fees, store numbers or costs '
                f'would also have to change.','bad','Business implication')
    mix=_city_mix()
    if mix:
        (old,old_cm),(new,new_cm)=mix
        with st.expander(f'Break-even reconciliation: {old:,} and {new:,}'):
            table(['City mix used','Contribution per order, before store costs','Break-even orders, 28 nights'],
                  [['Recorded, 28 Sep – 22 Nov',f'₹{old_cm:.4f}',f'{old:,}'],['Forecast, '+DATES,f'₹{new_cm:.4f}',f'{new:,}']])
            st.caption('Both are valid. Cities earn slightly different amounts per order, and the forecast gives Mumbai a larger share. The dashboard '
                       'uses the forecast mix for all plans.')
    st.subheader('Planning range')
    v=st.select_slider('Demand case',list(RANGE),value='Central',format_func=LABEL.get,
                       help='Pick a case to see the nightly volume to plan for.')
    st.metric('Orders per night in this case',f'{RANGE[v]/28:,.1f}',help='The selected case ÷ 28 nights.',border=True)
    st.caption('Staffing and store capacity need separate checks.')
    download(pd.DataFrame({'case':list(RANGE),'orders':list(RANGE.values())}),'forecast')
