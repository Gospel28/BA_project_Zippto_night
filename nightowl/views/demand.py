import streamlit as st
from ..charts import bars
from ..ui import cards,money

def render(r,detail,key):
    cards([('Orders',f'{r.orders:,.0f}'),('Basket',money(r.aov)),('Repeat buyers',f'{r.repeat_rate:.2%}')])
    y=st.radio('Compare',['Orders','Repeat buyers (%)','AOV (₹)'],horizontal=True)
    bars(detail.assign(repeat_pct=100*detail.repeat_rate),key,{'Orders':'orders','Repeat buyers (%)':'repeat_pct','AOV (₹)':'aov'}[y],y)
