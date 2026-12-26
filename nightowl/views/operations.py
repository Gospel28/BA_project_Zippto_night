import streamlit as st
from ..charts import bars
from ..ui import cards,callout,label

def render(r,detail,key):
    cards([('Delivered on time',f'{r.service:.2%}'),('Delivered within promise',f'{r.ontime:,.0f}'),('Late orders',f'{r.orders-r.ontime:,.0f}')])
    worst=detail.loc[detail.service.idxmin()]
    late=detail.assign(late=detail.orders-detail.ontime)
    most=late.loc[late.late.idxmax()]
    st.subheader(f'Most late orders: {label(key,most[key])} ({most.late:,.0f})' if len(late)>1 else 'Late orders')
    bars(late,key,'late','Late orders')
    callout(f'Start with <b>{label(key,worst[key])}</b>: lowest on-time share at {worst.service:.2%}. '
            f'Check rider supply and dispatch delays there first.','warn','Where to act')
