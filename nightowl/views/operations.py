import plotly.graph_objects as go
import streamlit as st
from .. import delivery as D
from .. import theme as T
from ..charts import show
from ..ui import callout,cards,download,label,note,table

ONE={'city':'city','wk':'week','arm':'customer group','band':'part of the day','store':'store','hour':'hour'}
MANY={'city':'cities','wk':'weeks','arm':'customer groups','band':'parts of the day','store':'stores','hour':'hours'}
LOAD={'quiet':'Typical hour or quieter','busy':'Busier than typical','above':'Above historical peak workload'}

def render(r,detail,key):
    s=D.summary(r.city,r.band,r.wk,r.arm)
    delay=s.late_minutes/s.late
    cards([('Delivered on time',f'{r.service:.2%}'),('Typical delivery time',f'{s.p50:g} min'),
           ('Late orders',f'{s.late:,.0f}'),('Late-order delay',f'{delay:.1f} min')])
    st.subheader(f'On-time rate {r.service:.0%}; average delay of late orders {delay:.1f} minutes')
    left,right=st.columns([3,2],gap='large')
    with left:
        _shape(r)
    with right:
        _times(r,s)
        _severity(r)
    if r.wk or r.arm!='All':
        st.caption('The chart and the “Length of delay” table use all 8 weeks and both customer groups. The cards and delivery times follow your filters.')
    st.subheader('On-time rate comparison')
    _compare(r,detail,key)
    if r.band!='Day':
        _busy(r)

def _shape(r):
    d=D.shape(r.city,r.band)
    share=100*d.orders/d.orders.sum()
    first,last=d.gap.min(),d.gap.max()
    x=[('≤' if g==first else '≥' if g==last else '')+(f'−{-g}' if g<0 else f'+{g}' if g else '0') for g in d.gap]
    said=[f'{-g} minutes{" or more" if g==first else ""} early' if g<0 else 'On the promised minute' if g==0 else
          f'{g} minutes{" or more" if g==last else ""} late' for g in d.gap]
    late=d.gap>0
    fig=go.Figure([go.Bar(name=name,x=[a for a,m in zip(x,mask) if m],y=share[mask],marker=dict(color=colour,cornerradius=3),
                          customdata=[(a,b) for a,b,m in zip(said,d.orders,mask) if m],
                          hovertemplate='<b>%{customdata[0]}</b><br>%{y:.1f}% of orders · %{customdata[1]:,} orders<extra></extra>')
                   for name,mask,colour in (('On time',~late,T.NAVY),('Late',late,'#D9786E'))])
    fig.update_layout(bargap=.12)
    fig.update_xaxes(type='category',categoryorder='array',categoryarray=x,tickangle=0,title_text='Minutes before (−) or after (+) the promised time')
    fig.update_yaxes(title_text='Share of orders (%)')
    show(fig,height=360,legend=True)

def _times(r,s):
    """Recorded against promised minutes. Day and night have different promises, so a mix has no single promise to compare with."""
    one=r.band!='All'
    def against(v):
        g=v-s.promised
        return 'on the promise' if abs(g)<.05 else f'{abs(g):.3g} min {"late" if g>0 else "early"}'
    rows=[[name,f'{v:.3g} min']+([against(v)] if one else []) for name,v in
          (('Half of orders',s.p50),('9 in 10',s.p90),('19 in 20',s.p95),('99 in 100',s.p99))]
    table(['Delivered within','Recorded time']+(['Variance to promise'] if one else []),rows)
    st.caption(f'Promised time: {s.promised:.0f} minutes. Average recorded time: {s.average:.1f} minutes.' if one else
               f'Promised time: 10 minutes by day, 15 at night. Average recorded time: {s.average:.1f} minutes.')

def _severity(r):
    d=D.shape(r.city,r.band).set_index('gap').orders
    n=d.sum()
    rows=[(k,d[(d.index>=a)&(d.index<=b)].sum()) for k,a,b in (('1–2 minutes',1,2),('3–5 minutes',3,5),('6 minutes or more',6,99))]
    table(['Length of delay','Orders','Share of all orders'],[[k,f'{v:,}',f'{v/n:.1%}'] for k,v in rows],
          ['All late orders',f'{sum(v for _,v in rows):,}',f'{sum(v for _,v in rows)/n:.1%}'])

def _compare(r,detail,key):
    options=([key] if len(detail)>1 else [])+[k for k in ('store','hour') if k!=key]
    if st.session_state.get('ops_compare') not in options:
        st.session_state['ops_compare']=options[0]
    by=st.radio('Comparison level',options,horizontal=True,key='ops_compare',format_func=lambda k:MANY[k].capitalize(),
                help='The first choice follows “Compare by” in the sidebar.')
    if by==key:
        d=detail.assign(late=detail.orders-detail.ontime,name=[label(key,v) for v in detail[key]])
    else:
        d=D.groups(by,r.city,r.band)
        d=d.assign(name=[f'{c} · {n}' for c,n in zip(d.city,d.name)] if by=='store' else [f'{int(n):02d}:00' for n in d.name])
        if r.wk or r.arm!='All':
            st.caption(f'{MANY[by].capitalize()} are compared over all 8 weeks and both customer groups, so each has enough orders to judge.')
    d=D.with_interval(d[['name','orders','late']].reset_index(drop=True))
    x=D.compare(d)
    low,high=d.name[x['lowest']],d.name[x['highest']]
    network=1-d.late.sum()/d.orders.sum()
    fig=go.Figure(go.Scatter(x=100*d.share,y=d.name,mode='markers',marker=dict(color=T.NAVY,size=10),
        error_x=dict(type='data',symmetric=False,array=100*(d.high-d.share),arrayminus=100*(d.share-d.low),color='#8A9BB3',thickness=2,width=0),
        customdata=list(zip(d.orders,d.late,100*d.low,100*d.high)),
        hovertemplate='<b>%{y}</b><br>%{x:.1f}% on time · likely range %{customdata[2]:.1f}–%{customdata[3]:.1f}%'
                      '<br>%{customdata[1]:,} late of %{customdata[0]:,} orders<extra></extra>'))
    fig.add_vline(x=100*network,line=dict(color=T.TEAL,dash='dash',width=1.5),annotation_text=f'Average {network:.1%}',
                  annotation_position='top',annotation_font=dict(color=T.INK,size=12))
    fig.update_yaxes(type='category',autorange='reversed',showgrid=False,tickfont=dict(color=T.INK))
    fig.update_xaxes(title_text='Orders delivered on time (%) · axis does not start at zero',showgrid=True,gridcolor=T.GRID)
    show(fig,height=max(230,25*len(d)+110))
    span=f'On-time rate ranges from {x["low"]:.1%} ({low}) to {x["high"]:.1%} ({high}).'
    if by=='band':
        callout(f'{span} These are not like for like: day orders are promised in 10 minutes and night orders in 15.','info','Different promises')
    elif x['reliable']:
        callout(f'{span} A gap of {x["gap"]:.1f} points is larger than chance alone would usually produce. '
                'The data shows where orders are late, not why.'
                +(' About 1 comparison in 20 looks like this by chance, so confirm it before acting.' if x['p']>=.01 else ''),
                'info',f'{MANY[by].capitalize()} differ')
    else:
        callout(f'{span} A gap of {x["gap"]:.1f} points is within what chance alone can produce, so this data does not single out '
                f'any {ONE[by]} as better or worse.','info',f'No reliable difference between {MANY[by]}')
    st.caption('Dots show the recorded share and lines its likely range. A difference is called reliable when chance alone would produce one '
               'this large less than 1 time in 20.')
    p='below 0.001' if x['p']<.001 else f'{x["p"]:.2f}' if x['p']>=.01 else f'{x["p"]:.3f}'
    with st.expander('Statistical test'):
        st.markdown(f'Chi-square test of equal on-time shares: p = {p}. Below 0.05 counts as reliable. Lines are 95% intervals.'.replace('p = below','p is below'))
    download(d.assign(on_time_pct=100*d.share,likely_low_pct=100*d.low,likely_high_pct=100*d.high).drop(columns=['share','low','high']),
             'on_time_by_'+by,'Download this comparison (CSV)')

def _busy(r):
    d=D.groups('workload',r.city,'Night').set_index('name').loc[list(LOAD)]
    x=D.compare(d)
    st.subheader('No reliable link between store workload and late delivery' if not x['reliable'] else 'On-time rate varies with store workload')
    table(['Store workload in that hour','Orders','On time','Average time','Average delay when late'],
          [[LOAD[k],f'{v.orders:,}',f'{1-v.late/v.orders:.1%}',f'{v.average:.1f} min',f'{v.late_minutes/v.late:.1f} min'] for k,v in d.iterrows()])
    note('This covers only workloads already recorded, with today’s 16 stores and riders. It does not show that delivery times would hold '
         'with fewer, busier stores: that needs a pilot.','Limitation')
    st.caption(f'Night orders, {"all four cities" if r.city=="All" else r.city}, all 8 weeks and both customer groups, whatever the week and group filters. '
               'Historical peak workload = the busiest 5% of past store-hours in each city.')
    with st.expander('Statistical test for workload'):
        st.markdown(f'Chi-square test of equal on-time shares across the three workloads: p = {x["p"]:.2f}. Below 0.05 counts as reliable.')
