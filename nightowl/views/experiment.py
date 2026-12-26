import streamlit as st
import pandas as pd
from ..data import OUT
from ..ui import cards,download,money,callout,table

PAID,FREE='Paid delivery (control)','Free delivery (test)'

def render(df):
    g=pd.read_csv(OUT.with_name('groups.csv')).set_index('arm')
    e=pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    a=df.query("city=='All' and band=='Night' and wk==0 and arm!='All'").set_index('arm')
    g['orders_per_assigned']=a.orders/g.assigned
    g['variable_cm_per_assigned']=(a.cm+a.fixed)/g.assigned
    st.html(f'<div class="no-showing"><b>Groups</b><b style="color:#0B2545">{PAID}</b> customers paid the usual fee · '
            f'<b style="color:#0E7C86">{FREE}</b> customers paid nothing<span>chosen at random · all cities · 56 nights</span></div>')
    if not ((g.orders_per_assigned-g.frequency).abs()<1e-7).all():
        st.error('Assignment totals do not match this snapshot.')
        return
    cards([('Customers in the test',f'{g.assigned.sum():,}'),
           ('Extra orders per customer',f"{g.orders_per_assigned.free_delivery/g.orders_per_assigned.control-1:+.2%}"),
           ('Profit change per customer',money(e.loc['margin','difference']))])
    callout('Keep paid delivery. Free delivery brought more orders, but a lower average contribution per customer.',
            'bad','Verdict')
    st.subheader('Free delivery: more orders, less profit per customer')
    p,f=g.loc['control'],g.loc['free_delivery']
    table(['',PAID,FREE],[
        ['Customers',f'{p.assigned:,.0f}',f'{f.assigned:,.0f}'],
        ['Ordered at least once',f'{p.conversion:.1%}',f'{f.conversion:.1%}'],
        ['Orders per customer',f'{p.orders_per_assigned:.3f}',f'{f.orders_per_assigned:.3f}'],
        ['Profit per customer, before store costs',money(p.variable_cm_per_assigned),money(f.variable_cm_per_assigned)]])
    st.subheader('Which differences are real, not chance')
    rows=[]
    for k,name,fmt in [('conversion','Ordered at least once',lambda v:f'{100*v:+.2f} pts'),
                       ('n','Orders per customer',lambda v:f'{v:+.3f}'),
                       ('margin','Profit per customer, before store costs',lambda v:('+' if v>0 else '')+money(v)),
                       ('AOV (linearised)','Basket value',lambda v:('+' if v>0 else '')+money(v))]:
        x=e.loc[k]
        real=x.low95>0 or x.high95<0
        rows.append([name,fmt(x.difference),f'{fmt(x.low95)} to {fmt(x.high95)}',
                     '<b>Real effect</b>' if real else 'Could be chance'])
    table(['Free minus paid','Difference','Likely range','Verdict'],rows)
    st.caption('Likely range = 95% interval. If it does not cross zero, the effect is real, not chance.')
    download(g.reset_index(),'experiment')
