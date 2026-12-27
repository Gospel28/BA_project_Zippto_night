"""Plan and risk comparison: the fifth "Detailed analysis" view of the Decision Simulator.

Presentation only. Every figure comes from nightowl/resilience.py, which uses the shared Stage 8 calculation.
Controls start at their stored values (ui.kept), so an interrupted run cannot reset them.
"""
import pandas as pd
import streamlit as st
from .. import feasibility as F
from .. import resilience as R
from .. import scenario as S
from ..browser import csv_button
from ..model import PRESETS
from .adaptive import PICK
from ..ui import callout,cards,download,kept,kept_at,lakh,money,note,signed,table

TABS=['Plan comparison','Decision limits','Rider cost and delays','Combined stress','Decision Thresholds']
WHAT={'demand':'Demand','response':'Demand retained at the ₹35 fee','keep':'Demand retained after closures','avoid':'Closed-store cost saved',
      'loss':'Orders lost to poor service','extra':'Extra rider cost','hours':'Shorter opening hours'}
SHOWN={'demand':lambda v:f'{v:,.0f} night orders','extra':lambda v:f'{money(v)} per order','hours':lambda v:f'Open until {v} am'}

@st.cache_data(show_spinner=False)
def everything(base):
    return R.grid(base)

def _delayed(key):
    """The delay chosen last is also the one marked on the adaptive chart above."""
    def f():
        st.session_state['sim_delay'],st.session_state[PICK]=st.session_state[key],'delay'
    return f

def _money(v):
    return f'<span class="{"pos" if v>=0 else "neg"}" style="white-space:nowrap">{signed(v)}</span>'

def _set_up(r):
    return f'{sum(r.sites)} stores ({S.describe_stores(r.sites)}) · {F.FEE_NAME[r.fee]}'

def _plan(r):
    return S.plan_of(S.RECOMMENDED,r.sites,r.fee)

def plans(base,saved):
    """Current operation, recommended, other trade-off plans that pass both checks, the ready-made alternative, and saved plans. No repeats."""
    d=everything(base)
    good=d[d.passes]
    best=good[R.efficient(good)]
    named=[('Current operation',S.TODAY_PLAN),('★ Recommended',S.RECOMMENDED_PLAN)]
    named+=[('Trade-off option',_plan(r)) for r in best.itertuples()]
    alt='3223 stores with ₹35 fee'
    named+=[('Fewer stores',S.plan_of(alt,*PRESETS[alt]))]+[(q['name'],q) for q in saved]
    out={}
    for name,p in named:
        if not any(S.same(p,q) for q in out.values()):
            out[name if name not in out else f'{name} {sum(k.startswith(name) for k in out)+1}']=p
    return out


def decision_panel(base,open_plan,saved,describe):
    d=everything(base)
    mine=plans(base,saved)
    results={k:R.outlooks(base,p) for k,p in mine.items()}
    st.subheader('No plan within the historical peak workload has a positive contribution in a moderate downside'
                 if not (d.within & (d.moderate>0)).any() else 'Some plans within the historical peak workload have a positive contribution in a moderate downside')
    st.caption('Moderate downside is a hypothetical planning case: each assumption sits halfway between Expected and Cautious. '
               'These panels do not use the settings above, apart from plans you saved.')
    tabs=st.tabs(TABS)
    with tabs[1]:                                # drawn first, so every other tab uses the limits just set
        chosen,left=_limits(d,open_plan)
    minimum=chosen['minimum']
    with tabs[0]:
        _side_by_side(base,d,left,chosen,mine,results,describe)
    with tabs[2]:
        _cost_and_delay(base,mine,minimum)
    with tabs[3]:
        _stress(base,mine,describe,minimum)
    with tabs[4]:
        _switching(base,left,mine)


# ---------- Side by side ----------

def _risks(x):
    t=[]
    if x['Expected']['above_peak']:
        t.append(f'▲ Above historical peak workload in {", ".join(x["Expected"]["above_peak"])}')
    if x['Expected']['scenario']<0:
        t.append('▲ Negative in the Expected case')
    elif x['Moderate']['scenario']<0:
        t.append('▲ Turns negative in a moderate downside')
    return '<br>'.join(t) or '✓ Positive in both, within historical peak workload'

def _tag(name,plan,why,pilot):
    """The plan's standing under the limits management set: pilot, meets them, rejected with the reasons, or the reference."""
    if name=='Current operation':
        return '<span class="no-tag ref">Reference · '+('does not meet your limits' if why else 'meets your limits')+'</span>'
    if why:
        return f'<span class="no-tag out">✕ Rejected: {why}</span>'
    if pilot is not None and S.same(dict(plan,preset=''),dict(pilot,preset='')):
        return '<span class="no-tag pilot">★ Controlled pilot</span>'
    return '<span class="no-tag ok">✓ Meets your limits</span>'

def _choices(d,left,chosen):
    """Who leads among the set-ups that meet the limits, next to changing nothing. No feasible plan is said first, not hidden."""
    c=R.choices(d,left)
    now,pilot,rows=c['unchanged'],c['pilot'],[]
    if left.empty:
        callout('No operating plan meets every limit you set, so none is recommended. The Overview’s pilot meets only the two standard checks: positive as '
                'expected, and within the historical peak workload. See “Decision limits” for what ruled out the last operating plans.','bad','NO FEASIBLE PLAN')
    else:
        busy=lambda r:'' if r.within else '<br><small>▲ above the historical peak workload</small>'
        for name,k in (('Highest expected contribution','expected'),('Highest contribution in a moderate downside','moderate'),('Smallest loss in the lowest stress test','worst')):
            rows.append([f'<b>{name}</b>',_set_up(c[k])+(' (current operation)' if c[k].unchanged else '')+busy(c[k]),_money(c[k][k])])
        rows.append(['<b>Balanced controlled pilot</b>']+(['None: no changed operating plan meets your limits and both standard checks','—'] if pilot is None else
                    [_set_up(pilot),f'{_money(pilot.expected)} expected<br>{_money(pilot.moderate)} moderate']))
    rows.append(['<b>Current operation</b>',_set_up(now),f'{_money(now.expected)} expected<br>{_money(now.moderate)} moderate<br>{_money(now.worst)} lowest test'])
    table(['Selection','Operating plan','Contribution, 4 weeks'],rows)
    a=c['any']['expected']
    less='' if left.empty or c['worst'].unchanged or now.worst<=c['worst'].worst else 'In the lowest stress test, the current operation loses less than any of them. '
    note(('' if left.empty else f'Chosen from the {len(left):,} operating plans that meet your limits. {less}“Balanced” = also passes both standard checks and does best in a moderate downside; there is no score. ')
         +f'Ignoring store workload, {_set_up(a)} would project {signed(a.expected)}, but its busiest hour would run at {a.of_peak:.0%} of the historical peak workload. '
         'The model loses the same share of orders whether one or three stores close in a city, so results with few stores are likely too favourable.',
         'Contribution and workload trade-off')

def case_table():
    """What each planning case assumes, read from the study. Also shown on the Overview."""
    a={o:S.assumptions(o) for o in R.OUTLOOKS}
    pc=lambda v:f'{100*v:.1f}%'.replace('.0%','%')
    row=lambda name,f:[f'<div style="white-space:normal"><b>{name}</b></div>',*[f'<span class="l">{f(a[o])}</span>' if i==0 else f(a[o]) for i,o in enumerate(R.OUTLOOKS)]]
    table(['Assumption',*R.OUTLOOKS],[
        row('Night orders in 4 weeks',lambda r:f'{r.demand:,.0f}'),row('Demand retained where a store closes',lambda r:pc(r.retention)),
        row('Demand retained at the ₹35 fee',lambda r:pc(r.response35)),row('Share of the test’s fee effect that carries over',lambda r:pc(r.transfer)),
        row('Closed-store cost saved',lambda r:pc(r.avoidable)),row('Orders lost to slower delivery',lambda r:pc(1-r.service)),
        row('Extra cost per order',lambda r:money(r.extra))],cls='cases')

def _side_by_side(base,d,left,chosen,mine,results,describe):
    _choices(d,left,chosen)
    checks=R.as_rows(base,mine.values())
    reasons=R.screen(checks,R.rules(checks,**chosen))[2].reasons.tolist()
    pilot=R.choices(d,left)['pilot']
    pilot=None if pilot is None else _plan(pilot)
    p,x=S.RECOMMENDED_PLAN,results['★ Recommended']
    st.markdown('**Contribution of each plan in four cases**')
    callout(f'From {signed(x["Expected"]["scenario"])} expected, the Overview’s pilot moves to {signed(x["Moderate"]["scenario"])} in a moderate downside and '
            f'{signed(x["Severe"]["scenario"])} in the severe test.','warn','Downside exposure')
    money_rows,work_rows=[],[]
    for (k,p),why,c in zip(mine.items(),reasons,checks.itertuples()):
        x=results[k]
        tag=_tag(k,p,why,pilot)
        def cell(o):
            v=x[o]['scenario']
            return (f'<em>{o}</em><span class="{"pos" if v>=0 else "loss"}" style="white-space:nowrap">{signed(v)}</span>'
                    +('' if k=='Current operation' else f'<small>{signed(x[o]["improvement"])} vs current</small>'))
        name=f'<b>{k}</b><small>{describe(p)}</small>{tag}'
        money_rows.append([name,*[cell(o) for o in R.OUTLOOKS]])
        be,room=x['Expected']['break_even'],F.risk_limits(x['Expected'])['max_cost']
        work_rows.append([f'<b>{k}</b><br>{tag}','<em>Orders vs break-even</em>'+('—' if be is None else f'{x["Expected"]["orders"]/be-1:+.1%}'.replace('-','−')),
                          '<em>Cost tolerance per order</em>'+('None' if room is None else money(F.down(room,2))),
                          f'<em>Busiest hour vs historical peak workload</em>{c.of_peak:.0%}',f'<div class="l wide"><em>Main risk</em>{_risks(x)}</div>'])
    table(['Plan',*R.OUTLOOKS],money_rows,cls='plans')
    st.caption('Projected contribution over 28 nights, simulated. In each case the plans start from the same demand, but fees and store closures retain different shares of it, so delivered volumes differ. Current operation = today’s 16 stores and existing delivery-fee policy. As in the original '
               'study, service losses and extra costs apply only to plans that change stores or fees. The ₹35 fee has not been tested on customers.')
    with st.expander('Operations: break-even, cost tolerance, workload and main risk'):
        table(['Plan','Orders vs break-even','Cost tolerance per order','Busiest hour vs historical peak workload','<span class="l">Main risk</span>'],work_rows,cls='plans')
        st.caption('Expected case. Cost tolerance = extra cost per order the plan can carry before it reaches zero. The historical peak workload is a benchmark, not a proven capacity.')
    with st.expander('Planning case assumptions'):
        case_table()
        st.caption('Moderate = midpoint of the Expected and Cautious assumptions, then simulated in full. It is not an average of two results, '
                   'not part of the original study and not a forecast. Expected, Cautious and Severe are the study’s own cases.')
    download(pd.DataFrame([{'plan':k.replace('★ ',''),'set_up':describe(p),'fee_basis':S.fee_basis(p['fee']),
        **{f'{o.lower()}_contribution':round(results[k][o]['scenario'],2) for o in R.OUTLOOKS},
        **{f'{o.lower()}_unchanged_operation':round(results[k][o]['baseline'],2) for o in R.OUTLOOKS},
        **{f'{o.lower()}_break_even_orders':results[k][o]['break_even'] for o in R.OUTLOOKS},
        'expected_orders':round(results[k]['Expected']['orders'],2),'lowest_of_7_stress_tests':round(results[k]['worst'],2),'lowest_test':results[k]['worst_test'],
        'cities_above_usual_peak_expected':', '.join(results[k]['Expected']['above_peak']),'busiest_hour_vs_usual_peak':round(c.of_peak,4),
        'room_for_extra_cost_per_order':round(c.room,2) if c.room>=0 else None,'meets_your_limits':'No' if why else 'Yes','reasons':why}
        for (k,p),why,c in zip(mine.items(),reasons,checks.itertuples())]),'plan_risk_comparison','Download this comparison (CSV)')


# ---------- Limits set by management ----------

def _limits(d,open_plan):
    """Limits chosen by management, how many set-ups are left after each, and why the rest were removed. Returns the settings and the set-ups left."""
    l,r=st.columns(2,gap='large')
    with l:
        peak=st.checkbox('Stay within the historical peak workload in every city',key='cmp_peak',**kept('cmp_peak',True))
        positive=[o for o,start in (('Expected',True),(S.MODERATE,False),('Cautious',False))
                  if st.checkbox(f'Positive contribution in {o}'+(' (hypothetical)' if o==S.MODERATE else ''),key='cmp_pos_'+o,**kept('cmp_pos_'+o,start))]
        room=st.slider('Extra cost per order the plan must absorb (₹)',0,20,key='cmp_room',help='On top of today’s rider pay, in the Expected case. 0 = no limit.',**kept('cmp_room',0))
    with r:
        max_loss=None
        if st.checkbox('Limit the loss in the lowest stress test',key='cmp_cap',**kept('cmp_cap',False)):
            max_loss=1e5*st.slider('Largest loss accepted (₹ lakh)',0.0,10.0,step=.1,key='cmp_loss',**kept('cmp_loss',5.0))
        minimum=None
        if st.checkbox('Require a minimum on-time share',key='cmp_need',**kept('cmp_need',False)):
            minimum=st.slider('Minimum delivered on time (%)',50.0,95.0,step=.5,key='cmp_min',**kept('cmp_min',80.0))/100
        delay=0
        if minimum is not None:
            delay=st.slider('Assumed extra delay for a changed plan (minutes)',0,10,key='cmp_delay',on_change=_delayed('cmp_delay'),help='Hypothetical. No data shows how closures or riders change delivery times.',**kept('cmp_delay',0))
        st.caption(f'Recorded on time: {R.on_time():.2%} (reference, not a target). No limit is set unless you choose one.')
    chosen=dict(peak=peak,positive=positive,max_loss=max_loss,room=room,minimum=minimum,delay=delay)
    limits=R.rules(d,**chosen)
    stages,left,checked=R.screen(d,limits)
    if left.empty:
        name,last=R.nearest(d,limits)
        best=last.loc[last.expected.idxmax()]
        callout(f'None of the {len(d):,} operating plans meets every limit. The last {len(last):,} fail on: <b>{name[0].lower()+name[1:]}</b>. '
                f'The strongest of them is {_set_up(best)}: {signed(best.expected)} expected, {signed(best.moderate)} in a moderate downside, '
                f'{signed(best.worst)} in the lowest stress test. Relax a limit or keep the current operation while more is learned.','bad','NO FEASIBLE PLAN')
    else:
        extra='' if S.MODERATE in positive else f' If a plan must also stay positive in a moderate downside, <b>{int((left.moderate>0).sum())}</b> remain.'
        callout(f'{len(left):,} of {len(d):,} operating plans meet your limits.{extra} This is a count of operating plans, not a chance of success.','info','Remaining operating plans')
    table(['Limit, in order','<span class="l">Rejected</span>','Remaining'],[[f'<b>{a}</b>',f'<span class="l">{gone:,}</span>' if gone else '—',f'{n:,}'] for a,n,gone in stages])
    if len(left):
        top=left.head(5)
        eff=R.efficient(left)
        table(['Remaining operating plans','Trade-off','Expected','Moderate','Lowest stress test','Busiest hour vs historical peak workload'],
              [[f'<div style="white-space:normal"><b>{_set_up(r)}</b></div>','Best on at least one measure' if eff[r.Index] else 'Another operating plan is at least as good on all',_money(r.expected),_money(r.moderate),_money(r.worst),
                f'{r.of_peak:.0%}'] for r in top.itertuples()])
        if len(left)>len(top):
            st.caption(f'Top {len(top)} of {len(left):,} by expected contribution. The file below has all of them.')
        a,b=st.columns([2,1],vertical_alignment='bottom')
        options=list(top.index)
        if st.session_state.get('cmp_pick') not in options:
            st.session_state.pop('cmp_pick',None)
        i=a.selectbox('Plan to open',options,key='cmp_pick',format_func=lambda k:_set_up(d.loc[k]),**kept_at('cmp_pick',options))
        b.button('Open in the Simulator  →',key='cmp_open',on_click=open_plan(_plan(d.loc[i])))
    st.caption('The historical peak workload is a benchmark from past demand, not a proven capacity: stores, pickers and riders still have to be checked.')
    out=checked.assign(status=checked.reasons.map(lambda t:'Rejected' if t else 'Meets your limits'))
    with st.expander(f'Rejection reasons: {len(d)-len(left):,} operating plans'):
        bad=out[out.reasons!='']
        st.dataframe(pd.DataFrame({'Operating plan':[_set_up(r) for r in bad.itertuples()],'Reasons':bad.reasons,'Expected (₹)':bad.expected.round(),
            'Moderate (₹)':bad.moderate.round(),'Lowest stress test (₹)':bad.worst.round()}),hide_index=True,height=280)
    csv_button(pd.DataFrame({'stores':[F.store_code(x) for x in out.sites],'fee':[F.FEE_NAME[f] for f in out.fee],'status':out.status,'reasons':out.reasons,
        'expected':out.expected.round(2),'moderate':out.moderate.round(2),'cautious':out.cautious.round(2),'severe':out.severe.round(2),
        'lowest_of_7_stress_tests':out.worst.round(2),'busiest_hour_vs_usual_peak':out.of_peak.round(4)}),'plan_limits','Download the screening (CSV)',key='cmp_csv')
    return chosen,left


# ---------- Extra rider cost and delays ----------

def _pick(label,mine,key):
    names=[k for k in mine if k!='Current operation']
    if st.session_state.get(key) not in names:
        st.session_state.pop(key,None)
    return st.selectbox(label,names,key=key,**kept_at(key,names))

def _cost_and_delay(base,mine,minimum):
    l,r=st.columns([3,2],gap='large')
    with l:
        name=_pick('Plan',mine,'cmp_cost_plan')
        runs={o:R.rider_cost(base,mine[name],o) for o in R.OUTLOOKS[:3]}
        room=runs['Expected'][1]
        st.markdown('**Extra rider cost per order**')
        table(['Extra per order','Expected','Break-even orders','Moderate','Cautious'],
              [[f'<b>₹{x}</b>',f'<span style="float:right">{_money(runs["Expected"][0].scenario[x])}</span>',
                '—' if pd.isna(runs['Expected'][0].break_even[x]) else f'{runs["Expected"][0].break_even[x]:,.0f}',
                _money(runs['Moderate'][0].scenario[x]),_money(runs['Cautious'][0].scenario[x])] for x in R.RIDER_STEPS])
        say='can carry no extra cost: it is already below zero' if room is None else f'can carry up to <b>{money(F.down(room,2))}</b> more per order before it reaches zero'
        more=runs['Moderate'][1]
        note(f'In the Expected case this plan {say}. In a moderate downside it '
             +('has no room, even at ₹0.' if more is None else f'can carry {money(F.down(more,2))}.'),'Maximum affordable cost')
        st.caption('On top of the ₹58 rider pay per order that is already in every result. The amount replaces the ₹2.50 (Moderate) and ₹5 (Cautious) '
                   'of extra cost inside those cases, so nothing is counted twice.')
    with r:
        st.markdown('**Effect of a delay to every night order**')
        head=['Extra delay','On time']+(['Your minimum'] if minimum is not None else [])
        table(head,[[f'<b>{m} min</b>',f'<span style="float:right">{R.on_time(m):.1%}</span>']
                    +([('✓ Met' if R.on_time(m)>=minimum else '▲ Missed')] if minimum is not None else []) for m in R.DELAYS])
        if minimum is not None:
            most=R.max_delay(minimum)
            note('The recorded level already misses your minimum.' if most is None else f'Your minimum of {100*minimum:g}% allows at most {most} extra minute{"" if most==1 else "s"}.','Your minimum')
        st.caption(f'Recalculated from {int(R.D.shape("All","Night").orders.sum()):,} recorded night orders. Hypothetical: no data shows that closures or rider '
                   'changes cause delays, and delays are not turned into lost orders here.')


# ---------- Combined stress ----------

def _stress(base,mine,describe,minimum):
    l,r=st.columns([2,3],gap='large')
    with l:
        name=_pick('Plan to test',mine,'cmp_stress_plan')
        plan=mine[name]
        start=st.radio('Start from',R.OUTLOOKS,horizontal=True,key='cmp_start',**kept_at('cmp_start',R.OUTLOOKS,S.MODERATE))
        a,k=R.conditions(start),f'cmp_{start}_'
        def pc(label,field,lo,hi,step=.5):
            return st.slider(label,float(lo),float(hi),step=step,key=k+field,**kept(k+field,round(100*a[field],1)))/100
        c=dict(a)
        c['demand']=float(st.slider('Night orders in 4 weeks',8000,17000,key=k+'demand',**kept(k+'demand',round(a['demand']))))
        if plan['fee']==35:
            c['response']=pc('Demand retained at the ₹35 fee (%)','response',50,100)
        if any(n<4 for n in plan['sites']):
            c['keep']=pc('Demand retained where a store closes (%)','keep',0,100)
            c['avoid']=pc('Closed-store cost saved (%)','avoid',0,100)
        c['loss']=pc('Orders lost to poor service (%)','loss',0,30)
        c['extra']=st.slider('Extra rider cost per order (₹)',0.0,20.0,step=.5,key=k+'extra',**kept(k+'extra',a['extra']))
        hours=st.slider('Hours open from midnight',1,4,key=k+'hours',**kept(k+'hours',plan['hours']))
        c['hours']=None if hours>=plan['hours'] else hours
        delay=st.slider('Extra delivery delay (minutes)',0,10,key=k+'delay',on_change=_delayed(k+'delay'),**kept(k+'delay',0))
    parts=R.pressures(base,plan,c,start)
    x=parts['result']
    with r:
        s,b=x['scenario'],x['baseline']
        st.markdown(f'**{describe(plan)}**')
        cards([('Contribution under stress',lakh(s)),('Current operation',lakh(b)),('Vs break-even','Not reachable' if not x['break_even'] else f'{x["orders"]/x["break_even"]-1:+.1%}'.replace('-','−'))],'stress')
        gap=s-b
        callout(f'The plan ends {lakh(abs(gap))} {"better" if gap>=0 else "worse"} than the current operation, from the same starting demand.'
                +(f' Above the historical peak workload in {", ".join(x["above_peak"])}.' if x['above_peak'] else ''),
                'info' if s>=0 else 'warn' if gap>=0 else 'bad','Positive contribution' if s>=0 else 'Negative, but better than the current operation' if gap>=0 else 'Below the current operation')
        rows=[['<b>Expected case</b>','Starting point',_money(parts['start']['scenario'])]]
        rows+=[[f'<b>{WHAT[i]}</b>',SHOWN.get(i,lambda v:f'{round(100*v,1):g}%')(v),_money(e)] for i,v,e in parts['alone']]
        if abs(parts['rest'])>=1:
            rows.append(['<b>Combined effect</b>','The risk factors overlap'+('' if start=='Expected' else ', and the fee test carries over differently'),_money(parts['rest'])])
        table(['Risk factor','Value tested','Individual effect'],rows,['Contribution under stress','',_money(s)])
        on=R.on_time(delay)
        note(f'{on:.1%} on time with {delay} extra minute{"" if delay==1 else "s"} ({R.on_time():.1%} recorded).'
             +('' if minimum is None else ' Your minimum is '+('met.' if on>=minimum else 'missed.'))+' Kept apart from the money: delays are not turned into lost orders.','Delivery')
        download(pd.DataFrame([{'plan':name.replace('★ ',''),'set_up':describe(plan),'started_from':start,'night_orders':c['demand'],'kept_at_35_fee':c['response'] if plan['fee']==35 else None,
            'kept_after_closures':c['keep'],'closed_store_cost_saved':c['avoid'],'lost_to_poor_service':c['loss'],'extra_cost_per_order':c['extra'],'hours_open':hours,
            'extra_delay_minutes':delay,'on_time_share':round(on,4),'contribution':round(s,2),'unchanged_operation':round(b,2),'orders':round(x['orders'],2),
            'break_even_orders':x['break_even'],'cities_above_usual_peak':', '.join(x['above_peak'])}]),'combined_stress','Download this stress test (CSV)')
    st.caption('Hypothetical. Each value replaces the one in the starting case; nothing is added on top of it. Shorter hours keep the share of orders recorded in those hours and do not cut store costs.')

# ---------- Switching points ----------

UNIT={'demand':lambda v:f'{v:,.0f} orders','extra':lambda v:money(v)}
ROWS=[('closure','Demand retained where the first plan closes more stores','retention'),('response','Demand retained at the ₹35 fee','response35'),
      ('avoid','Closed-store cost saved','avoidable'),('demand','Night orders in 4 weeks','demand'),('extra','Extra cost per order','extra')]

def _switching(base,left,mine):
    a=S.assumptions('Expected')
    others={k:p for k,p in mine.items() if not S.same(p,S.RECOMMENDED_PLAN)}
    names=list(others)
    if st.session_state.get('cmp_versus') not in names:
        st.session_state.pop('cmp_versus',None)
    name=st.selectbox('Compare the recommended plan with',names,key='cmp_versus',**kept_at('cmp_versus',names))
    q=others[name]
    rec=S.RECOMMENDED_PLAN
    fewer=q if sum(q['sites'])<sum(rec['sites']) else rec
    more=rec if fewer is q else q
    lead=S.totals(S.run(base,rec))['scenario']-S.totals(S.run(base,q))['scenario']
    st.markdown(f'**In the Expected case, the recommended plan is {lakh(abs(lead))} {"ahead" if lead>=0 else "behind"}.** The order reverses only if one of these moves far enough:')
    other='the recommended plan' if lead<0 else name.replace('★ ','')
    rows=[]
    for key,label,field in ROWS:
        cities=[c for c,m,n in zip(S.CITIES,fewer['sites'],more['sites']) if m<n]
        if key=='closure' and not cities:
            continue
        v,now=R.switch_point(base,fewer,more,key),float(getattr(a,field))
        show=UNIT.get(key,lambda x:f'{100*x:.1f}%'.replace('.0%','%'))
        rows.append([f'<b>{label if key!="closure" else "Demand retained after closures: "+", ".join(cities)}</b>',show(now),
                     'No switch' if v is None else ('Below ' if v<now else 'Above ')+show(v)])
    table(['Assumption','Expected case assumes',f'{other[0].upper()+other[1:]} leads'],rows)
    note('One assumption moves; all others stay as in the Expected case. At the value shown the two plans are level; beyond it the order reverses. '
         '“No switch” = the order stays the same across the range tested: 0–100%, 0–30,000 orders, ₹0–58 per order. '
         +('Closure losses move only in the cities named. ' if any(m<n for m,n in zip(fewer['sites'],more['sites'])) else '')
         +('Fewer stores look better here partly because the model charges the same order loss for closing one store or two: test this before acting on it.'
           if fewer is q else ''),'Interpretation')
    good=left.head(10)
    if len(good):
        eff=R.efficient(left)
        st.markdown('**Trade-offs among operating plans that meet your limits**')
        table(['Operating plan','Assessment','Expected','Moderate','Lowest stress test'],[[f'<div style="white-space:normal"><b>{_set_up(r)}</b></div>','Retain: best on at least one measure' if eff[r.Index] else
               'Exclude: another plan is at least as good on all',_money(r.expected),_money(r.moderate),_money(r.worst)] for r in good.itertuples()])
        st.caption((f'Top {len(good)} of {len(left):,} by expected contribution. ' if len(left)>len(good) else '')+'A plan is retained if no other operating plan that meets your limits is at least as good on all three measures. No weights are used.')
    else:
        callout('No operating plan meets every limit you set, so there is no trade-off to weigh.','bad','NO FEASIBLE PLAN')
