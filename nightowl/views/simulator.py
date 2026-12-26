import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..model import PRESETS,CITIES,simulate
from ..data import OUT
from ..ui import cards,money,download,lakh,signed,steps,callout,note,section,table
from ..explain import PRESET_HELP,PLAN_NAME,OUTLOOK,SIM_STEPS,INPUT_HELP
from ..charts import show
from .. import theme as T
from .forecast import RANGE

BETTER,WORSE='#008C9E','#C0392B'     # validated diverging pair for "which setting matters most"
RECOMMENDED='3333 stores with ₹35 fee'
PERIODS=['Next 4 weeks (forecast)','Last 8 weeks (recorded)']
SHORT='shortlist'          # saved plans for this browser session
MAX_PLANS=3

def base_of(df):
    return df.query("city!='All' and band=='Night' and wk==0 and arm=='All'").set_index('city').join(pd.read_csv(OUT.with_name('screen.csv')).set_index('city'))

def _v(key,default):
    """Pass a default only when the widget has no stored value, so loading a saved plan never clashes with it."""
    return {} if key in st.session_state else {'value':default}

def render(df):
    steps(SIM_STEPS)
    base=base_of(df)
    ctrl,res=st.columns([2,3],gap='large')
    with ctrl:
        section('1 · Plan')
        preset=st.selectbox('Starting plan',list(PRESETS),key='sim_preset',format_func=PLAN_NAME.get,
                            help='A ready-made set-up to start from. You can change everything below.')
        st.caption(PRESET_HELP[preset])
        section('2 · Outlook')
        st.session_state.setdefault('sim_outlook','Expected')
        outlook=st.radio('Outlook',list(OUTLOOK),horizontal=True,key='sim_outlook',
                         label_visibility='collapsed',help=INPUT_HELP['outlook'])
        case,keep0,avoid0,why=OUTLOOK[outlook]
        st.caption(why)
        counts,fee=PRESETS[preset]
        section('3 · Main levers · start here')
        st.caption('Night stores per city (today 4 each)')
        grid=st.columns(2)
        sites=[grid[i%2].slider(c,1,4,key=preset+c,help=INPUT_HELP['stores'],**_v(preset+c,int(k))) for i,(c,k) in enumerate(zip(CITIES,counts))]
        if st.checkbox('Keep today’s fees',key=preset+'fee',help=INPUT_HELP['observed'],**_v(preset+'fee',fee is None)):
            fee=None
        else:
            fee=st.slider('Delivery fee per order (₹)',0,60,step=5,key=preset+'flat',help=INPUT_HELP['fee'],**_v(preset+'flat',fee or 0))
        rider=st.slider('Rider pay per order, change from today (₹)',-30,50,key=preset+'rider',help=INPUT_HELP['rider'],**_v(preset+'rider',0))
        with st.expander('More settings · leave as they are unless you have evidence'):
            period=st.radio('Demand period',PERIODS,key='sim_period',help=INPUT_HELP['period'])
            closing=any(x<4 for x in sites)          # as in Stage 8, closure losses apply only once a store closes
            keep=st.slider('Orders kept after store closures (%)',0,100,keep0 if closing else 100,
                           key=preset+outlook+('c' if closing else 'o')+'keep',help=INPUT_HELP['keep'])/100
            avoid=st.slider('Closed-store cost actually saved (%)',0,100,avoid0,key=preset+outlook+'avoid',help=INPUT_HELP['avoid'])/100
            basket=st.slider('Basket value change (%)',-40,50,key=preset+'basket',help=INPUT_HELP['basket'],**_v(preset+'basket',0))/100+1
            discount=st.slider('Extra discount per order (₹)',0,150,key=preset+'disc',help=INPUT_HELP['discount'],**_v(preset+'disc',0))
            hours=st.slider('Hours open from midnight',1,4,key=preset+'hours',help=INPUT_HELP['hours'],**_v(preset+'hours',4))
        with st.expander('What each plan means'):
            st.markdown('\n'.join(f'- **{PLAN_NAME[k]}** — {v}' for k,v in PRESET_HELP.items()))
    forecast=period==PERIODS[0]
    days=28 if forecast else 56
    n=RANGE[case] if forecast else base.orders.sum()
    def run(volume,retention,**k):
        a=dict(sites=sites,fee=fee,basket=basket,discount=discount,rider=rider,hours=hours,avoid=avoid)|k
        return simulate(base,a['sites'],a['fee'],volume,days,retention,a['basket'],a['discount'],a['rider'],a['hours'],a['avoid'])
    t=run(n,keep)
    b,s,i=(t[k].sum() for k in ('baseline','scenario','improvement'))
    unit=t.variable.sum()/t.orders.sum() if t.orders.sum() else None
    be=math.ceil(t.fixed.sum()/unit) if unit and unit>0 else None
    flagged=t.loc[t.exceeds_p95,'city'].tolist()
    stress=[]
    for factor in [.9,1,1.1]:
        s_=run(n*factor,keep)
        stress.append({'Demand':f'{factor:.0%}',**s_[['baseline','scenario','improvement']].sum().round(2).to_dict()})
    span=f'{days} nights'
    with res, st.container(key='sim_result'):
        section('4 · Result · simulated · '+' · '.join(f'{c[0]}{x}' for c,x in zip(CITIES,sites))+
                f' = {sum(sites)} stores · {outlook.lower()} outlook · {span}')
        cards([('Today',lakh(b)),('Your plan',lakh(s)),('Change',signed(i) if abs(i)>=0.5 else '₹0')])
        # Plain-English verdict, built only from the figures above
        if abs(i)<0.5:
            tone,head,msg='info','Same as today',f'{lakh(s)} over {span}. Move a lever to compare.'
        elif s>=0 and i>0:
            tone,head,msg='good','Makes money',f'{lakh(b)} today → {signed(s)} with your plan, over {span}.'
        elif i>0:
            tone,head,msg='warn','Better, but still loses money',f'Loss cut by {lakh(i)}; still {lakh(s)} over {span}.'
        else:
            tone,head,msg='bad','Worse than today',f'Profit falls by {lakh(-i)} to {lakh(s)} over {span}.'
        load,now=t.orders.sum()/(sum(sites)*days*hours),n/(16*days*4)
        if load>now*1.2:
            msg+=(f' Watch: each open store would handle {load:.1f} orders an hour, against {now:.1f} today'
                  +(f' (busiest in {", ".join(flagged)})' if flagged else '')+'. Check store capacity.')
        callout(msg,tone,head)
        if forecast:
            _outlooks(run,sites,outlook)
        _versus(run,n,outlook,sites,fee,s)
        _break_even(t,be,days,sites,hours)
        _save_box(plan_of(preset,sites,fee,rider,basket,discount,hours))
    st.divider()
    l,r=st.columns(2,gap='large')
    with l:
        st.subheader('Which setting matters most')
        _levers(run,n,keep,fee,sites,basket,discount,rider,hours,avoid,s,span)
    with r:
        worst=t.loc[t.scenario.idxmin()]
        st.subheader(f'By city: {worst.city} is weakest' if len(t) else 'By city')
        fig=go.Figure([go.Bar(name='Today',x=t.city,y=t.baseline,marker=dict(color='#9AA8B8',cornerradius=3),
                              customdata=[money(v,0) for v in t.baseline],hovertemplate='<b>%{x}</b> · today<br>%{customdata}<extra></extra>'),
                       go.Bar(name='Your plan',x=t.city,y=t.scenario,marker=dict(color=T.VIOLET,cornerradius=3),
                              customdata=[money(v,0) for v in t.scenario],hovertemplate='<b>%{x}</b> · your plan<br>%{customdata}<extra></extra>')])
        fig.update_layout(barmode='group')
        fig.update_yaxes(title_text=f'Profit over {span} (₹)',tickformat=',~r')
        fig.update_xaxes(type='category')
        show(fig,height=320,legend=True)
        note('Grey = today. Violet = your plan. Below zero = loss.','How to read it')
    st.caption('Why the Overview shows less for the recommended plan: it also assumes 5% fewer orders at a ₹35 fee. '
               'This Simulator does not reduce orders when the fee rises. Other simplifications: shorter hours scale '
               'demand linearly; open stores keep full nightly cost; break-even assumes the same city mix.')
    with st.expander('City detail and demand stress test'):
        st.dataframe(t.round(2).rename(columns={'city':'City','stores':'Stores','orders':'Orders','baseline':'Today (₹)',
                     'scenario':'Your plan (₹)','improvement':'Change (₹)','fixed':'Store costs (₹)','variable':'Earned before store costs (₹)',
                     'orders_per_store_hour':'Orders per store-hour','p95_per_hour':'Busiest 5% of past nights, per store-hour',
                     'exceeds_p95':'Busier than usual'}),hide_index=True)
        st.caption('Same settings at 90%, 100% and 110% of demand.')
        st.dataframe(pd.DataFrame(stress).rename(columns={'baseline':'Today (₹)','scenario':'Your plan (₹)','improvement':'Change (₹)'}),hide_index=True)
    download(t.assign(days=days,demand=n,fee='Observed' if fee is None else fee,retention=keep,basket_factor=basket,extra_discount=discount,rider_delta=rider,hours=hours,avoidability=avoid),'scenario')


def _outlooks(run,sites,current):
    """Same plan under all three outlooks (each with its own demand and store-closure assumptions)."""
    body=''
    closing=any(x<4 for x in sites)
    for name,(case,keep,avoid,_) in OUTLOOK.items():
        x=run(RANGE[case],keep/100 if closing else 1,avoid=avoid/100).scenario.sum()
        body+=(f'<div class="{"on" if name==current else ""}"><small>{name} · {RANGE[case]:,} orders</small>'
               f'<b class="{"pos" if x>=0 else "neg"}">{signed(x)}</b></div>')
    st.html(f'<div class="no-h">Your plan under each outlook · next 4 weeks</div><div class="no-strip">{body}</div>')


def _versus(run,n,outlook,sites,fee,s):
    counts,rfee=PRESETS[RECOMMENDED]
    rec=[int(x) for x in counts]
    if sites==rec and fee==rfee:
        st.html('<div class="no-be"><b>This is the recommended plan.</b> Change stores or fee to compare.</div>')
        return
    _,keep,avoid,_=OUTLOOK[outlook]
    x=run(n,keep/100,sites=rec,fee=rfee,avoid=avoid/100).scenario.sum()
    gap=s-x
    word='more' if gap>0 else 'less'
    st.html(f'<div class="no-be"><b>Vs the recommended plan</b> (3 stores per city, ₹35), same outlook: '
            f'it makes {signed(x)}; yours makes {lakh(abs(gap))} {word}.'
            +(' Fewer stores usually mean busier stores: check the warning above.' if gap>0 and sum(sites)<12 else '')
            +'</div>')


def _break_even(t,be,days,sites,hours):
    o=t.orders.sum()
    if not be:
        st.html('<div class="no-be">Break-even: not reachable. Each order loses money before store costs.</div>')
        return
    top=max(o,be)*1.15
    gap=o/be-1
    st.html(f'<div class="no-be"><b>Break-even:</b> {be:,} orders · your plan has {o:,.0f} ({gap:+.0%})'
            f'<div class="track"><div class="fill" style="width:{100*o/top:.1f}%"></div>'
            f'<div class="mark" style="left:{100*be/top:.1f}%"></div></div>'
            f'<div class="lg"><span>Violet = orders in your plan</span><span>Navy line = orders needed to break even</span></div></div>')


def _levers(run,n,keep,fee,sites,basket,discount,rider,hours,avoid,s,span):
    """One-at-a-time sensitivity: move each setting a fixed step, keep the rest, re-run the same simulate()."""
    closed=any(x<4 for x in sites)
    L=[('Orders 10% lower / higher',dict(volume=n*.9),dict(volume=n*1.1))]
    if fee is not None:
        L.append(('Fee ₹10 lower / higher',dict(fee=max(fee-10,0)),dict(fee=fee+10)))
    L+=[('Rider pay ₹5 higher / lower',dict(rider=rider+5),dict(rider=rider-5)),
        ('Baskets 10% smaller / larger',dict(basket=basket-.1),dict(basket=basket+.1)),
        ('Discount ₹10 more / less',dict(discount=discount+10),dict(discount=max(discount-10,0)))]
    if hours>1:
        L.append(('Close one hour earlier',dict(hours=hours-1),None))
    if closed:
        L+=[('10% fewer / more customers kept',dict(volume=n,retention=max(keep-.1,0)),dict(volume=n,retention=min(keep+.1,1))),
            ('10% less / more closed-store cost saved',dict(avoid=max(avoid-.1,0)),dict(avoid=min(avoid+.1,1)))]
    def go_(k):
        if k is None:
            return 0.0
        k=dict(k)
        return run(k.pop('volume',n),k.pop('retention',keep),**k).scenario.sum()-s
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
    fig.update_xaxes(range=[-lim,lim],title_text=f'Change in your plan’s profit over {span}',showticklabels=False,
                     zeroline=True,zerolinecolor='#9AA8B8',showgrid=False)
    fig.update_yaxes(type='category',showgrid=False,tickfont=dict(color=T.INK))
    show(fig,height=max(260,48*len(rows)+80),legend=True)
    top=rows[-1]
    note(f'Biggest effect: <b>{top[0].lower()}</b> ({signed(top[1])} to {signed(top[2])}). Each bar changes one '
         'setting by the amount shown; everything else stays as you set it.','How to read it')


# ---------- Plan shortlist (shared with the Executive Overview) ----------

def plan_of(preset,sites,fee,rider=0,basket=1.0,discount=0,hours=4):
    return dict(preset=preset,sites=[int(x) for x in sites],fee=fee,rider=int(rider),basket=round(float(basket),2),
                discount=int(discount),hours=int(hours))

RECOMMENDED_PLAN=plan_of(RECOMMENDED,[3,3,3,3],35)
TODAY_PLAN=plan_of('Observed policy',[4,4,4,4],None)

def _same(a,b):
    return all(a[k]==b[k] for k in ('sites','fee','rider','basket','discount','hours'))

def describe(p):
    """Plain-English set-up, e.g. '12 stores (B3 G3 H3 M3) · ₹35 fee · rider pay +₹5'."""
    t=[f'{sum(p["sites"])} stores ('+' '.join(f'{c[0]}{x}' for c,x in zip(CITIES,p['sites']))+')',
       'today’s fees' if p['fee'] is None else f'₹{p["fee"]} fee']
    if p['rider']:
        t.append(f'rider pay {"+" if p["rider"]>0 else "−"}₹{abs(p["rider"])}')
    if p['basket']!=1:
        t.append(f'baskets {p["basket"]-1:+.0%}')
    if p['discount']:
        t.append(f'+₹{p["discount"]} discount')
    if p['hours']<4:
        t.append(f'open until {p["hours"]} am')
    return ' · '.join(t)

def evaluate(base,p):
    """Profit over the next 28 nights under each outlook, and store workload (orders per store-hour, Expected)."""
    closing=any(x<4 for x in p['sites'])
    out={}
    for name,(case,keep,avoid,_) in OUTLOOK.items():
        t=simulate(base,p['sites'],p['fee'],RANGE[case],28,keep/100 if closing else 1,p['basket'],p['discount'],
                   p['rider'],p['hours'],avoid/100)
        out[name]=t.scenario.sum()
        if name=='Expected':
            out['load']=t.orders.sum()/(sum(p['sites'])*28*p['hours'])
    return out

def _saved():
    return st.session_state.setdefault(SHORT,[])

def _add(p):
    def f():
        plans=_saved()
        for q in plans+[dict(RECOMMENDED_PLAN,name='the recommended plan'),dict(TODAY_PLAN,name='Today')]:
            if _same(p,q):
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

def load(p):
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
        st.session_state[pre+'rider']=p['rider']
        st.session_state[pre+'basket']=round((p['basket']-1)*100)
        st.session_state[pre+'disc']=p['discount']
        st.session_state[pre+'hours']=p['hours']
        st.session_state['sim_preset']=pre
        st.session_state['sim_outlook']='Expected'
        st.session_state['sim_period']=PERIODS[0]
        st.session_state['nav']='Interactive Decision Simulator'
    return f

def _to_overview():
    st.session_state['nav']='Executive Overview'

def _save_box(p):
    plans=_saved()
    with st.container(key='sim_save'):
        l,r=st.columns([1,1.4])
        l.button('Save to shortlist',on_click=_add(p),disabled=len(plans)>=MAX_PLANS,key='sim_save_btn',
                 help='Saves stores, fee and cost settings. The Overview re-checks the plan under all three outlooks.')
        if plans:
            r.button(f'Compare {len(plans)} saved on the Overview  →',on_click=_to_overview,key='sim_compare_btn')
        else:
            r.caption(f'Save up to {MAX_PLANS} plans, then compare them on the Executive Overview.')

def shortlist_panel(df):
    """Executive Overview: today, the recommended plan and saved plans, worked out the same way."""
    base=base_of(df)
    plans=_saved()
    rows=[dict(TODAY_PLAN,name='Today',tag=''),dict(RECOMMENDED_PLAN,name='Recommended',tag='★ ')]+[dict(q,tag='') for q in plans]
    res=[evaluate(base,q) for q in rows]
    best=max(range(1,len(rows)),key=lambda i:res[i]['Expected'])
    safe=max(range(1,len(rows)),key=lambda i:res[i]['Cautious'])
    def cell(v,win=False):
        c='pos' if v>=0 else 'neg'
        return f'<span class="{c}">{"<b>" if win else ""}{signed(v)}{"</b>" if win else ""}</span>'
    now=res[0]['load']
    body=[]
    for i,(q,x) in enumerate(zip(rows,res)):
        body.append([f'<b>{q["tag"]}{q["name"]}</b>',describe(q),cell(x['Cautious'],i==safe and len(rows)>2),
                     cell(x['Expected'],i==best and len(rows)>2),cell(x['Optimistic']),
                     f'{x["load"]:.1f}'+('' if i==0 else f' ({x["load"]/now-1:+.0%})')])
    table(['Plan','Set-up','Cautious','Expected','Optimistic','Orders per store per hour'],body)
    if len(rows)>2:
        b,sf=rows[best],rows[safe]
        msg=(f'<b>{b["name"]}</b> makes the most under the expected outlook ({signed(res[best]["Expected"])})'
             +(f' and also holds up best if demand is weak ({signed(res[safe]["Cautious"])}).' if best==safe else
               f'. <b>{sf["name"]}</b> holds up best if demand is weak ({signed(res[safe]["Cautious"])}).'))
        if res[best]['load']>res[1]['load']*1.02:
            msg+=(f' But each {b["name"]} store would handle {res[best]["load"]:.1f} orders an hour, against '
                  f'{res[1]["load"]:.1f} for the recommended plan and {now:.1f} today: check store capacity before choosing it.')
        callout(msg,'info','Summary')
    else:
        st.caption('Build your own plan in the Simulator and press “Save to shortlist” to compare it here.')
    st.caption('Next 4 weeks, simulated. Cautious = low demand, 15% of a closed store’s customers lost. '
               'Optimistic = high demand, none lost. Orders per store per hour = how busy each open store would be '
               '(expected outlook), with the change from today.')
    st.caption('Why the recommended plan shows more here than in the box above: the box also expects 5% fewer orders '
               'at a ₹35 fee. Use this table to compare plans with each other.')
    if plans:
        for q in plans:
            a,b_,c,_=st.columns([1.1,1.2,1,3])
            a.markdown(f'**{q["name"]}**')
            b_.button('Open in Simulator',key='open_'+q['name'],on_click=load(q))
            c.button('Remove',key='rm_'+q['name'],on_click=_remove(q['name']))
        download(pd.DataFrame([{'plan':q['name'],'set_up':describe(q),**{('orders_per_store_hour' if k=='load' else k.lower()+'_4_weeks'):round(v,2) for k,v in x.items()},
                                } for q,x in zip(rows,res)]),'plan_shortlist',
                 'Download comparison (CSV)')
