import streamlit as st
from ..charts import waterfall
from ..ui import cards,money,note,table

def render(r,detail,key):
    cards([('Earned before store costs',money(r.cm+r.fixed,0)),('Night store costs',money(r.fixed,0)),('Profit after all costs',money(r.cm,0))])
    st.subheader(f'Each order earns {money((r.cm+r.fixed)/r.orders)}; store costs then take {money(r.fixed/r.orders)}')
    left,right=st.columns([3,2])
    with left:
        waterfall(r)
    with right:
        n=r.orders
        rows=[('Commission (22% of basket after discounts)',r.revenue-r.fees),('Delivery fees',r.fees),
              ('Rider pay',-r.riders),('Packaging',-r.packaging),('Night stores',-r.fixed)]
        table(['Per order','₹'],[[k,money(v/n)] for k,v in rows],['Profit per order',money(r.cm/n)])
    biggest=max(rows[2:],key=lambda x:-x[1])
    note(f'Each order earns {money((r.cm+r.fixed)/n)} before store costs. Stores cost {money(r.fixed/n)} per order. '
         f'Largest cost: <b>{biggest[0].lower()}</b> ({money(-biggest[1]/n)} per order).')
    st.caption('Packaging ₹7 per order. Refund effects excluded.')
