import math
import re
import textwrap
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..model import PRESETS,CITIES
from ..scenario import (CASES,RECOMMENDED_PLAN,TODAY_PLAN,assumptions,base_of,describe_fee,describe_outlook,describe_stores,evaluate,
                        expected_baseline,factors,fee_basis,fee_needs,is_changed,is_custom,load_per_hour,needs_input,number,plan_of,rupees,same,totals)
from ..scenario import _pc
from ..scenario import run as calculate
from ..ui import caption_html,caption_row,cards,money,download,lakh,signed,steps,callout,note,table
from ..ui import kept as _v,kept_at as _at      # every control starts at its stored value
from ..explain import PRESET_HELP,PLAN_NAME,SIM_STEPS,SIM_GUIDE,INPUT_HELP
from ..charts import show
from ..resilience import outlooks
from ..sensitivity import STORE,Setting
from .adaptive import follow,panel
from .decision import decision_panel
from .lowest_fee import lowest_fee_panel
from .planning import VIEWS,risk_panel,screening_panel,workload_panel
from .. import theme as T

BETTER,WORSE=T.TEAL,T.CORAL     # validated diverging pair for "which setting matters most"
PERIODS=['Next 4 weeks (forecast)','Last 8 weeks (recorded)']
PERIOD_LABEL={PERIODS[0]:'Forecast period · 23 Nov – 20 Dec 2026 (28 nights)',PERIODS[1]:'Recorded period · 28 Sep – 22 Nov 2026 (56 nights)'}
SHORT='shortlist'          # saved plans for this browser session
MAX_PLANS=3
FEE_LOW,FEE_HIGH,FEE_STEP=0.0,60.0,0.1        # supported delivery fees, in rupees
PILOT_ROW,NOW_ROW='_pilot','_now'      # fixed rows of the saved-plan comparison; a user's plan name never contains '_'

def placeholder():
    """Starting share of demand retained at a fee without study data, in percent. It is the study's own planning assumption for ₹35, the
    same for every untested fee: no response curve is fitted between fees. The user can change it."""
    return round(100*float(assumptions('Expected').response35),2)

def render(df):
    base=base_of(df)
    _guide()
    with st.container(key='sim_split'):
        ctrl,res=st.columns([35,65],gap='medium')
    with res, st.container(key='sim_result'):
        top=st.container(key='sim_top')              # reserved before the settings, so results come first on phones too
        rest=st.container(key='sim_rest')
    with ctrl, st.container(key='no_panel_settings'):
        l,r=st.columns([1.25,1],vertical_alignment='center')
        l.html('<div class="no-cap"><b>Plan settings</b></div>')
        reset=r.empty()
        preset=st.selectbox('Starting plan',list(PRESETS),key='sim_preset',on_change=_start_over,**_at('sim_preset',PRESETS),format_func=PLAN_NAME.get,
                            help='A ready-made operating plan to start from. You can change everything below. '+PRESET_HELP[st.session_state.get('sim_preset',list(PRESETS)[0])])
        outlook=st.radio('Planning case',list(CASES),horizontal=True,key='sim_outlook',on_change=_case_opens,**_at('sim_outlook',CASES,'Expected'),
                         help=INPUT_HELP['outlook'])
        a=assumptions(outlook)
        keep0,avoid0=round(100*a.retention),round(100*a.avoidable)
        st.caption(describe_outlook(outlook))
        counts,fee=PRESETS[preset]
        start=plan_of(preset,counts,fee)             # the starting plan as offered; the selected plan below may differ from it
        reset.button('Reset',key='sim_reset',on_click=_reset(start),width='stretch',help='Puts every setting back to the starting plan. The planning case and the demand period stay as they are.')
        st.html('<div class="no-cap">Night stores per city (currently 4 each)</div>')
        grid=st.columns(2)
        sites=[grid[i%2].slider(c,1,4,key=preset+c,on_change=follow(STORE+c),help=INPUT_HELP['stores'],**_v(preset+c,int(k))) for i,(c,k) in enumerate(zip(CITIES,counts))]
        if st.checkbox('Keep the existing delivery-fee policy',key=preset+'fee',on_change=follow('fee'),help=INPUT_HELP['observed'],**_v(preset+'fee',fee is None)):
            fee=None
        else:
            fkey,ekey=preset+'flat',preset+'exact'
            wide,narrow=st.columns([1.9,1],vertical_alignment='bottom')
            fee=number(wide.slider('Delivery fee per order (₹)',FEE_LOW,FEE_HIGH,step=FEE_STEP,format='%.2f',key=fkey,on_change=follow('fee'),help=INPUT_HELP['fee'],**_v(fkey,float(fee or 0))))
            follows=st.session_state.get(ekey)!=fee   # the slider holds the fee; the box shows it and can set it
            if follows:
                st.session_state[ekey]=float(fee)
            narrow.number_input('Exact fee (₹)',FEE_LOW,FEE_HIGH,step=FEE_STEP,format='%.2f',key=ekey,on_change=_exact(fkey,ekey),help=INPUT_HELP['exact'],**({} if follows else _v(ekey,float(fee))))
        response=None
        if is_custom(fee):                       # no Stage 8 demand assumption for this fee: a labelled hypothetical share, never a fitted one
            rkey=preset+'resp'
            response=st.number_input(f'Demand retained at a {rupees(fee)} fee (%) · hypothetical',0.0,100.0,step=1.0,format='%g',key=rkey,on_change=follow('response'),
                                     help=INPUT_HELP['response'],**_v(rkey,placeholder()))/100
            callout(f'No study data shows how customers react to {rupees(fee)}. The result rests on the share above. It starts at {placeholder():g}%, the study’s planning '
                    'assumption for ₹35, as a placeholder for you to change. A step in the result next to ₹25 or ₹35 comes from this assumption, not from customers.',
                    'warn','Hypothetical, not validated')
        st.caption(f'**Basis: {fee_basis(fee)}.** {describe_fee(fee,outlook,response)}')
        rider=st.slider('Change in rider pay per order (₹)',-30,50,key=preset+'rider',on_change=follow('rider'),help=INPUT_HELP['rider'],**_v(preset+'rider',0))
        paid=st.empty()
        with st.expander('Advanced settings · change only with supporting evidence'):
            period=st.radio('Demand period',PERIODS,key='sim_period',**_at('sim_period',PERIODS),format_func=PERIOD_LABEL.get,help=INPUT_HELP['period'])
            closing=any(x<4 for x in sites)          # as in Stage 8, closure losses apply only in cities where a store closes
            kkey,akey=preset+outlook+('c' if closing else 'o')+'keep',preset+outlook+'avoid'
            keep=st.slider('Demand retained after store closures (%)',0,100,key=kkey,on_change=follow('keep'),help=INPUT_HELP['keep'],**_v(kkey,keep0 if closing else 100))/100
            avoid=st.slider('Closed-store cost saved (%)',0,100,key=akey,on_change=follow('avoid'),help=INPUT_HELP['avoid'],**_v(akey,avoid0))/100
            basket=st.slider('Average order value change (%)',-40,50,key=preset+'basket',on_change=follow('basket'),help=INPUT_HELP['basket'],**_v(preset+'basket',0))/100+1
            discount=st.slider('Extra discount per order (₹)',0,150,key=preset+'disc',on_change=follow('discount'),help=INPUT_HELP['discount'],**_v(preset+'disc',0))
            hours=st.slider('Hours open from midnight',1,4,key=preset+'hours',on_change=follow('hours'),help=INPUT_HELP['hours'],**_v(preset+'hours',4))
        with st.expander('Plan definitions'):
            st.markdown('\n'.join(f'- **{PLAN_NAME[k]}** — {v}' for k,v in PRESET_HELP.items()))
    forecast=period==PERIODS[0]
    days=28 if forecast else 56
    n=a.demand if forecast else base.orders.sum()
    plan=plan_of(preset,sites,fee,rider,basket,discount,hours,response)
    _rider_pay(paid,base,rider,float(a.extra) if is_changed(plan) else 0,outlook)
    more=st.container(key='sim_more')
    # Everything that belongs to this result besides the plan itself, so that a saved plan can be opened exactly as it was
    risk=[st.session_state.get(k,0) if st.session_state.get('sim_view')==VIEWS[2] else 0 for k in ('risk_loss','risk_cost')]
    changed=lambda v,usual:None if round(100*v)==usual else v
    settings=dict(outlook=outlook,forecast=forecast,keep=changed(keep,keep0) if closing else None,avoid=changed(avoid,avoid0) if closing else None,loss=risk[0],cost=risk[1])
    def run(p=plan,**k):
        return calculate(base,p,outlook,forecast=forecast,**(dict(volume=n,keep=keep,avoid=avoid)|k))
    applied=factors(plan,outlook,keep,avoid)
    t=run()
    x=totals(t)
    b,s,i=x['baseline'],x['scenario'],x['improvement']
    stress=[]
    for factor in [.9,1,1.1]:
        s_=run(volume=n*factor)
        stress.append({'Demand':f'{factor:.0%}',**s_[['baseline','scenario','improvement']].sum().round(2).to_dict()})
    span=f'{days} nights'
    # Stage 8 measures every improvement from the Expected baseline (28 nights), whatever the outlook
    since=expected_baseline(base) if forecast else None
    # The starting plan as offered, in the same case, demand and period as the selected plan
    begin=calculate(base,start,outlook,volume=n,forecast=forecast).scenario.sum()
    edits=_edits(plan,start,keep,avoid,keep0 if closing else 100,avoid0,response)
    orders,even=x['orders'],x['break_even']
    with top:
        d=s-begin
        flat=lambda v:'₹0' if abs(v)<0.5 else signed(v)
        sign=lambda v:'z' if abs(v)<0.5 else 'p' if v>0 else 'n'
        cards([('Current operation',lakh(b)),('Selected plan',lakh(s)),('Change vs current',flat(i)),('Change vs starting plan',flat(d))],
              f'sim_a1{sign(b)}_a2{sign(s)}_a3{sign(i)}_a4{sign(d)}',
              head=caption_html(f'{sum(sites)} stores ({describe_stores(sites)}), {"existing delivery-fee policy" if fee is None else f"{rupees(fee)} delivery fee"}',f'Simulated · {outlook} case · {span} · {n:,.0f} orders of demand',
                                f'Changed from the starting plan: {", ".join(edits)}.' if edits else 'No changes from the starting plan.'))
        _break_even(x)
    with rest:
        with st.container(key='no_panel_sensitivity'):
            panel(Setting(base,plan,outlook,forecast,keep if closing else st.session_state.get(preset+outlook+'ckeep',keep0)/100,avoid,*risk),span,base.riders.sum()/base.orders.sum())
        # Plain-English verdict, built only from the figures above
        if abs(i)<0.5:
            tone,head,msg='info','No change from the current operation',f'{lakh(s)} over {span}. Change the stores or the fee to compare.'
        elif s>=0 and i>0 and is_custom(fee):
            tone,head,msg='warn','Positive only under a hypothetical assumption',f'{lakh(b)} today → {signed(s)} with your plan, over {span} (simulated).'
        elif s>=0 and i>0:
            tone,head,msg='good','Positive contribution under these assumptions',f'{lakh(b)} today → {signed(s)} with your plan, over {span} (simulated).'
        elif i>0:
            tone,head,msg='warn','Improved, but contribution remains negative',f'Loss cut by {lakh(i)}; still {lakh(s)} over {span}.'
        else:
            tone,head,msg='bad','Below the current operation',f'Contribution falls by {lakh(-i)} to {lakh(s)} over {span}.'
        if s>=0 and abs(i)>=0.5:
            msg+=' It confirms the calculation, not that stores, riders and customers would cope: that needs a pilot.'
        flagged,beyond=x['above_peak'],x['beyond_highest']
        if flagged:
            msg+=(f' Watch: in the busiest hour, stores in {", ".join(flagged)} would go above their historical peak workload'
                  +(f', and {", ".join(beyond)} above the highest hour ever recorded' if beyond else '')
                  +f'. Each open store would average {load_per_hour(t,plan,days):.1f} orders an hour, against {n/(16*days*4):.1f} today. '
                  'Check store capacity.')
        if is_custom(fee):
            msg+=f' Rests on the hypothetical assumption that {_pc(response)} of orders stay at {rupees(fee)}. This is not a recommendation.'
        callout(msg,tone,head)
        with st.container(key='no_panel_plans'):
            caption_row('Contribution by plan',f'{outlook} case · {span} · same starting demand')
            _by_plan(base,start,outlook,n,forecast,b,begin,s)
    with more:
        l,r=st.columns(2,gap='small')
        with l, st.container(key='no_panel_values',height='stretch'):
            _values(base,plan,applied,a,closing,keep,avoid,outlook)
        with r, st.container(key='no_panel_cases',height='stretch'):
            if forecast:
                _outlooks(base,plan,outlook)
            if forecast and outlook!='Expected':
                st.html(f'<div class="no-be"><b>Change vs current operation at Expected demand: {signed(s-since.sum())}.</b> This compares '
                        f'your {outlook} result with the current operation at Expected demand ({lakh(since.sum())}), so it also includes the change in '
                        'demand. The “Change vs current” card above uses the same case for both.</div>')
            _versus(base,plan,outlook,n,forecast,s,flagged)
            if is_custom(fee):
                _fee_needs(base,plan,outlook,forecast,n,keep,avoid)
        _save_box(plan,settings)
    lowest_fee_panel(base)
    st.divider()
    view=st.radio('Detailed analysis',VIEWS,horizontal=True,key='sim_view',**_at('sim_view',VIEWS),help=INPUT_HELP['view'])
    if view==VIEWS[1]:
        workload_panel(t,hours,outlook)
        return
    if view==VIEWS[2]:
        risk_panel(run,x,plan,outlook,applied,span)
        return
    if view==VIEWS[3]:
        screening_panel(base,load)
        return
    if view==VIEWS[4]:
        decision_panel(base,load,_saved(),describe)
        return
    l,r=st.columns(2,gap='large')
    with l:
        st.subheader('Sensitivity by setting')
        _levers(run,plan,n,keep,avoid,s,span)
    with r:
        worst=t.loc[t.scenario.idxmin()]
        st.subheader(f'Contribution by city: {worst.city} is lowest' if len(t) else 'Contribution by city')
        fig=go.Figure([go.Bar(name='Current operation',x=t.city,y=t.baseline,marker=dict(color=T.REFERENCE,cornerradius=3),
                              customdata=[money(v,0) for v in t.baseline],hovertemplate='<b>%{x}</b> · current operation<br>%{customdata}<extra></extra>'),
                       go.Bar(name='Selected plan',x=t.city,y=t.scenario,marker=dict(color=T.NAVY,cornerradius=3),
                              customdata=[money(v,0) for v in t.scenario],hovertemplate='<b>%{x}</b> · selected plan<br>%{customdata}<extra></extra>')])
        fig.update_layout(barmode='group')
        fig.update_yaxes(title_text=f'Contribution over {span} (₹)',tickformat=',~r')
        fig.update_xaxes(type='category')
        show(fig,height=320,legend=True)
        note('Grey = current operation. Navy = selected plan. Below zero = loss.','Interpretation')
    st.caption('Simulated, not a prediction. Simplifications: shorter hours keep the share of orders recorded in those hours; '
               'open stores keep their full nightly cost; discounts and order-value changes do not change the number of orders; '
               'break-even assumes the same mix of cities.')
    with st.expander('City detail and demand stress test'):
        detail=t.drop(columns=['highest_recorded','beyond_peak'])
        if forecast and outlook!='Expected':
            detail.insert(detail.columns.get_loc('improvement')+1,'Change vs current operation at Expected demand (₹)',t.scenario-t.city.map(since))
        st.dataframe(detail.round(2).rename(columns={'city':'City','stores':'Stores','orders':'Orders','baseline':'Current operation (₹)',
                     'scenario':'Selected plan (₹)','improvement':'Change (₹)','fixed':'Store costs (₹)','variable':'Contribution before store costs (₹)',
                     'orders_per_store_hour':'Orders per store-hour','busiest_hour':'Orders in the busiest hour, per store','p95_per_hour':'Historical peak workload (busiest 5% of past store-hours)',
                     'exceeds_p95':'Above historical peak workload'}),hide_index=True)
        st.caption('Same settings at 90%, 100% and 110% of demand.')
        st.dataframe(pd.DataFrame(stress).rename(columns={'baseline':'Current operation (₹)','scenario':'Selected plan (₹)','improvement':'Change (₹)'}),hide_index=True)
    download(t.assign(improvement_compared_with='Today, same outlook',
                      improvement_vs_expected_baseline=t.scenario-t.city.map(since) if forecast else None,outlook=outlook,period=PERIOD_LABEL[period],days=days,demand=n,fee='Observed' if fee is None else fee,fee_basis=fee_basis(fee),
                      retention=[applied['retention'] if c<4 else 1 for c in sites],basket_factor=basket,extra_discount=discount,
                      rider_delta=rider,hours=hours,avoidability=avoid,policy_factor=applied['policy_factor'],
                      price_response=applied['price_response'],service_retention=applied['service_retention'],
                      extra_cost_per_order=applied['extra_cost'],network_break_even_orders=x['break_even']),'scenario')


def _guide():
    """First-time guide: how the result is built, what each setting means and what the result cannot show."""
    with st.expander('Simulator guide'):
        steps(SIM_STEPS)
        st.markdown('**Orders** = demand × effect of the fee × demand retained after closures and slower delivery.  \n'
                    '**Contribution** = orders × (commission + delivery fee − rider pay − packaging − extra costs) − night store costs.')
        table(['Setting','Definition','<span class="l">Trade-off</span>'],
              [[f'<b>{a}</b>',b,f'<span class="l">{c}</span>'] for a,b,c in SIM_GUIDE])
        table(['Planning case','Assumptions'],[[f'<b>{k}</b>',describe_outlook(k)] for k in CASES])
        note('A positive result shows that income would cover costs under these assumptions. It does not show that the open stores have the '
             'space, pickers and riders for the extra orders, or that customers would accept the fee. Check workload under “Detailed analysis”, '
             'then run a pilot.','A positive result does not confirm feasibility')


def _edits(plan,start,keep,avoid,keep0,avoid0,response):
    """What the user changed from the starting plan, in words. Empty when the selected plan is the starting plan."""
    t=[]
    if plan['sites']!=start['sites']:
        t.append(f'{sum(plan["sites"])} stores instead of {sum(start["sites"])}' if sum(plan['sites'])!=sum(start['sites']) else 'stores per city')
    if plan['fee']!=start['fee']:
        t.append('existing delivery-fee policy' if plan['fee'] is None else f'{rupees(plan["fee"])} fee'+(f' with {_pc(response)} of demand retained' if response is not None else ''))
    if plan['rider']:
        t.append(f'rider pay {signed(plan["rider"],lambda v:money(v,0))} per order')
    if plan['basket']!=1:
        t.append(f'order value {plan["basket"]-1:+.0%}'.replace('-','−'))
    if plan['discount']:
        t.append(f'₹{plan["discount"]} extra discount')
    if plan['hours']<4:
        t.append(f'open until {plan["hours"]} am')
    if round(100*keep)!=keep0:
        t.append(f'{keep:.0%} of demand retained after closures')
    if round(100*avoid)!=avoid0:
        t.append(f'{avoid:.0%} of closed-store cost saved')
    return t


def _rider_pay(place,base,change,extra,outlook):
    """Recorded rider pay, the change made with the slider and the total. Extra service cost of a planning case is never called rider pay."""
    paid=base.riders.sum()/base.orders.sum()
    whole=lambda v:money(v,0 if abs(v-round(v))<.005 else 2)
    sum_=(f'{whole(paid)} base, no change = <b>{whole(paid)} per order</b>' if not change else
          f'{whole(paid)} base {"+" if change>0 else "−"} {whole(abs(change))} {"extra" if change>0 else "reduction"} = <b>{whole(paid+change)} per order</b>')
    place.html(f'<div class="no-cost">Rider pay: {sum_}'
               +(f'<br>The {outlook} case also adds {whole(extra)} of service cost per order. It is counted once, apart from rider pay.' if extra else '')+'</div>')


def _by_plan(base,start,outlook,n,forecast,current,begin,selected):
    """Current operation, starting plan, recommended plan and selected plan on one zero line. Every bar uses the same case, demand and period."""
    rows=[('Current operation',current,T.REFERENCE)]
    if not same(start,TODAY_PLAN):
        rows.append(('Starting plan',begin,T.TEAL if begin>=0 else T.CORAL))
    if not same(start,RECOMMENDED_PLAN):
        x=calculate(base,RECOMMENDED_PLAN,outlook,volume=n,forecast=forecast).scenario.sum()
        rows.append(('Recommended plan',x,T.TEAL if x>=0 else T.CORAL))
    rows.append(('<b>Selected plan</b>',selected,T.TEAL if selected>=0 else T.CORAL))
    full=[signed(v,lambda z:money(z,0)) for _,v,_ in rows]
    fig=go.Figure(go.Bar(y=[r[0] for r in rows],x=[float(r[1]) for r in rows],orientation='h',width=.5,marker=dict(color=[r[2] for r in rows],cornerradius=3),
                         customdata=full,hovertemplate='<b>%{y}</b><br>%{customdata}<extra></extra>'))
    for (name,v,_),text in zip(rows,full):       # figures in one column on the right, so none is cut off by a long bar
        fig.add_annotation(xref='paper',x=1,y=name,text=f'<b>{text}</b>',showarrow=False,xanchor='right',xshift=92,
                           font=dict(size=14,color=T.INK if name=='Current operation' else T.TEAL if v>=0 else T.RED))
    fig.update_layout(meta='contribution by plan',bargap=.3)
    fig.update_xaxes(tickvals=[0],ticktext=['0'],side='top',zeroline=True,zerolinecolor='#778D9A',zerolinewidth=1.4,showgrid=False,linewidth=0)
    fig.update_yaxes(type='category',autorange='reversed',showgrid=False,ticksuffix='  ',tickfont=dict(color=T.INK,size=13))
    fig.update_layout(margin=dict(l=4,r=96,t=20,b=2))
    show(fig,height=40*len(rows)+34)


def _values(base,plan,applied,a,closing,keep,avoid,outlook):
    """Original, adjusted and effective value of every setting. Rider expenditure and the extra service cost of a case stay apart."""
    n=base.orders.sum()
    each=lambda col:base[col].sum()/n
    rupees=lambda v:money(v,0 if abs(v-round(v))<.005 else 2)
    move=lambda v:'—' if abs(v)<.005 else signed(v,rupees)
    share=lambda v:f'{100*v:.1f}%'.replace('.0%','%')
    points=lambda v:'—' if abs(v)<.0005 else f'{100*v:+.1f} pts'.replace('.0 ',' ').replace('-','−')
    count=lambda v:'—' if not v else f'{v:+d}'.replace('-','−')
    rows=[('Rider expenditure per order',rupees(each('riders')),move(plan['rider']),rupees(each('riders')+plan['rider']))]
    if applied['extra_cost']:
        rows.append((f'Extra service cost per order ({outlook} case)',rupees(0),move(applied['extra_cost']),rupees(applied['extra_cost'])))
    fee,basket=each('fees'),each('gmv')
    rows+=[('Average delivery fee per order',rupees(fee),'—' if plan['fee'] is None else move(plan['fee']-fee),rupees(fee if plan['fee'] is None else plan['fee'])),
           ('Average order value',rupees(basket),move(basket*(plan['basket']-1)),rupees(basket*plan['basket'])),
           ('Average discount per order',rupees(each('discounts')),move(plan['discount']),rupees(each('discounts')+plan['discount'])),
           ('Night stores','16',count(sum(plan['sites'])-16),str(sum(plan['sites']))),('Hours open','4',count(plan['hours']-4),str(plan['hours']))]
    if closing:
        rows+=[('Demand retained after closures',share(a.retention),points(keep-a.retention),share(keep)),('Closed-store cost saved',share(a.avoidable),points(avoid-a.avoidable),share(avoid))]
    st.html('<div class="no-h">Original, adjusted and effective values</div>')
    table(['Setting','Original','Adjustment','Effective'],[[f'<div style="white-space:normal">{k}</div>',f'<span class="n">{o}</span>',c,f'<b>{e}</b>'] for k,o,c,e in rows],cls='values')
    st.caption('Original = recorded average, or what the planning case assumes for the last two. A selected fee replaces the recorded average fee.')


def _outlooks(base,plan,current):
    """Same plan under all three outlooks (each with its own full set of Stage 8 assumptions)."""
    body=''
    for name in CASES:
        x=calculate(base,plan,name).scenario.sum()
        body+=(f'<div class="{"on" if name==current else ""}"><small>{name} · demand {assumptions(name).demand:,.0f}</small>'
               f'<b class="{"pos" if x>=0 else "neg"}">{signed(x)}</b></div>')
    st.html(f'<div class="no-h">Selected plan by planning case · 28 nights at forecast demand</div><div class="no-strip">{body}</div>')


def _versus(base,plan,outlook,n,forecast,s,flagged):
    if same(plan,RECOMMENDED_PLAN):
        st.html('<div class="no-be"><b>This is the recommended plan.</b> Change stores or fee to compare.</div>')
        return
    x=calculate(base,RECOMMENDED_PLAN,outlook,volume=n,forecast=forecast).scenario.sum()
    gap=s-x
    word='more' if gap>0 else 'less'
    st.html(f'<div class="no-be"><b>Compared with the recommended plan</b> (3 stores per city, ₹35), same case: '
            f'its projected contribution is <span style="white-space:nowrap">{signed(x)}</span>; yours is {lakh(abs(gap))} {word}.'
            +(' Your stores would also be busier: check the warning above.' if gap>0 and flagged else '')
            +'</div>')


def _pct(v):
    """One decimal, rounded up, so that keeping the share shown is always enough."""
    return f'{math.ceil(round(v*1000,6))/10:.1f}%'


def _fee_needs(base,plan,outlook,forecast,n,keep,avoid):
    """What an untested fee would need. Worked out from costs and demand, so it needs no guess about customers."""
    fee=plan['fee']
    x=fee_needs(base,plan,outlook,volume=n,forecast=forecast,keep=keep,avoid=avoid)
    def say(need):
        share,status=need
        return {'ok':lambda:f'<b>{_pct(share)}</b> of orders must stay',
                'over':lambda:f'<b>Not possible</b>: it would take {_pct(share)} of orders',
                'met':lambda:'<b>Reached</b> even with no orders',
                'no orders':lambda:'<b>Not possible</b>: this plan has no orders',
                'loss per order':lambda:'<b>Not possible</b>: each order costs more than it earns, before store costs'}[status]()
    st.html(f'<div class="no-be"><b>Requirements for a {rupees(fee)} fee</b> · {outlook} case'
            f'<br>To break even: {say(x["break_even"])}.'
            f'<br>To match the ₹35 reference plan, 3 stores per city ({signed(x["reference"])}): {say(x["match"])}.'
            '<br>Calculated from your settings. It shows what the fee needs, not what customers will do.</div>')


def _break_even(x):
    """One bar: projected orders, the break-even marker and the gap between them, as a number and as a share."""
    o,be,s=x['orders'],x['break_even'],x['scenario']
    if be is None:
        st.html('<div class="no-orders"><div class="r"><span>Projected orders<b>'+f'{o:,.0f}'+'</b></span><span>Break-even orders<b>Not reachable</b></span></div>'
                '<p>Break-even: not reachable. '+('Each order costs more than it earns, before store costs, so more orders increase the loss.' if o>0 else 'This plan has no orders.')+'</p></div>')
        return
    top=max(o,be)*1.12
    gap=max(o-be,0) if s>=0 else o-be             # break-even is a whole order, so a plan just above zero has no shortfall
    side,word=('pos','above') if gap>=0 else ('neg','below')
    share=f'{o/be-1:+.1%}'.replace('-','−')
    st.html(f'<div class="no-orders"><div class="r"><span>Projected orders<b>{o:,.0f}</b></span><span>Break-even orders<b>{be:,}</b></span>'
            f'<span>{"Order surplus" if gap>=0 else "Order shortfall"}<b class="{side}">{abs(gap):,.0f} <small>({share})</small></b></span></div>'
            f'<div class="track" role="img" aria-label="{o:,.0f} projected orders, {be:,} needed to break even"><i class="{side}" style="width:{100*o/top:.2f}%"></i><u style="left:{100*be/top:.2f}%"></u></div>'
            f'<div class="at"><span style="left:{100*be/top:.2f}%">Break-even {be:,}</span></div>'
            f'<p>The selected plan projects {abs(gap):,.0f} orders {word} break-even.</p></div>')


def _levers(run,plan,n,keep,avoid,s,span):
    """One-at-a-time sensitivity: move each setting a fixed step, keep the rest, re-run the same calculation."""
    fee,basket,rider,discount,hours,response=(plan[k] for k in ('fee','basket','rider','discount','hours','response'))
    L=[('Demand 10% lower / higher',dict(volume=n*.9),dict(volume=n*1.1))]
    assumed=''
    if fee is not None:                      # another fee is shown only when Stage 8 has an assumption for it
        near=[number(f) for f in (fee-10,fee+10) if f>=0]
        known=[f for f in near if not is_custom(f)]
        if known:
            L.append((f'Fee changed to {" / ".join(map(rupees,known))}',*[dict(fee=f,response=None) for f in known],*[None]*(2-len(known))))
        left_out=[rupees(f) for f in near if is_custom(f)]
        assumed=f' {" and ".join(left_out)} {"are" if len(left_out)>1 else "is"} left out: not tested, so there is no basis for a bar.' if left_out else ''
    if response is not None:
        L.append((f'Demand retained at {rupees(fee)} ±5 points',dict(response=max(response-.05,0)),dict(response=min(response+.05,1))))
    L+=[('Rider pay ₹5 higher / lower',dict(rider=rider+5),dict(rider=rider-5)),
        ('Average order value 10% lower / higher',dict(basket=basket-.1),dict(basket=basket+.1)),
        ('Discount ₹10 more / less',dict(discount=discount+10),dict(discount=max(discount-10,0)))]
    if hours>1:
        L.append(('Close one hour earlier',dict(hours=hours-1),None))
    if any(x<4 for x in plan['sites']):
        L+=[('Kept after closures ±10 points',dict(keep=max(keep-.1,0)),dict(keep=min(keep+.1,1))),
            ('Closed-store saving ±10 points',dict(avoid=max(avoid-.1,0)),dict(avoid=min(avoid+.1,1)))]
    def go_(k):
        if k is None:
            return 0.0
        change={a:v for a,v in k.items() if a in plan}
        return run(dict(plan,**change),**{a:v for a,v in k.items() if a not in plan}).scenario.sum()-s
    rows=[]
    for name,lo,hi in L:
        a,b_=go_(lo),go_(hi)
        rows.append((name,min(a,b_,0),max(a,b_,0)))
    rows.sort(key=lambda r:r[2]-r[1])
    names=['<br>'.join(textwrap.wrap(r[0],22)) for r in rows]      # two short lines leave room for the bars on phones
    fig=go.Figure([
        go.Bar(name='Worse',y=names,x=[r[1] for r in rows],orientation='h',marker=dict(color=WORSE,cornerradius=3),
               text=[signed(r[1]) if r[1]<0 else '' for r in rows],textposition='outside',textfont=dict(color=T.INK,size=12),cliponaxis=False,
               customdata=[signed(r[1]) for r in rows],hovertemplate='<b>%{y}</b><br>Worse: %{customdata}<extra></extra>'),
        go.Bar(name='Better',y=names,x=[r[2] for r in rows],orientation='h',marker=dict(color=BETTER,cornerradius=3),
               text=[signed(r[2]) if r[2]>0 else '' for r in rows],textposition='outside',textfont=dict(color=T.INK,size=12),cliponaxis=False,
               customdata=[signed(r[2]) for r in rows],hovertemplate='<b>%{y}</b><br>Better: %{customdata}<extra></extra>')])
    lim=max(1,max(max(-r[1],r[2]) for r in rows))*2.4
    fig.update_layout(barmode='overlay',bargap=0.35)
    fig.update_xaxes(range=[-lim,lim],title_text=f'Change over {span}',showticklabels=False,
                     zeroline=True,zerolinecolor='#9AA8B8',showgrid=False)
    fig.update_yaxes(type='category',showgrid=False,tickfont=dict(color=T.INK))
    show(fig,height=max(260,48*len(rows)+80),legend=True)
    top=rows[-1]
    note(f'Largest effect: <b>{top[0].lower()}</b> ({signed(top[1])} to {signed(top[2])}). Each bar changes one '
         'setting by the amount shown; everything else stays as you set it.'+assumed,'Interpretation')


# ---------- Plan shortlist (shared with the Executive Overview) ----------

def describe(p):
    """Plain-English set-up, e.g. '12 stores (3 per city) · ₹35 fee · rider pay +₹5'."""
    t=[f'{sum(p["sites"])} stores ({describe_stores(p["sites"])})',
       'existing delivery-fee policy' if p['fee'] is None else f'{rupees(p["fee"])} fee'
       +('' if is_custom(p['fee']) else ' (planning assumption)' if p['fee']==35 else ' (tested on customers)')]
    if p.get('response') is not None:
        t.append(f'{_pc(p["response"])} of demand retained at this fee (hypothetical, not validated)')
    if p['rider']:
        t.append(f'rider pay {"+" if p["rider"]>0 else "−"}₹{abs(p["rider"])}')
    if p['basket']!=1:
        t.append(f'order value {p["basket"]-1:+.0%}')
    if p['discount']:
        t.append(f'+₹{p["discount"]} discount')
    if p['hours']<4:
        t.append(f'open until {p["hours"]} am')
    return ' · '.join(t)

def _saved():
    return st.session_state.setdefault(SHORT,[])

OWN=dict(outlook='Expected',forecast=True,keep=None,avoid=None,loss=0,cost=0)      # settings of a plan saved without changes

def own(p):
    """The settings a plan was saved with, besides stores, fee and cost: case, period, stated assumptions and service risk."""
    return {**OWN,**p.get('settings',{})}

def stated(p):
    """Settings that make a saved result differ from the four standard cases; empty if none. The case alone is no difference: all are compared."""
    q=own(p)
    return q if any(q[k]!=OWN[k] for k in ('forecast','keep','avoid','loss','cost')) else {}

def as_saved(base,p):
    """Totals of a plan exactly as it was saved, on its own case, period and assumptions."""
    q=own(p)
    return totals(calculate(base,p,q['outlook'],forecast=q['forecast'],keep=q['keep'],avoid=q['avoid'],loss=q['loss']/100,cost=float(q['cost'])))

def describe_own(p):
    q=own(p)
    t=[f'{q["outlook"]} case','28 nights at forecast demand' if q['forecast'] else '56 recorded nights']
    if q['keep'] is not None:
        t.append(f'{q["keep"]:.0%} of demand retained after closures')
    if q['avoid'] is not None:
        t.append(f'{q["avoid"]:.0%} of closed-store cost saved')
    if q['loss']:
        t.append(f'{q["loss"]}% further orders lost to poor service')
    if q['cost']:
        t.append(f'₹{q["cost"]} further cost per order')
    return ' · '.join(t)

def _named(plans):
    """The name typed by the user, limited to plain characters, or the next free 'Plan A'. Returns (name, problem)."""
    name=' '.join(re.sub(r'[^\w .,()%₹+-]|_','',str(st.session_state.get('sim_name') or '')).split()).lstrip('+-. ')[:16].strip()
    used={q['name'].lower() for q in plans}
    if name.lower() in used|{'current operation','recommended','recommended pilot','fewer stores','trade-off option'}:
        return None,f'“{name}” is already in use. Choose another name.'
    return name or next(f'Plan {x}' for x in 'ABCD' if f'plan {x}'.lower() not in used),''

def _add(p,settings=None,go=False):
    def f():
        plans=_saved()
        if needs_input(p):
            st.toast(f'Enter how many orders stay at {rupees(p["fee"])} first.')
            return
        new=dict(p,settings=settings or dict(OWN))
        for q in plans+[dict(RECOMMENDED_PLAN,name='the recommended plan'),dict(TODAY_PLAN,name='the current operation')]:
            if same(p,q) and stated(new)==stated(q):
                st.toast(f'Already in the comparison as {q["name"]}.')
                if go:
                    _show(q['name'] if q in plans else None)
                return
        if len(plans)>=MAX_PLANS:
            st.toast(f'Shortlist is full ({MAX_PLANS} plans). Remove one on the Executive Overview.')
            return
        name,problem=_named(plans)
        if problem:
            st.toast(problem)
            return
        plans.append(dict(new,name=name))
        st.session_state['sim_name']=''
        st.session_state['ov_tab'],st.session_state['ov_plan']='saved',name
        st.toast(f'Saved as {name}. Compare it on the Executive Overview.')
        if go:
            _show(name)
    return f

def _show(name=None):
    """Open the saved-plan comparison on the Overview, with one plan selected."""
    st.session_state['ov_tab'],st.session_state['ov_plan']='saved',name or PILOT_ROW
    st.session_state['nav']='Executive Overview'

def _remove(name):
    def f():
        st.session_state[SHORT]=[q for q in _saved() if q['name']!=name]
    return f

def _fill(p):
    """Puts plan p into the settings of its starting plan and clears that starting plan's old positions first."""
    pre=p['preset']
    for k in [k for k in st.session_state if isinstance(k,str) and k.startswith(pre)]:
        del st.session_state[k]
    for c,x in zip(CITIES,p['sites']):
        st.session_state[pre+c]=x
    st.session_state[pre+'fee']=p['fee'] is None
    if p['fee'] is not None:
        st.session_state[pre+'flat']=float(p['fee'])
    st.session_state[pre+'resp']=placeholder() if p.get('response') is None else round(100*p['response'],4)
    st.session_state[pre+'rider']=p['rider']
    st.session_state[pre+'basket']=round((p['basket']-1)*100)
    st.session_state[pre+'disc']=p['discount']
    st.session_state[pre+'hours']=p['hours']
    _assumed(pre)

def _assumed(pre):
    """Closure assumptions of every planning case, stated outright: the browser would keep the old position of a slider that is only cleared."""
    for o in CASES:
        a=assumptions(o)
        st.session_state[pre+o+'ckeep'],st.session_state[pre+o+'okeep'],st.session_state[pre+o+'avoid']=round(100*a.retention),100,round(100*a.avoidable)

def _case_opens():
    """on_change of the planning case: it always opens with its own stated assumptions."""
    _assumed(st.session_state.get('sim_preset',list(PRESETS)[0]))

def _reset(p):
    """Callback: back to the starting plan as offered. Planning case, demand period and open view stay."""
    def f():
        _fill(p)
        st.session_state['risk_loss']=st.session_state['risk_cost']=0
    return f

def _start_over():
    """on_change of the starting plan: it always opens as offered, even if its settings were changed earlier."""
    pre=st.session_state['sim_preset']
    _fill(plan_of(pre,*PRESETS[pre]))

def _exact(fkey,ekey):
    """on_change of the exact fee: the slider takes the value typed, and the chart shows the fee."""
    def f():
        st.session_state[fkey]=float(number(st.session_state[ekey]))
        follow('fee')()
    return f

def load(p,view=VIEWS[0]):
    """Callback: open the Simulator with a copy of plan p, on the case, period and assumptions it was saved with."""
    def f():
        pre,q=p['preset'],own(p)
        _fill(p)
        st.session_state['sim_preset']=pre
        st.session_state['sim_outlook']=q['outlook']
        st.session_state['sim_period']=PERIODS[0 if q['forecast'] else 1]
        for k,name in (('keep','ckeep'),('avoid','avoid')):
            if q[k] is not None:
                st.session_state[pre+q['outlook']+name]=round(100*q[k])
        st.session_state['sim_view']=view
        st.session_state['risk_loss'],st.session_state['risk_cost']=q['loss'],q['cost']
        if q['loss'] or q['cost']:                 # the service-risk settings live in their own view
            st.session_state['sim_view']=VIEWS[2]
        st.session_state['nav']='Interactive Decision Simulator'
    return f

def _to_overview():
    _show(_saved()[-1]['name'] if _saved() else None)

def _save_box(p,settings):
    plans=_saved()
    blocked=len(plans)>=MAX_PLANS or needs_input(p)
    with st.container(key='no_panel_save'):
        l,a,b,c=st.columns([1.5,1.5,1,1],vertical_alignment='center')
        l.text_input('Plan name',key='sim_name',max_chars=16,placeholder='Plan name (optional)',label_visibility='collapsed')
        a.button('Save and compare on Overview  →',type='primary',on_click=_add(p,settings,True),disabled=blocked,key='sim_save_go',width='stretch',
                 help='Saves every setting shown, then opens the saved-plan comparison. The recommended pilot stays fixed.')
        b.button('Save to shortlist',on_click=_add(p,settings),disabled=blocked,key='sim_save_btn',width='stretch',
                 help='Saves every setting shown and stays on this page. The Overview re-checks the plan in all cases.')
        if plans:
            c.button(f'Compare {len(plans)} saved',on_click=_to_overview,key='sim_compare_btn',width='stretch')
        else:
            c.caption(f'Up to {MAX_PLANS} plans.')

def shortlist_panel(df):
    """Executive Overview: the current operation, the recommended plan and saved plans, worked out the same way."""
    base=base_of(df)
    plans=_saved()
    rows=[dict(TODAY_PLAN,name='Current operation',tag=''),dict(RECOMMENDED_PLAN,name='Recommended',tag='★ ')]+[dict(q,tag='') for q in plans]
    res=[evaluate(base,q) for q in rows]
    since=expected_baseline(base).sum()
    # Only plans whose fee has a Stage 8 basis are ranked; a user's own fee assumption never wins a comparison
    ranked=[i for i in range(1,len(rows)) if not is_custom(rows[i]['fee'])]
    best=max(ranked,key=lambda i:res[i]['Expected']['scenario'])
    safe=max(ranked,key=lambda i:res[i]['Cautious']['scenario'])
    def cell(x,win=False,first=False):
        v=x['scenario']
        c='pos' if v>=0 else 'neg'
        return (f'<span class="{c}">{"<b>" if win else ""}{signed(v)}{"</b>" if win else ""}</span>'
                +('' if first else f'<br><small style="white-space:nowrap">{signed(x["improvement"])} vs current</small>'))
    now=res[0]['load']
    body=[]
    for i,(q,x) in enumerate(zip(rows,res)):
        body.append([f'<b>{q["tag"]}{q["name"]}</b>',describe(q),cell(x['Cautious'],i==safe and len(ranked)>1,i==0),
                     cell(x['Expected'],i==best and len(ranked)>1,i==0),cell(x['Optimistic'],first=i==0),
                     f'{x["load"]:.1f}'+('' if i==0 else f' ({x["load"]/now-1:+.0%})')])
    table(['Plan','Operating plan','Cautious','Expected','Optimistic','Orders per store per hour'],body)
    unranked=[rows[i] for i in range(1,len(rows)) if i not in ranked]
    aside=' '.join(f'<b>{q["name"]}</b> is not ranked: its result rests on a hypothetical assumption about {rupees(q["fee"])}, which has not been '
                   'validated.' for q in unranked)
    if len(ranked)>1:
        b,sf=rows[best],rows[safe]
        msg=(f'<b>{b["name"]}</b> has the highest projected contribution in the Expected case ({signed(res[best]["Expected"]["scenario"])})'
             +(f' and also holds up best if demand is weak ({signed(res[safe]["Cautious"]["scenario"])}).' if best==safe else
               f'. <b>{sf["name"]}</b> holds up best if demand is weak ({signed(res[safe]["Cautious"]["scenario"])}).'))
        busy=res[best]['Expected']['above_peak']
        if busy:
            msg+=(f' But stores in {", ".join(busy)} would go above their historical peak workload (on average {res[best]["load"]:.1f} orders an hour per '
                  f'store, against {now:.1f} today): check store capacity before choosing it.')
        callout(msg+(' '+aside if aside else ''),'info','Summary')
    elif unranked:
        callout(aside+' The recommended plan stays the reference.','info','Summary')
    else:
        st.caption('Build your own plan in the Simulator and save it to compare it here.')
    st.caption('Projected contribution over 28 nights at forecast demand (23 Nov – 20 Dec 2026), simulated for all four cities. '
               +' '.join(f'{k} = {describe_outlook(k)[0].lower()+describe_outlook(k)[1:]}.' for k in CASES)
               +' Orders per store per hour = how busy each open store would be (Expected case), with the change from the current operation.'
               +' “Vs current” compares with the current operation in the same case.')
    with st.expander('Improvement against the current operation at Expected demand'):
        table(['Plan','Reference','Cautious','Optimistic'],
              [[f'<b>{q["name"]}</b>',f'Current operation at Expected demand ({lakh(since)})',signed(x['Cautious']['scenario']-since),
                signed(x['Optimistic']['scenario']-since)] for q,x in zip(rows[1:],res[1:])])
        st.caption('The original study (Stage 8) measures every case from this one baseline, so these figures also include the change in demand. '
                   'In the Expected case both measures are the same.')
    if plans:
        extra=[outlooks(base,q) for q in rows]
        held=[as_saved(base,q) for q in rows]
        download(pd.DataFrame([{'plan':q['name'],'set_up':describe(q),'fee_basis':fee_basis(q['fee']),'orders_kept_at_fee_assumed':q.get('response'),
                                **{k.lower()+'_4_weeks':round(x[k]['scenario'],2) for k in CASES},
                                **{k.lower()+'_improvement_same_outlook':round(x[k]['improvement'],2) for k in CASES},
                                **{k.lower()+'_improvement_vs_expected_baseline':round(x[k]['scenario']-since,2) for k in CASES if k!='Expected'},
                                'expected_orders':round(x['Expected']['orders'],2),'expected_break_even_orders':x['Expected']['break_even'],
                                'expected_store_costs':round(x['Expected']['fixed'],2),'orders_per_store_hour':round(x['load'],2),
                                'cities_above_usual_peak':', '.join(x['Expected']['above_peak']),
                                'moderate_4_weeks':round(e['Moderate']['scenario'],2),'severe_4_weeks':round(e['Severe']['scenario'],2),
                                'saved_with':describe_own(q),'saved_nights':28 if own(q)['forecast'] else 56,'result_as_saved':round(h['scenario'],2),
                                'break_even_orders_as_saved':h['break_even']} for q,x,e,h in zip(rows,res,extra,held)]),'plan_shortlist',
                 'Download comparison (CSV)')
