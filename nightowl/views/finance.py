import streamlit as st
from ..charts import waterfall
from ..ui import cards,money

def render(r,detail,key):
    cards([('Before stores',money(r.cm+r.fixed,0)),('Store expense',money(r.fixed,0)),('Contribution',money(r.cm,0))])
    st.subheader('From platform revenue to contribution · ₹')
    waterfall(r)
    st.caption('Net take equals 22% of GMV less discounts inside the margin calculation. Packaging costs ₹7 per order. Refund sensitivities excluded.')
