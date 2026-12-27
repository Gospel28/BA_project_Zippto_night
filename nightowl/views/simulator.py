import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..model import PRESETS,CITIES
from ..scenario import (CASES,RECOMMENDED_PLAN,TODAY_PLAN,assumptions,base_of,describe_fee,describe_outlook,describe_stores,evaluate,
                        expected_baseline,factors,fee_basis,fee_needs,is_custom,load_per_hour,needs_input,plan_of,same,totals)
from ..scenario import run as calculate
from ..ui import cards,money,download,lakh,signed,steps,callout,note,section,table
from ..ui import kept as _v,kept_at as _at      # every control starts at its stored value
from ..explain import PRESET_HELP,PLAN_NAME,SIM_STEPS,SIM_GUIDE,INPUT_HELP
from ..charts import show
from .decision import decision_panel
from .planning import VIEWS,risk_panel,screening_panel,workload_panel
from .. import theme as T

BETTER,WORSE='#008C9E','#C0392B'     # validated diverging pair for "which setting matters most"
PERIODS=['Next 4 weeks (forecast)','Last 8 weeks (recorded)']
PERIOD_LABEL={PERIODS[0]:'Forecast period · 23 Nov – 20 Dec 2026 (28 nights)',PERIODS[1]:'Recorded period · 28 Sep – 22 Nov 2026 (56 nights)'}
SHORT='shortlist'          # saved plans for this browser session
MAX_PLANS=3

def render(df):
    steps(SIM_STEPS)
    _guide()
    base=base_of(df)
    ctrl,res=st.columns([2,3],gap='large')
    with ctrl:
        section('1 · Plan')
        preset=st.selectbox('Starting plan',list(PRESETS),key='sim_preset',**_at('sim_preset',PRESETS),format_func=PLAN_NAME.get,
                            help='A ready-made set-up to start from. You can change everything below.')
        st.caption(PRESET_HELP[preset])
        section('2 · Planning case')
        outlook=st.radio('Planning case',list(CASES),horizontal=True,key='sim_outlook',**_at('sim_outlook',CASES,'Expected'),
                         label_visibility='collapsed',help=INPUT_HELP['outlook'])
        a=assumptions(outlook)
        keep0,avoid0=round(100*a.retention),round(100*a.avoidable)
        st.caption(describe_outlook(outlook))
        counts,fee=PRESETS[preset]
        section('3 · Primary settings')
        st.caption('Night stores per city (currently 4 each)')
        grid=st.columns(2)
        sites=[grid[i%2].slider(c,1,4,key=preset+c,help=INPUT_HELP['stores'],**_v(preset+c,int(k))) for i,(c,k) in enumerate(zip(CITIES,counts))]
        if st.checkbox('Retain current fees',key=preset+'fee',help=INPUT_HELP['observed'],**_v(preset+'fee',fee is None)):
            fee=None
        else:
            fee=st.slider('Delivery fee per order (₹)',0,60,step=5,key=preset+'flat',help=INPUT_HELP['fee'],**_v(preset+'flat',fee or 0))
        response=None
        if is_custom(fee):                       # no Stage 8 demand assumption for this fee: the user must state one
            rkey=f'{preset}resp{fee}'
            response=st.number_input(f'Orders kept at a ₹{fee} fee (%) · your assumption',0,100,step=1,key=rkey,
                                     placeholder='Enter 0 to 100',help=INPUT_HELP['response'],**_v(rkey,None))
            response=None if response is None else response/100
            callout(f'No study data shows how customers react to ₹{fee}. Any result rests on the share you enter above.',
                    'warn','Not validated')
        st.caption(f'**Basis: {fee_basis(fee)}.** {describe_fee(fee,outlook,response)}')
        rider=st.slider('Change in rider pay per order (₹)',-30,50,key=preset+'rider',help=INPUT_HELP['rider'],**_v(preset+'rider',0))
        with st.expander('Advanced settings · change only with supporting evidence'):
            period=st.radio('Demand period',PERIODS,key='sim_period',**_at('sim_period',PERIODS),format_func=PERIOD_LABEL.get,help=INPUT_HELP['period'])
            closing=any(x<4 for x in sites)          # as in Stage 8, closure losses apply only in cities where a store closes
            kkey,akey=preset+outlook+('c' if closing else 'o')+'keep',preset+outlook+'avoid'
            keep=st.slider('Orders kept after store closures (%)',0,100,key=kkey,help=INPUT_HELP['keep'],**_v(kkey,keep0 if closing else 100))/100
            avoid=st.slider('Closed-store cost saved (%)',0,100,key=akey,help=INPUT_HELP['avoid'],**_v(akey,avoid0))/100
            basket=st.slider('Average order value change (%)',-40,50,key=preset+'basket',help=INPUT_HELP['basket'],**_v(preset+'basket',0))/100+1
            discount=st.slider('Extra discount per order (₹)',0,150,key=preset+'disc',help=INPUT_HELP['discount'],**_v(preset+'disc',0))
            hours=st.slider('Hours open from midnight',1,4,key=preset+'hours',help=INPUT_HELP['hours'],**_v(preset+'hours',4))
        with st.expander('Plan definitions'):
            st.markdown('\n'.join(f'- **{PLAN_NAME[k]}** — {v}' for k,v in PRESET_HELP.items()))
    forecast=period==PERIODS[0]
    days=28 if forecast else 56
    n=a.demand if forecast else base.orders.sum()
    plan=plan_of(preset,sites,fee,rider,basket,discount,hours,response)
    def run(p=plan,**k):
        return calculate(base,p,outlook,forecast=forecast,**(dict(volume=n,keep=keep,avoid=avoid)|k))
    if needs_input(plan):                        # no stated response, so no result of any kind
        with res, st.container(key='sim_result'):
            section(f'4 · Result · waiting for your input · {outlook} case · {days} nights')
            callout(f'₹{fee} has not been tested on customers. Enter the share of orders you expect to keep '
                    '(left, under the fee) to see a result.','info','One input needed')
            _fee_needs(base,plan,outlook,forecast,n,keep,avoid)
            _save_box(plan)
        return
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
    with res, st.container(key='sim_result'):
        section(f'4 · Result · simulated · {sum(sites)} stores ({describe_stores(sites)}) · {outlook} case · {span}')
        cards([('Current operation',lakh(b)),('Selected plan',lakh(s)),('Change vs current',signed(i) if abs(i)>=0.5 else '₹0')])
        if forecast and outlook!='Expected':
            st.html(f'<div class="no-be"><b>Change vs current operation at Expected demand: {signed(s-since.sum())}.</b> This compares '
                    f'your {outlook} result with the current operation at Expected demand ({lakh(since.sum())}), so it also includes the change in '
                    'demand. The “Change vs current” card above uses the same case for both.</div>')
        # Plain-English verdict, built only from the figures above
        if abs(i)<0.5:
            tone,head,msg='info','No change from the current operation',f'{lakh(s)} over {span}. Change the stores or the fee to compare.'
        elif s>=0 and i>0 and is_custom(fee):
            tone,head,msg='warn','Positive only under your stated assumption',f'{lakh(b)} today → {signed(s)} with your plan, over {span} (simulated).'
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
            msg+=(f' Watch: in the busiest hour, stores in {", ".join(flagged)} would go above their usual peak'
                  +(f', and {", ".join(beyond)} above the highest hour ever recorded' if beyond else '')
                  +f'. Each open store would average {load_per_hour(t,plan,days):.1f} orders an hour, against {n/(16*days*4):.1f} today. '
                  'Check store capacity.')
        if is_custom(fee):
            msg+=f' Rests on your assumption that {response:.0%} of orders stay at ₹{fee}. This is not a recommendation.'
        callout(msg,tone,head)
        if forecast:
            _outlooks(base,plan,outlook)
        _versus(base,plan,outlook,n,forecast,s,flagged)
        _break_even(x)
        if is_custom(fee):
            _fee_needs(base,plan,outlook,forecast,n,keep,avoid)
        _save_box(plan)
    st.divider()
    view=st.radio('Detailed analysis',VIEWS,horizontal=True,key='sim_view',**_at('sim_view',VIEWS),help=INPUT_HELP['view'])
    if view==VIEWS[1]:
        workload_panel(t,hours,outlook)
        return
    if view==VIEWS[2]:
        risk_panel(run,x,plan,outlook,factors(plan,outlook,keep,avoid),span)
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
        fig=go.Figure([go.Bar(name='Current operation',x=t.city,y=t.baseline,marker=dict(color='#9AA8B8',cornerradius=3),
                              customdata=[money(v,0) for v in t.baseline],hovertemplate='<b>%{x}</b> · current operation<br>%{customdata}<extra></extra>'),
                       go.Bar(name='Selected plan',x=t.city,y=t.scenario,marker=dict(color=T.VIOLET,cornerradius=3),
                              customdata=[money(v,0) for v in t.scenario],hovertemplate='<b>%{x}</b> · selected plan<br>%{customdata}<extra></extra>')])
        fig.update_layout(barmode='group')
        fig.update_yaxes(title_text=f'Contribution over {span} (₹)',tickformat=',~r')
        fig.update_xaxes(type='category')
        show(fig,height=320,legend=True)
        note('Grey = current operation. Violet = selected plan. Below zero = loss.','Interpretation')
    st.caption('Simulated, not a prediction. Simplifications: shorter hours keep the share of orders recorded in those hours; '
               'open stores keep their full nightly cost; discounts and order-value changes do not change the number of orders; '
               'break-even assumes the same mix of cities.')
    with st.expander('City detail and demand stress test'):
        detail=t.drop(columns=['highest_recorded','beyond_peak'])
        if forecast and outlook!='Expected':
            detail.insert(detail.columns.get_loc('improvement')+1,'Change vs current operation at Expected demand (₹)',t.scenario-t.city.map(since))
        st.dataframe(detail.round(2).rename(columns={'city':'City','stores':'Stores','orders':'Orders','baseline':'Current operation (₹)',
                     'scenario':'Selected plan (₹)','improvement':'Change (₹)','fixed':'Store costs (₹)','variable':'Contribution before store costs (₹)',
                     'orders_per_store_hour':'Orders per store-hour','busiest_hour':'Orders in the busiest hour, per store','p95_per_hour':'Usual peak (busiest 5% of past store-hours)',
                     'exceeds_p95':'Above usual peak'}),hide_index=True)
        st.caption('Same settings at 90%, 100% and 110% of demand.')
        st.dataframe(pd.DataFrame(stress).rename(columns={'baseline':'Current operation (₹)','scenario':'Selected plan (₹)','improvement':'Change (₹)'}),hide_index=True)
    applied=factors(plan,outlook,keep,avoid)
    download(t.assign(improvement_compared_with='Today, same outlook',
                      improvement_vs_expected_baseline=t.scenario-t.city.map(since) if forecast else None,outlook=outlook,period=PERIOD_LABEL[period],days=days,demand=n,fee='Observed' if fee is None else fee,fee_basis=fee_basis(fee),
                      retention=[applied['retention'] if c<4 else 1 for c in sites],basket_factor=basket,extra_discount=discount,
                      rider_delta=rider,hours=hours,avoidability=avoid,policy_factor=applied['policy_factor'],
                      price_response=applied['price_response'],service_retention=applied['service_retention'],
                      extra_cost_per_order=applied['extra_cost'],network_break_even_orders=x['break_even']),'scenario')


def _guide():
    """First-time guide: how the result is built, what each setting means and what the result cannot show."""
    with st.expander('Simulator guide'):
        st.markdown('**Orders** = demand × effect of the fee × orders kept after closures and slower delivery.  \n'
                    '**Contribution** = orders × (commission + delivery fee − rider pay − packaging − extra costs) − night store costs.')
        table(['Setting','Definition','<span class="l">Trade-off</span>'],
              [[f'<b>{a}</b>',b,f'<span class="l">{c}</span>'] for a,b,c in SIM_GUIDE])
        table(['Planning case','Assumptions'],[[f'<b>{k}</b>',describe_outlook(k)] for k in CASES])
        note('A positive result shows that income would cover costs under these assumptions. It does not show that the open stores have the '
             'space, pickers and riders for the extra orders, or that customers would accept the fee. Check workload under “Detailed analysis”, '
             'then run a pilot.','A positive result does not confirm feasibility')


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
    st.html(f'<div class="no-be"><b>Requirements for a ₹{fee} fee</b> · {outlook} case'
            f'<br>To break even: {say(x["break_even"])}.'
            f'<br>To match the ₹35 reference plan, 3 stores per city ({signed(x["reference"])}): {say(x["match"])}.'
            '<br>Calculated from your settings. It shows what the fee needs, not what customers will do.</div>')


def _break_even(x):
    o,be=x['orders'],x['break_even']
    if be is None:
        st.html('<div class="no-be">Break-even: not reachable. '
                +('Each order costs more than it earns, before store costs.' if o>0 else 'This plan has no orders.')+'</div>')
        return
    top=max(o,be)*1.15
    gap=o/be-1
    st.html(f'<div class="no-be"><b>Break-even:</b> {be:,} orders · the selected plan has {o:,.0f} ({gap:+.1%})'
            f'<div class="track"><div class="fill" style="width:{100*o/top:.1f}%"></div>'
            f'<div class="mark" style="left:{100*be/top:.1f}%"></div></div>'
            f'<div class="lg"><span>Violet = orders in the selected plan</span><span>Navy line = orders needed to break even</span></div></div>')


def _levers(run,plan,n,keep,avoid,s,span):
    """One-at-a-time sensitivity: move each setting a fixed step, keep the rest, re-run the same calculation."""
    fee,basket,rider,discount,hours,response=(plan[k] for k in ('fee','basket','rider','discount','hours','response'))
    L=[('Demand 10% lower / higher',dict(volume=n*.9),dict(volume=n*1.1))]
    assumed=''
    if fee is not None:                      # another fee is shown only when Stage 8 has an assumption for it
        near=[f for f in (fee-10,fee+10) if f>=0]
        known=[f for f in near if not is_custom(f)]
        if known:
            L.append((f'Fee changed to {" / ".join(f"₹{f}" for f in known)}',*[dict(fee=f,response=None) for f in known],*[None]*(2-len(known))))
        left_out=[f'₹{f}' for f in near if is_custom(f)]
        assumed=f' {" and ".join(left_out)} {"are" if len(left_out)>1 else "is"} left out: not tested, so there is no basis for a bar.' if left_out else ''
    if response is not None:
        L.append((f'Orders kept at ₹{fee} ±5 points',dict(response=max(response-.05,0)),dict(response=min(response+.05,1))))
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
    names=[r[0] for r in rows]
    fig=go.Figure([
        go.Bar(name='Worse',y=names,x=[r[1] for r in rows],orientation='h',marker=dict(color=WORSE,cornerradius=3),
               text=[signed(r[1]) if r[1]<0 else '' for r in rows],textposition='outside',textfont=dict(color=T.INK,size=12),cliponaxis=False,
               customdata=[signed(r[1]) for r in rows],hovertemplate='<b>%{y}</b><br>Worse: %{customdata}<extra></extra>'),
        go.Bar(name='Better',y=names,x=[r[2] for r in rows],orientation='h',marker=dict(color=BETTER,cornerradius=3),
               text=[signed(r[2]) if r[2]>0 else '' for r in rows],textposition='outside',textfont=dict(color=T.INK,size=12),cliponaxis=False,
               customdata=[signed(r[2]) for r in rows],hovertemplate='<b>%{y}</b><br>Better: %{customdata}<extra></extra>')])
    lim=max(1,max(max(-r[1],r[2]) for r in rows))*2.2
    fig.update_layout(barmode='overlay',bargap=0.35)
    fig.update_xaxes(range=[-lim,lim],title_text=f'Change in the plan’s contribution over {span}',showticklabels=False,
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
       'today’s fees (recorded)' if p['fee'] is None else f'₹{p["fee"]} fee'
       +('' if is_custom(p['fee']) else ' (planning assumption)' if p['fee']==35 else ' (tested on customers)')]
    if p.get('response') is not None:
        t.append(f'{p["response"]:.0%} of orders kept at this fee (your assumption, not validated)')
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

def _add(p):
    def f():
        plans=_saved()
        if needs_input(p):
            st.toast(f'Enter how many orders stay at ₹{p["fee"]} first.')
            return
        for q in plans+[dict(RECOMMENDED_PLAN,name='the recommended plan'),dict(TODAY_PLAN,name='the current operation')]:
            if same(p,q):
                st.toast(f'Already in the comparison as {q["name"]}.')
                return
        if len(plans)>=MAX_PLANS:
            st.toast(f'Shortlist is full ({MAX_PLANS} plans). Remove one on the Executive Overview.')
            return
        used={q['name'] for q in plans}
        name=next(f'Plan {x}' for x in 'ABC' if f'Plan {x}' not in used)
        plans.append(dict(p,name=name))
        st.toast(f'Saved as {name}. Compare it on the Executive Overview.')
    return f

def _remove(name):
    def f():
        st.session_state[SHORT]=[q for q in _saved() if q['name']!=name]
    return f

def load(p,view=VIEWS[0]):
    """Callback: open the Simulator with plan p loaded (clears that starting plan's old slider positions first)."""
    def f():
        pre=p['preset']
        for k in [k for k in st.session_state if isinstance(k,str) and k.startswith(pre)]:
            del st.session_state[k]
        for c,x in zip(CITIES,p['sites']):
            st.session_state[pre+c]=x
        st.session_state[pre+'fee']=p['fee'] is None
        if p['fee'] is not None:
            st.session_state[pre+'flat']=p['fee']
        if p.get('response') is not None:
            st.session_state[f'{pre}resp{p["fee"]}']=round(100*p['response'])
        st.session_state[pre+'rider']=p['rider']
        st.session_state[pre+'basket']=round((p['basket']-1)*100)
        st.session_state[pre+'disc']=p['discount']
        st.session_state[pre+'hours']=p['hours']
        st.session_state['sim_preset']=pre
        st.session_state['sim_outlook']='Expected'
        st.session_state['sim_period']=PERIODS[0]
        st.session_state['sim_view']=view
        st.session_state['nav']='Interactive Decision Simulator'
    return f

def _to_overview():
    st.session_state['nav']='Executive Overview'

def _save_box(p):
    plans=_saved()
    with st.container(key='sim_save'):
        l,r=st.columns([1,1.4])
        l.button('Save to shortlist',on_click=_add(p),disabled=len(plans)>=MAX_PLANS or needs_input(p),key='sim_save_btn',
                 help='Saves stores, fee and cost settings. The Overview re-checks the plan in all three cases.')
        if plans:
            r.button(f'Compare {len(plans)} saved on the Overview  →',on_click=_to_overview,key='sim_compare_btn')
        else:
            r.caption(f'Save up to {MAX_PLANS} plans, then compare them on the Executive Overview.')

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
    table(['Plan','Set-up','Cautious','Expected','Optimistic','Orders per store per hour'],body)
    unranked=[rows[i] for i in range(1,len(rows)) if i not in ranked]
    aside=' '.join(f'<b>{q["name"]}</b> is not ranked: its result rests on your own assumption about ₹{q["fee"]}, which has not been '
                   'validated.' for q in unranked)
    if len(ranked)>1:
        b,sf=rows[best],rows[safe]
        msg=(f'<b>{b["name"]}</b> has the highest projected contribution in the Expected case ({signed(res[best]["Expected"]["scenario"])})'
             +(f' and also holds up best if demand is weak ({signed(res[safe]["Cautious"]["scenario"])}).' if best==safe else
               f'. <b>{sf["name"]}</b> holds up best if demand is weak ({signed(res[safe]["Cautious"]["scenario"])}).'))
        busy=res[best]['Expected']['above_peak']
        if busy:
            msg+=(f' But stores in {", ".join(busy)} would go above their usual peak (on average {res[best]["load"]:.1f} orders an hour per '
                  f'store, against {now:.1f} today): check store capacity before choosing it.')
        callout(msg+(' '+aside if aside else ''),'info','Summary')
    elif unranked:
        callout(aside+' The recommended plan stays the reference.','info','Summary')
    else:
        st.caption('Build your own plan in the Simulator and press “Save to shortlist” to compare it here.')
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
        for q in plans:
            a,b_,c,_=st.columns([1.1,1.2,1,3])
            a.markdown(f'**{q["name"]}**')
            b_.button('Open in Simulator',key='open_'+q['name'],on_click=load(q))
            c.button('Remove',key='rm_'+q['name'],on_click=_remove(q['name']))
        download(pd.DataFrame([{'plan':q['name'],'set_up':describe(q),'fee_basis':fee_basis(q['fee']),'orders_kept_at_fee_assumed':q.get('response'),
                                **{k.lower()+'_4_weeks':round(x[k]['scenario'],2) for k in CASES},
                                **{k.lower()+'_improvement_same_outlook':round(x[k]['improvement'],2) for k in CASES},
                                **{k.lower()+'_improvement_vs_expected_baseline':round(x[k]['scenario']-since,2) for k in CASES if k!='Expected'},
                                'expected_orders':round(x['Expected']['orders'],2),'expected_break_even_orders':x['Expected']['break_even'],
                                'expected_store_costs':round(x['Expected']['fixed'],2),'orders_per_store_hour':round(x['load'],2),
                                'cities_above_usual_peak':', '.join(x['Expected']['above_peak'])} for q,x in zip(rows,res)]),'plan_shortlist',
                 'Download comparison (CSV)')
