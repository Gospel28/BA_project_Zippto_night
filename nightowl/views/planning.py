"""Planning checks inside the Decision Simulator: store workload, service risk and plan screening.

Presentation only. Figures come from nightowl/feasibility.py, which uses the shared Stage 8 calculation.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from .. import feasibility as F
from .. import theme as T
from ..charts import show
from ..scenario import CASES,NIGHTS,RECOMMENDED,RECOMMENDED_PLAN,_pc,describe_stores,factors,plan_of,rupees,same,totals
from ..ui import callout,cards,download,kept,kept_at,lakh,money,note,signed,table
from .adaptive import follow
from .decision import everything

VIEWS=['Key drivers','Store workload','Service risk','Plan screening','Plan and risk comparison']
BENCHMARK=('The historical peak workload is a benchmark from past demand, not a measured capacity. Past data cannot show whether delivery times would '
           'hold with fewer stores, so check riders, picking and store space in the pilot.')
WORST,MID,BEST='#E08D83','#F3F5F8','#7FC4CC'      # tints of the dashboard's red–teal pair, light enough for dark text

def _names(cities):
    return cities[0] if len(cities)==1 else ', '.join(cities[:-1])+' and '+cities[-1]


# ---------- Store workload ----------

def workload_panel(t,hours,outlook):
    w=F.workload(t,hours)
    past,plan=F.overall(w,'past_above'),F.overall(w,'plan_above')
    top=w.loc[w.of_peak.idxmax()]
    above,beyond=w[w.status!='Within historical peak workload'].city.tolist(),w[w.status.str.contains('highest')].city.tolist()
    st.subheader(f'{_names(above)} would run above the historical peak workload' if above else
                 f'All cities remain within their historical peak workload; {top.city} is highest at {top.of_peak:.0%}')
    more=(f' About {plan:.0%} of store-hours would go above the historical peak workload, against {past:.0%} recorded.')
    if beyond:
        callout(f'In the busiest hour, stores in {_names(beyond)} would average more orders than in any hour ever recorded there.{more}',
                'bad','Above the highest recorded workload')
    elif above:
        callout(f'In the busiest hour, stores in {_names(above)} would average more orders than their historical peak workload.{more}','warn','Fails the workload check')
    else:
        callout(f'On an average night, every city stays within its historical peak workload, even in the busiest hour.{more}',
                'warn' if plan>past else 'info','Passes the workload check'+(', but peaks become more frequent' if plan>past else ''))
    fig=go.Figure([
        go.Bar(name='Selected plan, busiest hour',y=w.city,x=w.busiest,orientation='h',width=.5,marker=dict(color=T.TEAL,cornerradius=3),
               text=[f'{v:.1f}' for v in w.busiest],textposition='inside',insidetextanchor='start',textfont=dict(color='white',size=12),
               customdata=[f'{v:.0%}' for v in w.of_peak],
               hovertemplate='<b>%{y}</b> · busiest hour<br>%{x:.1f} orders per store · %{customdata} of the historical peak workload<extra></extra>'),
        go.Scatter(name='Historical peak workload',y=w.city,x=w.usual_peak,mode='markers',marker=dict(symbol='line-ns',size=30,line=dict(color=T.INK,width=3)),
                   hovertemplate='<b>%{y}</b> · historical peak workload<br>%{x:.1f} orders per store<extra></extra>'),
        go.Scatter(name='Highest recorded hour',y=w.city,x=w.highest,mode='markers',marker=dict(symbol='diamond',size=11,color='#8A9BB3'),
                   hovertemplate='<b>%{y}</b> · highest recorded<br>%{x:.0f} orders per store<extra></extra>')])
    fig.update_yaxes(type='category',autorange='reversed',showgrid=False,ticksuffix='  ',tickfont=dict(color=T.INK))
    fig.update_xaxes(title_text='Orders per open store in one hour',rangemode='tozero',showgrid=True,gridcolor=T.GRID)
    show(fig,height=300,legend=True)
    table(['City','Open stores','Average hour','Busiest hour','Historical peak workload','Highest recorded','Past hours above historical peak workload','Hours above peak with this plan','Status'],
          [[r.city,r.stores,f'{r.average:.1f}',f'{r.busiest:.1f}',f'{r.usual_peak:.1f}',f'{r.highest:.0f}',
            f'{r.past_above:.1%} <small>({r.hours_above} of {r.store_hours})</small>',f'{r.plan_above:.1%}',
            ('✓ ' if r.status.startswith('Within') else '▲ ')+r.status] for r in w.itertuples()])
    note(BENCHMARK,'Limitation')
    st.caption(f'{outlook} case. Orders per store per hour. Busiest hour = the average of the busiest clock hour, so single nights can be higher. '
               'Historical peak workload = the busiest 5% of past store-hours (95th percentile). '
               '“Hours above peak with this plan” scales every recorded store-hour to the plan’s average workload; it assumes quiet and busy nights grow alike.')
    download(w.rename(columns={'average':'average_orders_per_store_hour','busiest':'busiest_hour_orders_per_store','of_peak':'busiest_hour_vs_usual_peak',
             'reached':'share_of_past_hours_at_least_this_busy','past_above':'share_of_past_hours_above_usual_peak',
             'plan_above':'share_above_usual_peak_scaled_to_plan'}).assign(outlook=outlook,open_hours=hours),'store_workload')


# ---------- Service risk ----------

def _included(plan,applied):
    t=[]
    if any(n<4 for n in plan['sites']) and applied['retention']<1:
        t.append(f'{1-applied["retention"]:.0%} of orders lost where a store closes')
    if applied['price_response']<1:
        t.append(f'{_pc(1-applied["price_response"])} lost at the {rupees(plan["fee"])} fee')
    t.append(f'{1-applied["service_retention"]:.0%} lost to slower delivery' if applied['service_retention']<1 else 'no loss from slower delivery')
    t.append(f'₹{applied["extra_cost"]:.0f} extra cost per order' if applied['extra_cost'] else 'no extra cost per order')
    return ', '.join(t)

def risk_panel(run,x,plan,outlook,applied,span):
    """x: totals of the plan without extra risk. run: the Simulator's own calculation with its current settings."""
    st.html(f'<div class="no-be"><b>Included in the result ({outlook} case):</b> {_included(plan,applied)}. '
            'The sliders add to this. Enter only what you expect on top, so nothing is counted twice.</div>')
    l,r=st.columns(2,gap='large')
    loss=l.slider('Further orders lost to poor service (%)',0,20,key='risk_loss',on_change=follow('loss'),**kept('risk_loss',0),help='On top of losses already in the case. 0 = no change.')/100
    cost=r.slider('Further cost per order (₹)',0,20,key='risk_cost',on_change=follow('cost'),**kept('risk_cost',0),help='For example extra rider pay or support. On top of costs already in the case. 0 = no change.')
    after=run(loss=loss,cost=cost).scenario.sum() if loss or cost else x['scenario']
    lim=F.risk_limits(x,loss,cost)
    st.subheader(('Contribution with these risks' if loss or cost else 'Contribution before further risk')+f': {lakh(after)} over {span}')
    none='None'
    cards([('Contribution with these risks',lakh(after)),
           ('Break-even order loss',none if lim['max_loss'] is None else f'{F.down(100*lim["max_loss"],1):.1f}%'),
           ('Maximum extra cost per order',none if lim['max_cost'] is None else money(F.down(lim['max_cost'],2))),
           ('Maximum extra cost, total',none if lim['budget'] is None else money(F.down(lim['budget'],0),0))],'risk')
    if x['scenario']<0:
        callout(f'This plan is already below zero in the {outlook} case ({lakh(x["scenario"])}), before any further risk.','bad','No tolerance for service problems')
    elif after<0:
        callout(f'These risks cost {lakh(x["scenario"]-after)}, more than the {lakh(x["scenario"])} the plan was projected to make.','bad','Contribution falls below zero')
    else:
        callout(f'Without further cost, the plan breaks even once {F.down(100*F.risk_limits(x)["max_loss"],1):.1f}% more orders are lost. Without further losses, '
                f'it can absorb up to {money(F.down(F.risk_limits(x)["max_cost"],2))} more per order. Both together leave less room.','warn' if (thin:=F.risk_limits(x)['max_loss']<.1) else 'info',('Limited tolerance' if thin else 'Tolerance')+' for service problems')
    steps=list(range(0,21,2))
    z=[[F.with_risk(x,a/100,c) for c in steps] for a in steps]
    top=max(1,max(abs(v) for row in z for v in row))
    line=[(c/10,100*m) for c in range(0,201) if (m:=F.risk_limits(x,0,c/10)['max_loss']) is not None and m<=.20]
    fig=go.Figure(go.Heatmap(x=steps,y=steps,z=z,zmin=-top,zmax=top,zmid=0,colorscale=[[0,WORST],[.5,MID],[1,BEST]],xgap=2,ygap=2,
        text=[[f'{v/1000:+,.0f}'.replace('-','−') for v in row] for row in z],texttemplate='%{text}',textfont=dict(color=T.INK,size=12),
        customdata=[[signed(v) for v in row] for row in z],showscale=False,name='Contribution',
        hovertemplate='%{y}% further orders lost · ₹%{x} further cost per order<br><b>%{customdata}</b><extra></extra>'))
    if line:
        fig.add_scatter(x=[p[0] for p in line],y=[p[1] for p in line],mode='lines',line=dict(color=T.INK,width=2),name='Break-even',hoverinfo='skip',showlegend=True)
    fig.add_scatter(x=[cost],y=[100*loss],mode='markers',marker=dict(symbol='circle-open',size=38,color=T.VIOLET,line=dict(color=T.VIOLET,width=3)),name='Selected risk level',
                    customdata=[signed(after)],hovertemplate='Selected risk level<br><b>%{customdata}</b><extra></extra>',showlegend=True)
    fig.update_xaxes(title_text='Further cost per order (₹)',tickvals=steps,range=[-1,21],showgrid=False,zeroline=False)
    fig.update_yaxes(title_text='Further orders lost (%)',tickvals=steps,range=[-1,21],showgrid=False,zeroline=False)
    show(fig,height=460,legend=True)
    note(f'Each cell is the plan’s contribution over {span} in thousands of rupees. Teal = positive, red = negative. '
         +('The black line is break-even.' if line else 'No cell reaches break-even.'),'Interpretation')
    st.caption('These sliders affect only this section. The result above, saved plans and the Overview do not change. Simulated: the data does not '
               'show how service problems would change demand or cost, so the inputs are yours. Lost orders are spread evenly across cities.')
    download(pd.DataFrame([{'further_orders_lost_pct':a,'further_cost_per_order':c,'contribution':round(v,2),'outlook':outlook}
                           for a,row in zip(steps,z) for c,v in zip(steps,row)]),'service_risk')


# ---------- Plan screening ----------

def screened(base):
    """The screened set-ups. The plan comparison needs the same rows with more columns, so one stored result serves both."""
    return everything(base)

def _set_up(r):
    return f'{r.stores} stores ({describe_stores(r.sites)}) · {F.FEE_NAME[r.fee]}'

def _is_recommended(r):
    return same(plan_of(RECOMMENDED,r.sites,r.fee),RECOMMENDED_PLAN)

def _why_not(r):
    t=[] if r.positive else [f'projected {"loss of "+lakh(-r.expected) if r.expected<0 else "result of zero"}']
    if r.above:
        t.append(f'above historical peak workload in {_names(r.above)}')
    text=' and '.join(t)
    return text[0].upper()+text[1:]

def screening_panel(base,open_plan):
    d=screened(base)
    good=d[d.passes]
    st.subheader(f'{len(good)} of {len(d):,} operating plans pass both checks')
    st.html('<div class="no-be"><b>Screening criteria, without scoring:</b> a positive contribution in the Expected case, and no city above its historical peak workload. '
            'Plans that pass are listed by expected contribution. These results do not depend on the sliders above.</div>')
    cards([('Operating plans screened',f'{len(d):,}'),('Positive contribution',f'{d.positive.sum():,}'),
           ('Within historical peak workload',f'{d.within.sum():,}'),('Pass both checks',f'{len(good):,}')],'screen')
    _map(d)
    if good.empty:
        callout('No operating plan passes both checks.','bad','No qualifying plans')
    else:
        _qualifying(good,open_plan,d)
    st.subheader(f'{len(d)-len(good):,} operating plans rejected')
    why=d[~d.passes].result.value_counts()
    pick=st.selectbox('Reason',['All reasons',*why.index],format_func=lambda k:f'{k} · {why.sum() if k=="All reasons" else why[k]:,}',key='screen_reason')
    bad=d[~d.passes & ((d.result==pick)|(pick=='All reasons'))]
    st.dataframe(pd.DataFrame({'Stores':[F.store_code(x) for x in bad.sites],'Total stores':bad.stores.values,'Fee':[F.FEE_NAME[f] for f in bad.fee],
        'Expected (₹)':bad.expected.round().values,'Cautious (₹)':bad.cautious.round().values,'Busiest hour vs historical peak workload':[f'{v:.0%}' for v in bad.of_peak],
        'Reason for rejection':[_why_not(r) for r in bad.itertuples()]}),hide_index=True,height=300)
    note('Many rejected operating plans project more money than those that pass, because closing stores saves cost. They were rejected because the '
         'remaining stores would be busier than their historical peak workload. '+BENCHMARK,'Rejected operating plans with higher contribution')
    st.caption(f'Simulated, {NIGHTS} nights at forecast demand (23 Nov – 20 Dec 2026). Screened: 1 to 4 stores in each of 4 cities (256 mixes) × 4 fee policies: the existing delivery-fee policy, free delivery, ₹25 and ₹35. '
               'Other fees are left out because there is no evidence on how customers would react. The model loses the same share of a city’s orders '
               'whether one store closes or three, so results for 1 or 2 stores per city are likely too favourable. B, G, H, M = Bengaluru, Gurugram, Hyderabad, Mumbai.')
    download(pd.DataFrame({'stores':[F.store_code(x) for x in d.sites],'total_stores':d.stores,'fee':[F.FEE_NAME[f] for f in d.fee],
        'result':d.result,'expected_4_weeks':d.expected.round(2),'cautious_4_weeks':d.cautious.round(2),'expected_orders':d.orders.round(2),
        'break_even_orders':d.break_even,'busiest_city':d.tight_city,'busiest_hour_vs_usual_peak':d.of_peak.round(4),
        'cities_above_usual_peak':[', '.join(x) for x in d.above]}),'plan_screening','Download all screened operating plans (CSV)')

def _map(d):
    fig=go.Figure()
    rec=d.apply(_is_recommended,axis=1)
    for name,mask,mark in (('Rejected',~d.passes,dict(color='#A9B5C4',size=7,opacity=.55)),
                           ('Passes both checks',d.passes & ~rec,dict(color=T.TEAL,size=11,line=dict(color='white',width=1.5))),
                           ('Recommended plan',rec,dict(color=T.VIOLET,size=17,symbol='star',line=dict(color='white',width=1.5)))):
        p=d[mask]
        fig.add_scatter(x=100*p.of_peak,y=p.expected,mode='markers',name=name,marker=mark,
                        customdata=[(_set_up(r),signed(r.expected),r.tight_city,r.result) for r in p.itertuples()],
                        hovertemplate='<b>%{customdata[0]}</b><br>Expected: %{customdata[1]}<br>%{customdata[2]} busiest at %{x:.0f}% of historical peak workload'
                                      '<br>%{customdata[3]}<extra></extra>')
    fig.add_vline(x=100,line=dict(color=T.INK,width=1.5,dash='dash'),annotation_text='Historical peak workload',annotation_position='top right',annotation_font=dict(color=T.INK,size=12))
    fig.add_hline(y=0,line=dict(color=T.INK,width=1.5,dash='dash'))
    fig.update_xaxes(title_text='Busiest hour in the busiest city, as % of its historical peak workload',showgrid=True,gridcolor=T.GRID,ticksuffix='%')
    fig.update_yaxes(title_text='Expected contribution, 4 weeks (₹)',tickformat=',~r')
    show(fig,height=400,legend=True)
    note('Each dot is one operating plan. Only the top-left area passes: above zero and left of the historical peak workload. Hover for details.','Interpretation')

def _qualifying(good,open_plan,d):
    st.subheader('Qualifying plans and rationale')
    rows=[]
    for r in good.itertuples():
        rows.append([('★ ' if _is_recommended(r) else '')+f'<b>{r.stores} stores</b><br><small>{describe_stores(r.sites)} · {F.FEE_NAME[r.fee]}</small>',
                     f'<div style="min-width:200px">{lakh(r.earned)} earned from {r.orders:,.0f} orders covers {lakh(r.store_costs)} of store costs. '
                     f'Orders are {r.orders/r.break_even-1:.1%} above break-even.</div>',
                     f'<div style="text-align:left;min-width:170px">{r.tight_city} is busiest: {r.tight_busiest:.1f} orders an hour per store, historical peak workload {r.tight_peak:.1f}</div>',
                     f'<span style="white-space:nowrap" class="{"pos" if r.expected>=0 else "neg"}"><b>{signed(r.expected)}</b></span>',
                     f'<span style="white-space:nowrap" class="{"pos" if r.cautious>=0 else "neg"}">{signed(r.cautious)}</span>'])
    table(['Plan','Cost coverage','<div style="text-align:left">Within historical peak workload</div>','Expected','Cautious'],rows)
    t=[]
    if (good.cautious<0).all():
        t.append(f'All {len(good)} lose money in the Cautious case.' if len(good)>1 else 'It loses money in the Cautious case.')
    elif (good.cautious<0).any():
        t.append(f'{(good.cautious<0).sum()} of {len(good)} lose money in the Cautious case.')
    busy=good.above_high_demand.map(len)>0
    if busy.any():
        t.append(('All' if busy.all() else f'{busy.sum()}')+' would go above the historical peak workload in at least one city if demand is high.')
    if (good.fee==35).all():
        t.append('All use the ₹35 fee, which has not been tested on customers.')
    t.append(f'{len(good)} of {len(d):,} is a count of operating plans, not a chance of success. Passing the checks makes a plan worth piloting, not proven.')
    callout(' '.join(t),'warn','Remaining risks')
    l,r=st.columns([2,1],vertical_alignment='bottom')
    i=l.selectbox('Plan to open',range(len(good)),format_func=lambda k:_set_up(good.iloc[k]),key='screen_pick')
    p=good.iloc[i]
    r.button('Open in the Simulator  →',key='screen_open',on_click=open_plan(plan_of(RECOMMENDED,p.sites,p.fee)))
