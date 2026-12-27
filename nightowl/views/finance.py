import streamlit as st
from ..charts import waterfall
from ..ui import cards,money,note,table

def render(r,detail,key):
    cards([('Contribution before store costs',money(r.cm+r.fixed,0)),('Night store costs',money(r.fixed,0)),('Contribution after store costs',money(r.cm,0))])
    day=r.band=='Day'
    word='day order' if day else 'night order' if r.band=='Night' else 'order'
    st.subheader(f'Contribution per {word}: {money((r.cm+r.fixed)/r.orders)} before store costs'
                 +('' if day else f', against store costs of {money(r.fixed/r.orders)}'))
    left,right=st.columns([3,2])
    with left:
        waterfall(r)
    with right:
        n=r.orders
        rows=[('Commission (22% of order value after discounts)',r.revenue-r.fees),('Delivery fees',r.fees),
              ('Rider pay',-r.riders),('Packaging',-r.packaging),
              ('Night stores (none by day)' if day else 'Night stores',-r.fixed)]
        table(['Item','₹ per order'],[[k,money(v/n)] for k,v in rows],['Average contribution per order',money(r.cm/n)],cls='wrap')
    biggest=max(rows[2:],key=lambda x:-x[1])
    scope={'Night':'Store cost is paid for every open store and night, so it weighs less when more orders share it.',
           'Day':'Day orders carry no night store costs, and daytime store costs are not in this data, so this is not the full daytime result.',
           'All':'Night store costs are spread over day and night orders here. Set Hours to Night to see their full weight.'}[r.band]
    note(f'The largest cost is <b>{biggest[0].lower()}</b>, at {money(-biggest[1]/n)} per order. <b class="lbl">Implication:</b>{scope}','Finding')
    st.caption('Packaging ₹7 per order. Refunds, daytime store costs and company overheads are not included.')
