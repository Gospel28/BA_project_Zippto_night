"""Folded Simulator section "Find the lowest sustainable delivery fee". Presentation only: figures come from nightowl/lowest_fee.py."""
import plotly.graph_objects as go
import streamlit as st
from .. import lowest_fee as L
from .. import scenario as S
from .. import theme as T
from ..charts import show
from ..feasibility import down
from ..resilience import OUTLOOKS
from ..ui import callout,cards,kept,kept_at,money,note,signed,table

TITLE='Find the lowest sustainable delivery fee'
ALTERNATIVE=29                     # the lower fee management asked about
LOW,HIGH='#7FC4CC','#F3F5F8'       # the dashboard's teal tint: darker = lower fee

def up(v,digits=1):
    """Round up, so that keeping to the figure shown is always enough."""
    return -down(-v,digits)

def _pc(v):
    return f'{up(100*v):.1f}%'.replace('.0%','%')

def _full(v):
    return signed(v,lambda z:money(z,0))

def lowest_fee_panel(base):
    """Drawn only while open, so the rest of the Simulator is as fast as before."""
    box=st.expander(TITLE,key='sim_low_open',on_change='rerun')
    if box.open:
        with box:
            _panel(base)

def _panel(base):
    st.caption('Checks all 256 store mixes (1 to 4 stores in each city) at every fee from ₹25 in ₹0.10 steps, over 28 nights at forecast demand. '
               'These settings are separate from the plan above and change nothing else on this page.')
    case=st.radio('Planning case for this search',OUTLOOKS,horizontal=True,key='sim_low_case',**kept_at('sim_low_case',OUTLOOKS),
                  help='Sets demand, losses after store closures, service losses and extra service cost. Moderate is halfway between Expected and Cautious.')
    a=S.assumptions(case)
    l,r=st.columns(2,gap='medium')
    retained=l.slider('Demand retained at the fee (%) · your assumption',0,100,key='sim_low_kept',**kept('sim_low_kept',round(100*float(S.assumptions('Expected').response35))),
                      help='Of the orders left once everyone pays for delivery, the share that stays. It is held the same at every fee searched. No data shows what customers would do.')/100
    skey='sim_low_saved_'+case
    avoid=r.slider('Closed-store cost saved (%) · your assumption',0,100,key=skey,**kept(skey,round(100*a.avoidable)),
                   help='Share of a closed store’s night cost that is really avoided. It starts at the value of the planning case.')/100
    ceiling=l.number_input('Highest acceptable fee (₹)',L.START,L.TOP,step=L.STEP,format='%.2f',key='sim_low_cap',**kept('sim_low_cap',35.0),
                           help='The search stops here. Fees above ₹35 are outside the study.')
    ceiling=round(ceiling,1)
    rider=S.number(r.number_input('Extra rider expenditure per order (₹)',0.0,50.0,step=.5,format='%.2f',key='sim_low_rider',**kept('sim_low_rider',0.0),
                         help='On top of today’s ₹58 per order, and on top of any extra service cost in the planning case.'))
    st.caption(f'{case} case: {S.describe_outlook(case)[0].lower()+S.describe_outlook(case)[1:]}. Your closed-store saving replaces the one in the case.')

    u=L.prepare(base,case)
    x=L.search(u,retained,avoid,rider,ceiling)
    pilot=S.run(base,S.RECOMMENDED_PLAN,case)
    if x['fee'] is None:
        _infeasible(u,x,retained,avoid,rider,ceiling)
        plan=None
    else:
        plan=L.exact(base,x['sites'],x['fee'],case,retained,avoid,rider)
        _found(x,plan,case,retained,avoid)
    _compare(x,plan,pilot,a,retained,avoid,rider)
    _alternative(u,x,retained,avoid,rider)
    _heatmap(u,retained,avoid,rider,ceiling)
    st.caption('**Recorded:** costs per order, store costs and historical peak workload. **Experiment:** the effect of ending free delivery, and ₹25 as the tested fee. '
               '**Forecast:** demand. **Your assumptions:** demand retained, closed-store saving and extra rider cost. **Calculated:** the lowest fee. '
               'It shows what a fee needs, not what customers will do. The historical peak workload is a benchmark, not a measured capacity, and the same share of orders is lost whether one store closes in a city or three.')


def _busiest(t):
    share=t.busiest_hour/t.p95_per_hour
    return share.max(),t.city[share.idxmax()]

def _found(x,t,case,retained,avoid):
    y=S.totals(t)
    share,city=_busiest(t)
    cards([('Lowest sustainable fee',money(x['fee']),'First fee, in ₹0.10 steps, at which contribution is not negative under your assumptions.'),
           ('Contribution at this fee',_full(y['scenario']),'Projected over 28 nights. Close to zero by design: this is the break-even fee, not a target.'),
           ('Night stores at this fee',str(sum(x['sites'])),'Total across the four cities, chosen from all 256 mixes.'),
           ('Busiest hour vs peak',f'{up(100*share):.1f}%','Busiest city, as a share of its historical peak workload. Above 100% is not allowed.')],'low')
    callout(f'{sum(x["sites"])} stores ({S.describe_stores(x["sites"])}) cover their costs from {money(x["fee"])}, if {S._pc(retained)} of demand is retained and {S._pc(avoid)} of closed-store cost is saved. '
            f'{city} is the busiest city. A result this close to zero leaves no room for error.','info',f'Conditional break-even · {case} case')
    if x['pilot']<x['fee']:
        st.html(f'<div class="no-be"><b>Store workload raises this fee.</b> Three stores per city, as in the pilot, would break even from {money(x["pilot"])}, '
                'but at least one city would pass its historical peak workload.</div>')

def _infeasible(u,x,retained,avoid,rider,ceiling):
    if x['reason']=='no orders':
        text='With no demand retained there are no orders, so no fee can cover the store costs.'
    elif x['reason']=='workload':
        text='Every store mix, including four stores per city, would pass the historical peak workload in at least one city.'
    else:
        text=f'Within the historical peak workload, costs are covered only from <b>{money(x["needed"])}</b>, with {sum(x["sites"])} stores ({S.describe_stores(x["sites"])}). That is above your ceiling of {money(ceiling)}.'
        need=L.at_fee(u,ceiling,retained,avoid,rider)
        text+=(f' At {money(ceiling)} it would take at least {_pc(need["saving"])} of closed-store cost saved.' if need['saving'] is not None else
               f' At {money(ceiling)}, saving all of the closed-store cost would still not be enough.')
        if x['pilot']<=ceiling:
            text+=f' Three stores per city, as in the pilot, would break even from {money(x["pilot"])}, but at least one city would pass its historical peak workload.'
    callout(text,'bad','No feasible plan')

def _compare(x,plan,pilot,a,retained,avoid,rider):
    p=S.totals(pilot)
    room=lambda y:money(down(y['scenario']/y['orders'],2)) if y['scenario']>=0 and y['orders'] else 'None'
    peak=lambda t:'{:.1f}% ({})'.format(up(100*_busiest(t)[0]),_busiest(t)[1])
    tone=lambda v:f'<span class="{"pos" if v>=0 else "neg"}"><b>{_full(v)}</b></span>'
    y=S.totals(plan) if plan is not None else None
    mine=['—']*8 if y is None else [money(x['fee']),S.describe_stores(x['sites']),S._pc(retained)+' (yours)',S._pc(avoid)+' (yours)',f'{y["orders"]:,.0f}',tone(y['scenario']),room(y),peak(plan)]
    pilots=['₹35.00','3 per city',S._pc(float(a.response35))+' (study)',S._pc(float(a.avoidable))+' (study)',f'{p["orders"]:,.0f}',tone(p['scenario']),room(p),peak(pilot)]
    names=['Delivery fee','Night stores','Demand retained at the fee','Closed-store cost saved','Projected orders','Contribution, 28 nights','Cost tolerance per order','Busiest hour vs historical peak']
    st.html('<div class="no-h">Lowest fee compared with the ₹35 pilot</div>')
    table(['Measure','Lowest fee','₹35 pilot'],[[f'<div style="white-space:normal">{n}</div>',f'<div style="white-space:normal">{m}</div>',f'<div style="white-space:normal">{q}</div>'] for n,m,q in zip(names,mine,pilots)],cls='values')
    note(('The ₹35 pilot stays the recommendation and keeps the study’s own assumptions. '+
          (f'It can absorb up to <b>{room(p)}</b> more cost per order ({money(p["scenario"],0)} ÷ {p["orders"]:,.0f} orders) before it reaches zero. This is a cost tolerance, not evidence that customers accept a lower or higher fee.'
           if p['scenario']>=0 else 'In this case it is already below zero, so it has no cost tolerance.')),'₹35 pilot')

def _alternative(u,x,retained,avoid,rider):
    fee=ALTERNATIVE
    n=L.at_fee(u,fee,retained,avoid,rider)
    if n['value'] is None:
        return
    text=f'With your assumptions, the best plan within the workload limit is {sum(n["sites"])} stores ({S.describe_stores(n["sites"])}), at <b>{_full(n["value"])}</b>.'
    if n['value']<0:
        text+=(f' With {S._pc(retained)} of demand retained, it needs at least <b>{_pc(n["saving"])}</b> of closed-store cost saved.' if n['saving'] is not None else
               f' With {S._pc(retained)} of demand retained, even saving all of the closed-store cost is not enough.')
        text+=(f' With {S._pc(avoid)} saved, it needs at least <b>{_pc(n["retention"])}</b> of demand retained.' if n['retention'] is not None else
               f' With {S._pc(avoid)} saved, no level of demand retained is enough: three stores per city would cover their costs only when too busy.' if L.search(u,1,avoid,rider,fee)['pilot']<=fee else
               f' With {S._pc(avoid)} saved, even full retention is not enough.')
    text+=' ₹29 has not been tested on customers.'
    st.html(f'<div class="no-be"><b>Conditions for a ₹{fee} fee.</b> {text}</div>')

def _heatmap(u,retained,avoid,rider,ceiling):
    end=min(100,max(7,round(100*retained)+5))
    xs=list(range(end-7,end+1))               # eight columns stay readable on a phone
    ys=sorted({*range(60,101,5),round(100*avoid)})
    z=[[L.search(u,c/100,s/100,rider,ceiling)['fee'] for c in xs] for s in ys]
    st.html('<div class="no-h">Lowest fee by demand retained and closed-store saving (₹)</div>')
    cx,cy=[f'{c}%' for c in xs],[f'{s}%' for s in ys]
    fig=go.Figure(go.Heatmap(x=cx,y=cy,z=z,zmin=L.START,zmax=max(ceiling,L.START+1),colorscale=[[0,LOW],[1,HIGH]],xgap=2,ygap=2,showscale=False,hoverongaps=False,
        text=[['' if v is None else f'{v:.1f}' for v in row] for row in z],texttemplate='%{text}',textfont=dict(color=T.INK,size=12),
        hovertemplate='%{x} of demand retained · %{y} of closed-store cost saved<br><b>₹%{z:.2f}</b><extra></extra>'))
    fig.add_scatter(x=[f'{round(100*retained)}%'],y=[f'{round(100*avoid)}%'],mode='markers',marker=dict(symbol='square-open',size=26,color=T.VIOLET,line=dict(color=T.VIOLET,width=3)),hoverinfo='skip')
    fig.update_layout(meta='lowest fee',margin=dict(l=4,r=4,t=6,b=4))
    fig.update_xaxes(type='category',title_text='Demand retained at the fee',showgrid=False,tickangle=0,tickfont=dict(size=11),categoryorder='array',categoryarray=cx)
    fig.update_yaxes(type='category',title_text='Closed-store cost saved',showgrid=False,categoryorder='array',categoryarray=cy)
    show(fig,height=34*len(ys)+80)
    limit,city=L.workload_limit(u)
    note(f'Darker = lower fee. Outlined = your assumptions. Blank = no plan covers its costs up to {money(ceiling)}.'
         +(f' The fee can rise when more demand is retained: above {down(100*limit,1):.1f}%, three stores in {city} would pass their historical peak workload, so a fourth is needed.' if limit<1 else ''))
