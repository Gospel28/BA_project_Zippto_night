import streamlit as st
import pandas as pd
from ..ui import cards,download

RANGE={'Lower':13208,'Central':14110,'Upper':15012}

def render(df):
    st.caption('Stage 7 handover · WMA 7 · network night orders · 23 Nov–20 Dec 2026')
    cards([(k,f'{v:,}') for k,v in RANGE.items()])
    st.subheader('Planning range')
    v=st.select_slider('Demand case',list(RANGE),value='Central')
    st.metric('Expected deliveries per night',f'{RANGE[v]/28:,.1f}')
    st.caption('These are 28-day forecasts. The bounds are planning cases. Staffing and store capacity require separate checks.')
    download(pd.DataFrame({'case':list(RANGE),'orders':list(RANGE.values())}),'forecast')
