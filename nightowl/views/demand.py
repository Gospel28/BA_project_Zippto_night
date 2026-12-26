import streamlit as st
from ..charts import bars
from ..ui import cards,money,note,label

def render(r,detail,key):
    cards([('Orders',f'{r.orders:,.0f}'),('Average basket value',money(r.aov)),('Repeat customers',f'{r.repeat_rate:.2%}')])
    y=st.radio('Compare',['Orders','Repeat customers (%)','Average basket value (₹)'],horizontal=True,
               help='Choose the measure shown in the chart.')
    col={'Orders':'orders','Repeat customers (%)':'repeat_pct','Average basket value (₹)':'aov'}[y]
    d=detail.assign(repeat_pct=100*detail.repeat_rate)
    fmt=(lambda v:f'{v:,.0f}') if col=='orders' else (lambda v:f'{v:.1f}%') if col=='repeat_pct' else money
    if len(d)>1:
        hi=d.loc[d[col].idxmax()]
        st.subheader(f'{label(key,hi[key])} leads on {y.split(" (")[0].lower()}: {fmt(hi[col])}')
    bars(d,key,col,y)
    if len(d)>1:
        hi,lo=d.loc[d[col].idxmax()],d.loc[d[col].idxmin()]
        note(f'Highest: <b>{label(key,hi[key])}</b> ({fmt(hi[col])}). Lowest: <b>{label(key,lo[key])}</b> ({fmt(lo[col])}).')
