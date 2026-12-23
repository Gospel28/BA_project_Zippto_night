import streamlit as st
from ..charts import bars
from ..ui import cards

def render(r,detail,key):
    cards([('On time',f'{r.service:.2%}'),('Within promise',f'{r.ontime:,.0f}'),('Late',f'{r.orders-r.ontime:,.0f}')])
    st.subheader('Late deliveries')
    bars(detail.assign(late=detail.orders-detail.ontime),key,'late','Late orders')
    worst=detail.loc[detail.service.idxmin()]
    st.info(f"Review dispatch delays for {key} {worst[key]} first. It has the lowest on-time share at {worst.service:.2%}.")
