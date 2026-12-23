import streamlit as st
from ..ui import cards,money
from ..charts import bars

def render(r,detail,key):
    cards([('Delivered orders',f'{r.orders:,.0f}'),('Gross GMV',money(r.gmv,0)),('Average order',money(r.aov))])
    cards([('Contribution / order',money(r.unit)),('Repeat buyers',f'{r.repeat_rate:.2%}'),('On time',f'{r.service:.2%}')])
    if r.cm<0:
        st.warning(f'{money(-r.cm,0)} short of break-even. Test a {money(-r.unit)} gain per order at unchanged volume before expanding.')
    else:
        st.success(f'{money(r.cm,0)} contribution. Review service quality and demand retention before expanding.')
    st.subheader('Contribution per order · ₹')
    bars(detail,key,'unit','CM ₹')
