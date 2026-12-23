import streamlit as st
import pandas as pd
from ..data import OUT
from ..ui import cards,download,money

def render(df):
    g=pd.read_csv(OUT.with_name('groups.csv')).set_index('arm')
    e=pd.read_csv(OUT.with_name('effects.csv')).set_index('metric')
    a=df.query("city=='All' and band=='Night' and wk==0 and arm!='All'").set_index('arm')
    g['orders_per_assigned']=a.orders/g.assigned
    g['variable_cm_per_assigned']=(a.cm+a.fixed)/g.assigned
    st.caption('Archived experiment · all cities · 56 nights · includes customers with zero orders')
    if not ((g.orders_per_assigned-g.frequency).abs()<1e-7).all():
        st.error('Assignment totals do not match this snapshot.')
        return
    cards([('Assigned',f'{g.assigned.sum():,}'),('Orders / user lift',f"{g.orders_per_assigned.free_delivery/g.orders_per_assigned.control-1:.2%}"),
           ('Variable CM / user change',money(e.loc['margin','difference']))])
    st.dataframe(g[['assigned','conversion','orders_per_assigned','variable_cm_per_assigned']])
    st.subheader('Estimated effect of free delivery')
    st.caption('Free minus control · 95% intervals · conversion expressed as a fraction')
    st.dataframe(e.loc[['conversion','n','margin','AOV (linearised)']].rename(index={'n':'Orders per user','margin':'Variable CM per user'}))
    st.info('Keep paid delivery as the baseline. The waiver increased frequency but reduced variable contribution per assigned customer.')
    download(g.reset_index(),'experiment')
