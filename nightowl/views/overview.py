import streamlit as st
from ..ui import cards,money,callout,note,label,scope
from ..charts import bars

def render(r,detail,key):
    cards([('Night orders delivered',f'{r.orders:,.0f}'),('Sales (GMV)',money(r.gmv,0)),('Average basket',money(r.aov))])
    cards([('Average contribution per order',money(r.unit)),('Repeat customers',f'{r.repeat_rate:.2%}'),('Delivered on time',f'{r.service:.2%}')])
    costs=('after rider pay and packaging (daytime store costs are not in this data)' if r.band=='Day' else
           'after rider pay, packaging and night store costs')
    if r.cm<0:
        callout(f'This selection lost {money(-r.cm,0)} {costs}, an average of {money(-r.unit)} per order. '
                f'To break even at today’s volume, orders need to earn {money(-r.unit)} more on average, '
                f'through a higher fee, lower costs or fewer night stores. Fix this before expanding.',
                'bad','Below break-even')
    else:
        callout(f'This selection made {money(r.cm,0)} {costs}, an average of {money(r.unit)} per order. '
                f'Check delivery times and repeat customers before expanding.','good','Costs shown are covered')
    if len(detail)>1:
        lo,hi=detail.loc[detail.unit.idxmin()],detail.loc[detail.unit.idxmax()]
        st.subheader(f'{label(key,lo[key])} loses most: {money(lo.unit)} per order on average' if lo.unit<0 else
                     f'All are positive; {label(key,lo[key])} is lowest at {money(lo.unit)} per order on average')
    else:
        st.subheader('Average contribution per order')
    bars(detail,key,'unit','Average contribution per order (₹)')
    if len(detail)>1:
        note(f'<b>{label(key,lo[key])}</b> is weakest at {money(lo.unit)} per order; '
             f'<b>{label(key,hi[key])}</b> is strongest at {money(hi.unit)}. '
             f'Red = negative on average; navy = positive on average. Night store costs are included; daytime store costs are not in this data.')
    else:
        note(f'{scope(r)}: {money(r.unit)} per order on average. Set a filter to All to compare categories.')
