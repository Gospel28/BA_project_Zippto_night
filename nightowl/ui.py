import streamlit as st

def money(x,d=2):
    a,*b=f'{abs(x):.{d}f}'.split('.')
    parts=[a[-3:]]
    a=a[:-3]
    while a:
        parts.insert(0,a[-2:])
        a=a[:-2]
    return ('−' if x<0 else '')+'₹'+','.join(parts)+('.'+b[0] if b else '')

def cards(items):
    for col,(title,value) in zip(st.columns(len(items)),items):
        col.metric(title,value,border=True)

def download(df,name):
    st.download_button('Download summary ↓',df.to_csv(index=False).encode('utf-8-sig'),name+'.csv','text/csv')

def headline(title,detail):
    st.caption('ZIPPTO   /   NIGHT OWL     •     '+detail)
    st.title(title)
