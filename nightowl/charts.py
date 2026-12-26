import plotly.graph_objects as go
import streamlit as st
from . import theme as T
from .ui import money,lakh

AXIS={'city':'City','wk':'Week','arm':'Experiment group','band':'Hour band'}
ARM={'control':'Paid delivery (control)','free_delivery':'Free delivery'}

def show(fig,height=330,legend=False):
    fig.update_layout(template='nightowl',height=height,showlegend=legend)
    st.plotly_chart(fig,width='stretch',theme=None,config={'displayModeBar':False})

def _fmt(v,label):
    if '₹' in label:
        return money(v)
    if '%' in label:
        return f'{v:.1f}%'
    return f'{v:,.0f}' if float(v).is_integer() else f'{v:,.2f}'

def bars(df,key,y,label):
    x=['W'+str(i) for i in df.wk] if key=='wk' else [ARM.get(v,v) for v in df[key]]
    text=[_fmt(v,label) for v in df[y]]
    fig=go.Figure(go.Bar(x=x,y=df[y],text=text,textposition='outside',cliponaxis=False,
        textfont=dict(size=12,color=T.INK),customdata=text,
        marker=dict(color=[T.RED if v<0 else T.NAVY for v in df[y]],cornerradius=4),
        hovertemplate='<b>%{x}</b><br>'+label+': %{customdata}<extra></extra>'))
    fig.update_xaxes(title_text=AXIS.get(key,''),type='category')
    fig.update_yaxes(title_text=label,tickformat=',~r')
    show(fig)

def waterfall(r):
    steps=[('Commission','Zippto keeps 22% of the basket value after discounts',r.revenue-r.fees),
           ('Delivery fees','Fees paid by customers',r.fees),
           ('Rider pay','Paid to delivery riders',-r.riders),
           ('Packaging','₹7 per order',-r.packaging),
           ('Night stores','Fixed cost of keeping night stores open',-r.fixed)]
    total=sum(v for *_,v in steps)
    x=[s[0] for s in steps]+['Contribution']
    y=[s[2] for s in steps]+[0]
    text=[('+' if v>0 else '')+lakh(v) for *_,v in steps]+[lakh(total)]
    hover=[f'{d}<br>{money(v,0)} · {money(v/r.orders)} per order' for _,d,v in steps]+\
          [f'What is left after these costs<br>{money(total,0)} · {money(total/r.orders)} per order']
    fig=go.Figure(go.Waterfall(x=x,y=y,measure=['relative']*5+['total'],text=text,textposition='outside',
        cliponaxis=False,customdata=hover,hovertemplate='<b>%{x}</b><br>%{customdata}<extra></extra>',
        textfont=dict(size=12,color=T.INK),connector=dict(line=dict(color='#B8C4D2',width=1,dash='dot')),
        increasing=dict(marker=dict(color=T.TEAL)),decreasing=dict(marker=dict(color='#D9786E')),
        totals=dict(marker=dict(color=T.RED if total<0 else T.GREEN))))
    fig.update_yaxes(showticklabels=False,showgrid=False,zeroline=True)
    fig.update_xaxes(type='category')
    show(fig,height=360)