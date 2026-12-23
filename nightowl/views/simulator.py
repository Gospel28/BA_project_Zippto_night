import math
import pandas as pd
import streamlit as st
from ..model import PRESETS,CITIES,simulate
from ..data import OUT
from ..ui import cards,money,download
from .forecast import RANGE

def render(df):
    st.caption('Assumptions · historical city mix · provisional presets pending Stage 8 comparison')
    base=df.query("city!='All' and band=='Night' and wk==0 and arm=='All'").set_index('city').join(pd.read_csv(OUT.with_name('screen.csv')).set_index('city'))
    preset=st.selectbox('Starting policy',list(PRESETS))
    counts,fee=PRESETS[preset]
    case=st.radio('Demand horizon',['Observed · 56 nights',*RANGE],horizontal=True)
    days=28 if case in RANGE else 56
    n=RANGE.get(case,base.orders.sum())
    with st.expander('Adjust assumptions',expanded=True):
        sites=[col.slider(c,1,4,int(k),key=preset+c) for col,c,k in zip(st.columns(4),CITIES,counts)]
        left,right=st.columns(2)
        if left.checkbox('Use observed fees',fee is None,key=preset+'fee'):
            fee=None
        else:
            fee=left.number_input('Flat fee ₹',0,100,fee or 0,key=preset+'flat')
        keep=left.slider('Demand retained (%)',0,100,100,key=preset+'keep')/100
        basket=left.slider('Basket change (%)',-40,50,0,key=preset+'basket')/100+1
        discount=left.slider('Extra discount ₹',0,150,0,key=preset+'disc')
        rider=right.slider('Rider cost change ₹ per order',-30,50,0,key=preset+'rider')
        hours=right.slider('Operating hours from midnight',1,4,4,key=preset+'hours')
        avoid=right.slider('Avoidable closure cost (%)',0,100,100,key=preset+'avoid')/100
    def run(volume,retention):
        return simulate(base,sites,fee,volume,days,retention,basket,discount,rider,hours,avoid)
    t=run(n,keep)
    cards([(k.title(),money(t[k].sum(),0)) for k in ('baseline','scenario','improvement')])
    unit=t.variable.sum()/t.orders.sum() if t.orders.sum() else None
    be=math.ceil(t.fixed.sum()/unit) if unit and unit>0 else None
    cards([('Orders',f'{t.orders.sum():,.0f}'),('Break-even orders',f'{be:,}' if be else 'Unavailable' if unit is None else 'No finite level'),
           ('Required / store-hour',f'{be/days/sum(sites)/hours:.2f}' if be else '—')])
    st.caption('Shorter hours scale demand linearly. Open stores retain full nightly cost. No automatic price response. Break-even assumes constant mix.')
    flagged=t.loc[t.exceeds_p95,'city'].tolist()
    if flagged:
        st.warning('Above historical P95 in '+', '.join(flagged)+'. Check routing and peak staffing before a pilot.')
    st.caption('P95 uses historical city-night deliveries divided by four stores and four hours. This screen cannot establish operational feasibility.')
    st.dataframe(t.round(2),hide_index=True)
    st.subheader('Demand stress test')
    stress=[]
    for factor in [.9,1,1.1]:
        s=run(n*factor,keep)
        stress.append({'Demand':f'{factor:.0%}',**s[['baseline','scenario','improvement']].sum().round(2).to_dict()})
    st.dataframe(pd.DataFrame(stress),hide_index=True)
    download(t.assign(days=days,demand=n,fee='Observed' if fee is None else fee,retention=keep,basket_factor=basket,extra_discount=discount,rider_delta=rider,hours=hours,avoidability=avoid),'scenario')
