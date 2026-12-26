import streamlit as st
from ..ui import cards,money,callout,note,label,scope
from ..charts import bars

def render(r,detail,key):
    cards([('Night orders delivered',f'{r.orders:,.0f}'),('Sales (GMV)',money(r.gmv,0)),('Average basket',money(r.aov))])
    cards([('Profit or loss per order',money(r.unit)),('Repeat customers',f'{r.repeat_rate:.2%}'),('Delivered on time',f'{r.service:.2%}')])
    if r.cm<0:
        callout(f'This selection lost {money(-r.cm,0)} after all costs, or {money(-r.unit)} on every order. '
                f'To break even at today’s volume, each order needs to earn {money(-r.unit)} more, '
                f'through a higher fee, lower costs or fewer night stores. Fix this before expanding.',
                'bad','Below break-even')
    else:
        callout(f'This selection made {money(r.cm,0)} after all costs ({money(r.unit)} per order). '
                f'Check delivery times and repeat customers before expanding.','good','Above break-even')
    if len(detail)>1:
        lo,hi=detail.loc[detail.unit.idxmin()],detail.loc[detail.unit.idxmax()]
        st.subheader(f'{label(key,lo[key])} loses most: {money(lo.unit)} per order' if lo.unit<0 else
                     f'All make money; {label(key,lo[key])} is lowest at {money(lo.unit)} per order')
    else:
        st.subheader('Profit or loss per order')
    bars(detail,key,'unit','Profit or loss per order (₹)')
    if len(detail)>1:
        note(f'<b>{label(key,lo[key])}</b> is weakest at {money(lo.unit)} per order; '
             f'<b>{label(key,hi[key])}</b> is strongest at {money(hi.unit)}. '
             f'Red bars lose money on every order; navy bars make money. All figures include night store costs.')
    else:
        note(f'{scope(r)}: {money(r.unit)} per order. Set a filter to All to compare categories.')
