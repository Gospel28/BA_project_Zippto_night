import streamlit as st
from ..ui import cards,money,note,label,scope
from ..charts import bars

def history(r,said):
    """Recorded result, the average order behind it and five measures, all for the selected filters. said: the filters in words."""
    count={'Night':'Night orders delivered','Day':'Day orders delivered','All':'Orders delivered, all hours'}[r.band]
    span=f'{7 if r.wk else 56} {"nights" if r.band=="Night" else "days"}'
    before=(r.cm+r.fixed)/r.orders
    if r.band=='Night':
        text=f'Each order left {money(before)} toward store costs: {money(abs(r.unit))} '+('too little.' if r.cm<0 else 'more than needed.')
    else:
        text=(f'This selection keeps {money(r.unit)} per order after rider pay and packaging. ' if r.cm>=0 else f'This selection loses {money(-r.unit)} per order after rider pay and packaging. ')+\
             'Daytime store costs are not in this data. '+('This is not the full daytime result.' if r.band=='Day' else 'Day orders outweigh the night result here: set Hours to Night to see it.')
    lines=[('Left before store costs',money(before),''),('Night store costs',money(-r.fixed/r.orders) if r.fixed else 'none for day orders',''),
           ('Contribution per order',money(r.unit),'neg' if r.cm<0 else 'pos')]
    with st.container(key='no_panel_history'):
        st.html(f'<div class="no-cap"><h3>Recorded results, 28 Sep – 22 Nov 2026</h3><span>Filters: {said}</span></div>')
        l,m=st.columns([1.15,1],gap='medium',vertical_alignment='center')
        l.html(f'<div class="no-loss {"neg" if r.cm<0 else "pos"}">{money(abs(r.cm),0)} {"lost" if r.cm<0 else "contribution"} over {span}</div><p class="no-lead">{text}</p>')
        m.html('<div class="no-ledger"><b>Average per delivered order</b>'+''.join(f'<div class="{c}"><span>{a}</span><strong>{b}</strong></div>' for a,b,c in lines)+'</div>')
        cards([(count,f'{r.orders:,.0f}'),('Sales (GMV)',money(r.gmv,0)),('Average order value',money(r.aov)),
               ('Repeat customers',f'{r.repeat_rate:.2%}'),('Delivered on time',f'{r.service:.2%}')])

def render(r,detail,key):
    if r.cm<0:
        note(f'At today’s volume, orders need to earn {money(-r.unit)} more on average, through a higher fee, lower costs or fewer night '
             'stores. Fix this before expanding.','Break-even requirement')
    if len(detail)>1:
        lo,hi=detail.loc[detail.unit.idxmin()],detail.loc[detail.unit.idxmax()]
        st.subheader(f'Lowest contribution: {label(key,lo[key])}, {money(lo.unit)} per order on average' if lo.unit<0 else
                     f'Lowest contribution: {label(key,lo[key])}, {money(lo.unit)} per order on average (all positive)')
    else:
        st.subheader('Average contribution per order')
    bars(detail,key,'unit','Average contribution per order (₹)')
    if len(detail)>1:
        note(f'<b>{label(key,lo[key])}</b> is weakest at {money(lo.unit)} per order; '
             f'<b>{label(key,hi[key])}</b> is strongest at {money(hi.unit)}. '
             'Red = negative on average; navy = positive on average. '
             +{'Night':'Night store costs are included.','Day':'Day orders carry no night store costs, and daytime store costs are not in this data.',
               'All':'Night store costs are included; daytime store costs are not in this data.'}[r.band])
    else:
        note(f'{scope(r)}: {money(r.unit)} per order on average. Set a filter to All to compare categories.')
