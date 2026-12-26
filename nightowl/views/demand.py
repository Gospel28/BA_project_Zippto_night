import streamlit as st
from ..charts import bars
from ..ui import cards,money,note,label
from ..story import CLOCK_HOURS,NIGHTS,per_clock_hour,per_recorded_hour,recorded_hours

def render(r,detail,key):
    cards([('Orders',f'{r.orders:,.0f}'),('Average basket value',money(r.aov)),('Repeat customers',f'{r.repeat_rate:.2%}')])
    word={'Night':'night orders','Day':'day orders','All':'orders'}[r.band]
    daytime='daytime ' if r.band=='Day' else ''
    st.caption(f'About {per_clock_hour(r):,.0f} {word} per {daytime}clock hour, all selected stores together ({7 if r.wk else NIGHTS} days × '
               f'{CLOCK_HOURS[r.band]} clock hours).'
               +('' if r.band=='Night' else f' Or {per_recorded_hour(r):,.0f} per hour across the {recorded_hours(r.band)} {daytime}hour-of-day slots '
                 'with recorded demand: no orders were recorded between 4 am and 6 am. Whether stores were closed then is not confirmed.'))
    y=st.radio('Compare',['Orders','Repeat customers (%)','Average basket value (₹)'],horizontal=True,
               help='Choose the measure shown in the chart.')
    col={'Orders':'orders','Repeat customers (%)':'repeat_pct','Average basket value (₹)':'aov'}[y]
    d=detail.assign(repeat_pct=100*detail.repeat_rate)
    fmt=(lambda v:f'{v:,.0f}') if col=='orders' else (lambda v:f'{v:.1f}%') if col=='repeat_pct' else money
    if len(d)>1:
        hi=d.loc[d[col].idxmax()]
        st.subheader(f'{label(key,hi[key])} leads on {y.split(" (")[0].lower()}: {fmt(hi[col])}')
    bars(d,key,col,y)
    if len(d)>1:
        hi,lo=d.loc[d[col].idxmax()],d.loc[d[col].idxmin()]
        note(f'Highest: <b>{label(key,hi[key])}</b> ({fmt(hi[col])}). Lowest: <b>{label(key,lo[key])}</b> ({fmt(lo[col])}).'
             f' <b class="lbl">Implication:</b>{_meaning(d,key,col,r.band)}')

def _meaning(d,key,col,band):
    """One implication for the comparison on screen. It says what limits the comparison before drawing anything from it."""
    if key=='band':
        if col=='orders':
            rate={x.band:per_clock_hour(x) for x in d.itertuples()}
            busy=next(per_recorded_hour(x) for x in d.itertuples() if x.band=='Day')
            return (f'Day covers {CLOCK_HOURS["Day"]} clock hours and night {CLOCK_HOURS["Night"]}. Per clock hour that is about '
                    f'{rate["Day"]:,.0f} orders by day and {rate["Night"]:,.0f} at night, so compare hours, not totals. Counting only the '
                    f'{recorded_hours("Day")} daytime hour-of-day slots with recorded demand, day is about {busy:,.0f}.')
        return 'Day and night serve different needs, so judge night delivery on its own costs.'
    if key=='arm':
        return ('The two groups differ slightly in size and this view is not a test result. Use Experiment Analysis, which compares '
                'results per assigned customer.')
    if key=='wk':
        if col=='repeat_pct':
            return 'One week leaves little time to order twice, so weekly shares are far below the 8-week share. Compare weeks only with each other.'
        first,last=d.iloc[0],d.iloc[-1]
        change=last[col]/first[col]-1
        return (f'Week 8 is {abs(change):.0%} {"below" if change<0 else "above"} week 1. '
                +('Plan on recent weeks rather than on the launch week.' if change<0 else 'One period is too short to call this a trend.'))
    if col=='orders':
        return ('Every city has 4 night stores, so a city with fewer orders spreads the same store cost over fewer of them.' if band=='Night' else
                'City totals show where demand is, not which city contributes most.')
    gap=d[col].max()-d[col].min()
    size=f'{gap:.1f} points' if col=='repeat_pct' else money(gap)
    return f'The gap between cities is {size}. Order numbers differ far more between cities than this does.'
