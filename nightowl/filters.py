import streamlit as st
from datetime import date,timedelta

def week(w):
    return 'All' if not w else f"W{w}  ·  {(date(2026,9,28)+timedelta(weeks=int(w)-1)):%d %b}"

def filters(df):
    values={}
    with st.sidebar:
        st.divider()
        st.caption('DELIVERIES   /   IST')
        for key,label in zip(['city','band','wk','arm'],['City','Hour band','Week starting','Experiment group']):
            if key=='band':
                options=['Night','Day','All']
            else:
                options=sorted(df[key].unique())
            fmt={'wk':week,'band':lambda x:{'Night':'Night · 00–04','Day':'Day · 04–24','All':'All hours'}[x]}.get(key,str)
            values[key]=st.selectbox(label,options,format_func=fmt,key='filter_'+key)
    return values
