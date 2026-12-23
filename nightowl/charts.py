import plotly.graph_objects as go
import streamlit as st

def show(fig):
    fig.update_layout(height=310,margin=dict(l=10,r=12,b=20,t=15),showlegend=False,
                      font=dict(color='#173450'),plot_bgcolor='white')
    fig.update_yaxes(gridcolor='#e8eef3',zerolinecolor='#afbfca')
    st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})

def bars(df,key,y,label):
    x=['W'+str(i) for i in df.wk] if key=='wk' else df[key]
    show(go.Figure(go.Bar(x=x,y=df[y],marker_color=['#C84539' if v<0 else '#08796F' for v in df[y]],
         hovertemplate='%{x}<br>'+label+' %{y:,.2f}<extra></extra>')))

def waterfall(r):
    show(go.Figure(go.Waterfall(x=['Net take','Fees','Riders','Packing','Stores','CM'],
        measure=['relative']*5+['total'],y=[r.revenue-r.fees,r.fees,-r.riders,-r.packaging,-r.fixed,0],
        increasing_marker_color='#08796F',decreasing_marker_color='#C84539',totals_marker_color='#234668',
        hovertemplate='%{x} · ₹%{y:,.2f}<extra></extra>')))
