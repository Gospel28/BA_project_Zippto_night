import streamlit as st
import pandas as pd
from ..data import OUT
from ..ui import cards,download,money,callout,note,table
from ..story import daytime_effects,weekly_effects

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
           ('Order uplift per customer',f"{g.orders_per_assigned.free_delivery/g.orders_per_assigned.control-1:+.1%}"),
           ('Contribution change per customer',money(e.loc['margin','difference']))])
    callout('On this evidence, retain a paid delivery fee as the reference. Free delivery brought more orders, but a lower average contribution '
            'per customer. The test compared free delivery with ₹25 only, for 8 weeks.','bad','Free delivery reduced contribution')
    st.subheader('Free delivery: higher orders, lower contribution per customer')
    p,f=g.loc['control'],g.loc['free_delivery']
    table(['',PAID,FREE],[
        ['Customers',f'{p.assigned:,.0f}',f'{f.assigned:,.0f}'],
        ['Ordered at least once',f'{p.conversion:.1%}',f'{f.conversion:.1%}'],
        ['Orders per customer',f'{p.orders_per_assigned:.3f}',f'{f.orders_per_assigned:.3f}'],
        ['Contribution per customer, before store costs',money(p.variable_cm_per_assigned),money(f.variable_cm_per_assigned)]])
    _weekly(df)
    st.subheader('Statistical reliability of the differences')
    rows=[]
    for k,name,fmt in [('conversion','Ordered at least once',lambda v:f'{100*v:+.2f} points'.replace('-','−')),
                       ('n','Orders per customer',lambda v:f'{v:+.3f}'.replace('-','−')),
                       ('margin','Contribution per customer, before store costs',lambda v:('+' if v>0 else '')+money(v)),
                       ('AOV (linearised)','Average order value',lambda v:('+' if v>0 else '')+money(v))]:
        x=e.loc[k]
        real=x.low95>0 or x.high95<0
        rows.append([name,fmt(x.difference),f'{fmt(x.low95)} to {fmt(x.high95)}',
                     '<b>Reliable difference</b>' if real else 'No reliable difference'])
    table(['Measure','Difference, free minus paid','Likely range','Evidence'],rows)
    st.caption('If the likely range (95%) leaves out zero, chance alone is an unlikely explanation. That is strong evidence, not proof. '
               '“No reliable difference” does not mean the groups are the same.')
    _daytime()
    download(g.reset_index(),'experiment')

def _daytime():
    g,t=daytime_effects()
    p,f=g.loc['control'],g.loc['free_delivery']
    plus=lambda v:('+' if v>0 else '')+money(v)
    st.subheader('Daytime purchasing: no reliable change in orders, slightly higher sales, similar share ordering')
    rows=[]
    for k,name,before,after,scale,level,fmt in [
            ('day_order_change','Daytime orders per customer','pre_day_orders','post_day_orders',1,lambda v:f'{v:.3f}',lambda v:f'{v:+.3f}'.replace('-','−')),
            ('day_gmv_change','Daytime sales per assigned customer','pre_day_gmv','post_day_gmv',1,lambda v:money(v,0),plus),
            ('day_participation_change','Customers who ordered by day','pre_day_conversion','post_day_conversion',100,
             lambda v:f'{v:.1f}%',lambda v:f'{v:+.2f} points'.replace('-','−'))]:
        x=t.loc[k]
        rows.append([name]+[f'{level(scale*s[before])} → {level(scale*s[after])}' for s in (p,f)]
                    +[fmt(scale*x.absolute_difference),f'{fmt(scale*x.ci_lower)} to {fmt(scale*x.ci_upper)}',
                      '<b>Reliable difference</b>' if x.significant_adjusted else 'No reliable difference'])
    table(['Before launch → after launch','Paid','Free','Difference in change','Likely range','Evidence'],rows)
    note(f'The groups differed slightly at the start. That is within the usual limit for similar groups, but these changes are just as small. Before launch, {100*f.pre_day_conversion:.1f}% of the free group ordered by day against '
         f'{100*p.pre_day_conversion:.1f}% of the paid group; afterwards both were near {100*f.post_day_conversion:.1f}%. The paid group also began with '
         f'{money(p.pre_day_gmv-f.pre_day_gmv,0)} more daytime sales per customer. <b class="lbl">Implication:</b>Part of both changes may be the groups '
         'levelling out. Do not credit free delivery with more daytime sales, or blame it for fewer daytime customers, on this evidence alone.',
         'Baseline comparison')
    st.caption('All 42,000 assigned customers, 56 days before launch against 56 days after. The evidence column allows for testing these three daytime '
               'measures together, but not for the other comparisons on this page. Likely ranges (95%) are for one measure at a time.')

def _weekly(df):
    w=weekly_effects(df)
    a,b=w.iloc[0],w.iloc[-1]
    st.subheader(f'Order uplift declined: {a.lift:+.0%} in week 1, about zero in week 8')
    note(f'Free-delivery customers went from {a.free:.3f} to {b.free:.3f} night orders a week each; paid-delivery customers from {a.paid:.3f} '
         f'to {b.paid:.3f}. In week 8, free delivery still lowered contribution by {money(-b.contribution)} per customer. '
         '<b class="lbl">Implication:</b>Do not plan on a lasting order gain. The pattern fits a novelty effect, but the test cannot show '
         'why it faded.','Finding')
    with st.expander('Weekly results'):
        table(['Week','Orders per customer, paid','Orders per customer, free','Order uplift','Evidence','Contribution change per customer'],
              [[f'Week {r.week}',f'{r.paid:.3f}',f'{r.free:.3f}',f'{100*r.lift:+.1f}%'.replace('-0.0%','0.0%').replace('-','−'),
                'Reliable difference' if r.reliable else 'No reliable difference',money(r.contribution)] for r in w.itertuples()])
        st.caption('Night orders, all four cities. Contribution is before store costs. Each week is judged on its own 95% range.')
