import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from ..ui import cards,download,note,callout
from ..charts import show
from .. import theme as T

RANGE={'Lower':13208,'Central':14110,'Upper':15012}
LABEL={'Lower':'Low demand','Central':'Expected','Upper':'High demand'}

def _break_even():
    """Stage 8 break-even orders for 28 nights with today's 16 stores (finding S8-005), if available."""
    try:
        from ..executive import STAGE8
        f=pd.read_csv(STAGE8/'findings'/'scenario_findings_register.csv').set_index('finding_id')
        return float(f.loc['S8-005','value'])
    except Exception:
        return None

def render(df):
    st.html('<div class="no-showing"><b>Forecast</b>All four cities · night orders · 23 Nov – 20 Dec 2026 (28 nights)'
            '<span>model: weighted moving average (WMA 7)</span></div>')
    cards([(k,f'{v:,}') for k,v in RANGE.items()])
    be=_break_even()
    st.subheader('Even high demand stays below break-even' if be and RANGE['Upper']<be else
                 f'Expected: {RANGE["Central"]:,} night orders in 4 weeks')
    fig=go.Figure(go.Bar(x=[LABEL[k] for k in RANGE],y=list(RANGE.values()),text=[f'{v:,}' for v in RANGE.values()],
        textposition='outside',cliponaxis=False,marker=dict(color=['#7FB8BD',T.TEAL,'#7FB8BD'],cornerradius=4),
        hovertemplate='<b>%{x}</b><br>%{y:,} orders in 28 nights<extra></extra>',name='Forecast'))
    if be:
        fig.add_hline(y=be,line=dict(color=T.RED,dash='dash',width=1.5),
                      annotation_text=f'Break-even with 16 stores: {be:,.0f}',annotation_position='top left',
                      annotation_font=dict(color=T.RED,size=12))
    fig.update_yaxes(title_text='Night orders, next 28 nights',rangemode='tozero')
    fig.update_xaxes(type='category')
    show(fig,height=320)
    note('Lower = low-demand planning case · Central = expected demand · Upper = high-demand planning case. '
         'These are estimates based on past forecast errors, not guaranteed limits.','How to read it')
    if be and RANGE['Upper']<be:
        callout(f'Even the high-demand case ({RANGE["Upper"]:,}) is {be-RANGE["Upper"]:,.0f} orders short of break-even '
                f'with today’s 16 stores. Growth alone will not fix the loss; the set-up must change.','bad','So what')
    st.subheader('Planning range')
    v=st.select_slider('Demand case',list(RANGE),value='Central',format_func=lambda k:f'{k} · {LABEL[k]}',
                       help='Pick a case to see the nightly volume to plan for.')
    st.metric('Expected deliveries per night',f'{RANGE[v]/28:,.1f}',help='Selected 28-night case ÷ 28.',border=True)
    st.caption('Staffing and store capacity need separate checks.')
    download(pd.DataFrame({'case':list(RANGE),'orders':list(RANGE.values())}),'forecast')
