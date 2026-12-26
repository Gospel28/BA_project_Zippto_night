import streamlit as st
from datetime import date,timedelta
from .explain import FILTER_HELP
from .ui import section

def week(w):
    return 'All' if not w else f"W{w}  ·  {(date(2026,9,28)+timedelta(weeks=int(w)-1)):%d %b}"

def filters(df):
    values={}
    with st.sidebar:
        st.divider()
        section('Filters · times in IST')
        for key,label in zip(['city','band','wk','arm'],['City','Hours','Week starting','Experiment group']):
            if key=='band':
                options=['Night','Day','All']
            else:
                options=sorted(df[key].unique())
            fmt={'wk':week,'band':lambda x:{'Night':'Night · 00–04','Day':'Day · 04–24','All':'All hours'}[x],
                 'arm':lambda x:{'All':'Both groups','control':'Paid delivery (control)','free_delivery':'Free delivery'}.get(x,x),
                 'city':lambda x:'All four cities' if x=='All' else x}.get(key,str)
            values[key]=st.selectbox(label,options,format_func=fmt,key='filter_'+key,help=FILTER_HELP[key])
    return values
