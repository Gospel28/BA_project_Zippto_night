"""Adaptive sensitivity chart of the Decision Simulator. It follows the setting changed last, or the one chosen in its list.

Presentation only. Every plotted value comes from nightowl/sensitivity.py, which runs the shared Stage 8 calculation.
"""
import math
import plotly.graph_objects as go
import streamlit as st
from .. import scenario as S
from .. import sensitivity as V
from .. import theme as T
from ..charts import show
from ..feasibility import down
from ..ui import caption_row,kept_at,money,signed

PICK='sim_vary'                    # the variable on the chart; the settings write to it when they change
EACH={'rider':('Each extra ₹1 of rider expenditure per order',1),'response':('Each extra point of demand retained at the fee',1),
      'demand':('Each extra 1,000 orders of demand',1000),'keep':('Each extra point of demand retained after closures',1),
      'avoid':('Each extra point of closed-store cost saved',1),'basket':('Each 1% on the average order value',1),
      'discount':('Each extra ₹1 of discount per order',1),'loss':('Each further 1% of orders lost',1),'cost':('Each further ₹1 of cost per order',1)}

def follow(key):
    """on_change of a setting: show this variable on the chart."""
    def f():
        st.session_state[PICK]=key
    return f

def full(v):
    return signed(v,lambda z:money(z,0))

def name_of(key,v,paid=0):
    """A value of the variable in words, as on its control. Rider expenditure is the total: the recorded amount plus the change."""
    if key=='rider':
        return money(paid+v,0 if abs(paid+v-round(paid+v))<.005 else 2)
    if key in V.RUPEES:
        return money(v,0 if float(v).is_integer() else 2)
    if key=='basket':
        return f'{v:+.1f}%'.replace('.0%','%').replace('-','−').replace('+0%','no change')
    if key in V.SHARES:
        return S._pc(v/100) if key=='response' else f'{v:.1f}%'.replace('.0%','%')
    if key=='fee':
        return 'Existing policy' if v is None else 'Free' if v==0 else S.rupees(v)
    if key=='hours':
        return f'Until {v} am'
    return f'{v} min' if key==V.DELAY else f'{v:,.0f}'

def safe(key,v,rising):
    """A limit rounded so that keeping to the figure shown is always enough."""
    digits=0 if key=='demand' else 2 if key in V.RUPEES else 1
    return -down(-v,digits) if rising else down(v,digits)

def reading(r,x,span,paid):
    """What the chart shows, in two or three short sentences built from its own figures."""
    key,now=r['key'],r['now']
    if key==V.DELAY:
        return (f'If every night order arrived {now} minute{"" if now==1 else "s"} later, <b>{r["result"]:.1%}</b> would be on time, against {r["y"][0]:.1%} recorded.' if now else
                f'<b>{r["y"][0]:.1%}</b> were on time. One extra minute per order would leave {r["y"][1]:.1%}, two would leave {r["y"][2]:.1%}.')+\
               ' Hypothetical: no data links rider pay or closures to delivery speed, so contribution does not change here.'
    if r['kind']==V.BARS:
        up=[name_of(key,v) for v,y in zip(r['x'],r['y']) if y>=0]
        best=max(range(len(r['x'])),key=lambda i:r['y'][i])
        label=(lambda t:t) if key in ('fee','hours') else (lambda t:f'{t} store{"" if t=="1" else "s"}')
        text=f'<b>{label(name_of(key,r["x"][best]))}</b> projects the most ({full(r["y"][best])})'+('.' if r['x'][best]!=now else ', and is selected.')
        text+=(' No option shown reaches break-even.' if not up else ' All options are positive.' if len(up)==len(r['x']) else f' Positive: {", ".join(up)}.')
        if key=='fee':
            return text+' Only ₹25 was tested on customers; ₹35 is a planning assumption.'+(
                f' {S.rupees(now)} rests on the hypothetical {S._pc(x.plan["response"])} of demand retained.' if S.is_custom(now) else '')+' Other fees are left out: there is no evidence on demand.'
        busy=[name_of(key,v) for v,a in zip(r['x'],r['above']) if (key[len(V.STORE):] in a if key.startswith(V.STORE) else a)]
        if key=='hours':
            return text+' Shorter hours lose the orders recorded in those hours and do not cut store costs.'
        return text+(f' ▲ With {" or ".join(busy)}, stores there would exceed their historical peak workload.' if busy else '')+' Results with few stores are likely too favourable: the model loses the same share of orders however many close.'
    text,scale=EACH[key]
    move=r['per_unit']*scale
    if abs(move)<.005 and x.run()['orders']<=0:
        return 'This setting does not change the result, because the plan has no orders. Raise the share of demand retained to see an effect.'
    t=f'{text} {"adds" if move>=0 else "removes"} {money(abs(move),0)} over {span}. '
    if r['even'] is None:
        t+=('Contribution stays positive across the whole range of this setting.' if r['result']>=0 else 'No value of this setting alone brings the plan to break-even.')
    else:
        rising=move>0
        limit=safe(key,r['even'],rising)
        extra=f' ({signed(limit,money)} on the {name_of(key,0,paid)} base)' if key=='rider' else ''
        met=r['result']>=0
        t+=f'<b>Break-even: {"at least" if rising else "at most"} {name_of(key,limit,paid)}</b>{extra}. The selected {name_of(key,now,paid)} {"meets" if met else "misses"} it.'
    if r['level'] is not None and abs(r['level']-now)>1e-6 and key!='demand' and S.is_changed(x.plan):
        t+=f' At {name_of(key,safe(key,r["level"],move>0),paid)} the plan would only match the current operation.'
    if key in ('loss','cost') and (x.loss or x.cost):
        t+=' The headline result does not include these further risks.'
    return t

def _line(r,paid,span):
    key,at,y,now=r['key'],r['x'],r['y'],r['now']
    late=key==V.DELAY
    say=(lambda v:f'{v:.1%}') if late else full
    good=[late or v>=0 for v in y]
    chosen=[v==now for v in at]
    fig=go.Figure(go.Scatter(x=at,y=y,mode='markers',marker=dict(opacity=1,size=[15 if c else 8 for c in chosen],color=[T.NAVY if late else T.TEAL if g else T.CORAL for g in good],
        line=dict(color='white',width=[2 if c else 0 for c in chosen])),customdata=[[name_of(key,v,paid),say(c)] for v,c in zip(at,y)],
        hovertemplate='<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>',zorder=3))
    even=None if late else r['even'] if r['even'] is not None and at[0]<=r['even']<=at[-1] else None
    points=sorted([*zip(at,y),*([(even,0.0)] if even is not None else [])])
    parts=[(points,T.NAVY)] if late else [([p for p in points if p[1]>=0],T.TEAL),([p for p in points if p[1]<=0],T.CORAL)]
    for part,colour in parts:
        if len(part)>1:
            fig.add_scatter(x=[p[0] for p in part],y=[p[1] for p in part],mode='lines',line=dict(color=colour,width=3),hoverinfo='skip',zorder=2)
    span_y=(max(*y,0)-min(*y,0)) or 1
    low,high=min(*y,0)-.16*span_y,max(*y,0)+.2*span_y
    width=at[-1]-at[0]
    fig.add_scatter(x=[now,now],y=[low,r['result']],mode='lines',line=dict(color=T.MUTED,width=1,dash='dot'),hoverinfo='skip',zorder=1)
    if not late:
        fig.add_hline(y=0,line=dict(color='#778D9A',width=1.4))
    if even is not None:
        fig.add_scatter(x=[even],y=[0],mode='markers',marker=dict(symbol='line-ns',size=16,line=dict(color=T.INK,width=2.5)),
                        customdata=[name_of(key,safe(key,even,r['per_unit']>0),paid)],hovertemplate='<b>Break-even: %{customdata}</b><extra></extra>',zorder=4)
    # The figure sits where the line is not: above on the side the line falls towards, or below on the side it comes from
    falls=y[-1]<=y[0]
    above=late or r['result']>=0
    right=above==falls
    if (right and now>at[0]+.7*width) or (not right and now<at[0]+.3*width):
        above,right=not above,not right
    fig.add_annotation(x=now,y=r['result'],text=f'<b>{say(r["result"])}</b>',showarrow=False,yshift=15 if above else -15,xshift=9 if right else -9,xanchor='left' if right else 'right',
                       font=dict(size=15,color=T.INK if late else T.TEAL if r['result']>=0 else T.RED))
    step=max(1,math.ceil(len(at)/6))
    unit=max(b-a for a,b in zip(at,at[1:]))*step                    # labels at round values, counted from zero
    ticks=[v for v in at if abs(v/unit-round(v/unit))<1e-9]
    fig.update_xaxes(tickvals=ticks,ticktext=[name_of(key,v,paid).replace('no change','0%') for v in ticks],tickangle=0,range=[at[0]-.03*width,at[-1]+.03*width],zeroline=False,
                     title_text='Extra minutes per night order' if late else V.NAMES[key]+(f' ({money(paid,0)} base + change)' if key=='rider' else ''))
    fig.update_yaxes(range=[0,1] if late else [low,high],tickformat='.0%' if late else ',~r',nticks=5,zeroline=False,title_text='')
    return fig

def _bars(r):
    key,y=r['key'],r['y']
    names=[name_of(key,v) for v in r['x']]
    chosen=[v==r['now'] for v in r['x']]
    above=['' if not a else 'Above the historical peak workload: '+', '.join(a) for a in r['above']]
    fig=go.Figure(go.Bar(x=names,y=y,width=.55,marker=dict(color=[T.TEAL if v>=0 else T.CORAL for v in y],cornerradius=3,opacity=[1 if c else .5 for c in chosen],
        line=dict(color=T.INK,width=[2 if c else 0 for c in chosen])),text=[f'<b>{full(v)}</b>' if c else full(v) for v,c in zip(y,chosen)],textposition='outside',cliponaxis=False,constraintext='none',
        textfont=dict(size=12,color=T.INK),customdata=list(zip([full(v) for v in y],above)),hovertemplate='<b>%{x}</b><br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>'))
    gap=(max(*y,0)-min(*y,0)) or 1
    fig.add_hline(y=0,line=dict(color='#778D9A',width=1.4))
    fig.update_xaxes(type='category',title_text=V.NAMES[key]+' · outlined = selected',tickangle=0)
    if key=='hours':
        fig.update_xaxes(tickvals=names,ticktext=[n.replace('Until ','') for n in names],title_text='Open from midnight until · outlined = selected')
    fig.update_yaxes(range=[min(*y,0)-.16*gap,max(*y,0)+.16*gap],tickformat=',~r',nticks=5,zeroline=False,title_text='')
    return fig

def panel(x,span,paid):
    """x: sensitivity.Setting with the plan on screen. paid: recorded rider pay per order."""
    keys=V.options(x)
    if st.session_state.get(PICK,keys[0]) not in keys:         # for example closures were undone
        st.session_state[PICK]=keys[0]
    l,r=st.columns([1.3,1],vertical_alignment='center')
    with l:
        caption_row('Sensitivity of the selected plan')
    key=r.selectbox('Variable on the chart',keys,key=PICK,**kept_at(PICK,keys),format_func=V.NAMES.get,label_visibility='collapsed',
                    help='Follows the setting you changed last. Choose another variable here.')
    found=V.result(x,key,st.session_state.get('sim_delay',0))
    fig=_bars(found) if found['kind']==V.BARS else _line(found,paid,span)
    fig.update_layout(meta='sensitivity: '+key,margin=dict(l=4,r=8,t=8,b=4))
    show(fig,height=238)
    st.html(f'<div class="no-cap read">{"Share of night orders on time" if key==V.DELAY else f"Contribution in ₹ over {span}; all other settings as selected"}</div><div class="no-say">{reading(found,x,span,paid)}</div>')
