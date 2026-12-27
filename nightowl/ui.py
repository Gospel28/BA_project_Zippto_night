import html
import streamlit as st
from .explain import PAGES, TIPS, GLOSSARY, NEXT, fill
from .theme import KIND

def money(x,d=2):
    a,*b=f'{abs(x):.{d}f}'.split('.')
    parts=[a[-3:]]
    a=a[:-3]
    while a:
        parts.insert(0,a[-2:])
        a=a[:-2]
    return ('−' if x<0 else '')+'₹'+','.join(parts)+('.'+b[0] if b else '')

def lakh(x):
    """Compact Indian currency for headlines: ₹6.32 L, ₹1.46 Cr. Below ₹1 lakh shows the full amount."""
    v=abs(x)
    s='−' if x<0 else ''
    if v>=1e7:
        return f'{s}₹{v/1e7:,.2f} Cr'
    if v>=1e5:
        return f'{s}₹{v/1e5:,.2f} L'
    return money(x,0)

def signed(x,fn=None):
    fn=fn or lakh
    return ('+' if x>0 else '')+fn(x)

def kept(key,default):
    """value= for a control: its stored value, so it always shows what the results use, even when it is drawn again after an interrupted run.
    The value also survives while the control is hidden or another page is open."""
    return {'value':st.session_state.get(key,default),'persist_state':'session'}

def kept_at(key,options,default=None):
    """The same for a list of choices: the position of the stored choice."""
    return {'index':list(options).index(st.session_state.get(key,default or list(options)[0])),'persist_state':'session'}

def cards(items,name='main',head=''):
    """items: (title, value) or (title, value, tooltip). Tooltip defaults to explain.TIPS. name: tells two panels on one page apart. head: HTML line above the figures."""
    with st.container(key=f'no_kpis_{len(items)}_{name}'):
        if head:
            st.html(head)
        for col,item in zip(st.columns(len(items)),items):
            title,value,*tip=item
            col.metric(title,value,help=tip[0] if tip else TIPS.get(title))

def caption_html(title,right='',below=''):
    return f'<div class="no-cap"><b>{title}</b><span>{right}</span></div>'+(f'<div class="no-cap low">{below}</div>' if below else '')

def caption_row(title,right='',below=''):
    """Heading of a chart panel: title on the left, scope or unit on the right, one line below."""
    st.html(caption_html(title,right,below))

def pick_rows(head,items,chosen,key,on_pick):
    """A small comparison table whose rows can be selected. head: column titles. items: [(id, name, [cells as HTML])].

    The button carries the row name; the style sheet stretches its click area over the row, so it also works with a keyboard.
    """
    wide=[3.6,1] if 'class="pair"' in ''.join(items[0][2]) else [1]*(len(head)-1)
    unit=3.3/sum(wide)
    st.html(f'<div class="no-row hd" style="grid-template-columns:1fr {" ".join(f"{unit*w:.3f}fr" for w in wide)}">'+''.join(f'<span>{h}</span>' for h in head)+'</div>')
    for i,(ident,name,cells) in enumerate(items):
        with st.container(key=f'no_pick_{key}_{i}_{"on" if ident==chosen else "off"}'):
            a,b=st.columns([1,3.3],gap='small',vertical_alignment='center')
            a.button(name,key=f'{key}_{ident}',type='tertiary',on_click=on_pick(ident))
            b.html('<div class="no-row">'+''.join(f'<span><em>{h}</em>{c}</span>' for h,c in zip(head[1:],cells))+'</div>')

def download(df,name,label='Download this data (CSV)'):
    """on_click='ignore': a rerun on click can interrupt a run in progress, and Streamlit then deletes the file before the browser fetches it."""
    st.download_button(label,df.to_csv(index=False).encode('utf-8-sig'),name+'.csv','text/csv',on_click='ignore')

def badge(kind):
    fg,bg,_=KIND[kind]
    return f'<span class="no-badge" style="color:{fg};background:{bg}"><i style="background:{fg}"></i>{kind}</span>'

def headline(title,detail,band='Night'):
    """Page header band: data-type badge and period, page name, one-line statement in the words of the selected hours."""
    kind='Simulated' if 'SCENARIO' in detail else 'Forecast' if 'FORECAST' in detail else 'Recorded'
    said='<span>Each answer is labelled: recorded, experiment, forecast or simulated</span>' if 'QUESTION' in detail else f'{badge(kind)}<span>{html.escape(KIND[kind][2])}</span>'
    if 'SUMMARY' in detail:                      # recorded and simulated figures on one page: each section names its own kind
        said=''
    with st.container(key='no_header'):
        st.html(f'<div class="no-eyebrow">Zippto · Night Owl {said}</div>')
        st.title(title)
        sub=PAGES.get(title,{}).get('sub')
        if sub:
            st.html(f'<div class="no-sub">{html.escape(fill(sub,band))}</div>')

def intro(page):
    """Kept for compatibility: the statement now sits inside the header band."""
    return

def _go(page):
    def f():
        st.session_state['nav']=page
    return f

def summary(label,question,evidence,implication):
    """Closing summary of a page: business question, evidence and what it implies."""
    body=''.join(f'<div><b>{k}</b>{html.escape(v)}</div>' for k,v in
                 (('Topic',question),('Evidence',evidence),('Implication',implication)))
    st.html(f'<div class="no-sum"><small>Page summary · {html.escape(label)}</small><div class="row">{body}</div></div>')

def sources(items):
    """Technical names, study files and run numbers, kept out of the main text."""
    with st.expander('Sources and technical details'):
        st.markdown('\n'.join('- '+x for x in items))

def next_step(page,band='Night'):
    """Card at the end of a page that opens the next page in the story."""
    if page not in NEXT:
        return
    target,why=NEXT[page]
    with st.container(key='no_next'):
        st.html(f'<div class="no-next"><small>Next step</small><b>{html.escape(fill(why,band))}</b></div>')
        st.button(f'Open {target}  →',key='next_step',on_click=_go(target))

def note(text,label='Interpretation',tone=''):
    """Short interpretation under a chart. text may contain <b> tags; pass trusted strings only."""
    st.html(f'<div class="no-note {tone}"><b class="lbl">{label}:</b>{text}</div>')

def callout(text,tone='info',title=None):
    t=f'<span class="t">{title}</span>' if title else ''
    st.html(f'<div class="no-call {tone}">{t}{text}</div>')

def section(text):
    st.html(f'<div class="no-section">{html.escape(text)}</div>')

def chips(pairs):
    """Read-only summary of the active filters. Plain text, so it never looks clickable."""
    body=' · '.join(html.escape(str(v)) for _,v in pairs)
    st.html(f'<div class="no-showing"><b>Showing</b>{body}<span>Change in the sidebar filters</span></div>')

def brand():
    st.html('<div class="no-brand"><div class="n">Night Owl</div>'
            '<div class="s">Zippto night delivery · decision intelligence</div></div>')

def glossary():
    with st.expander('Glossary'):
        st.markdown('\n'.join(f'**{k}** — {v}  ' for k,v in GLOSSARY))

ARM_LABEL={'All':'Both groups','control':'Paid delivery (control)','free_delivery':'Free delivery'}
BAND_LABEL={'Night':'Night (00–04)','Day':'Day (04–24)','All':'All hours'}

def label(key,v):
    """Display name for a filter value. Display only; data values are unchanged."""
    if key=='wk':
        return 'All weeks' if not v else f'Week {int(v)}'
    if key=='arm':
        return ARM_LABEL.get(v,v)
    if key=='band':
        return BAND_LABEL.get(v,v)
    return 'All four cities' if v=='All' else str(v)

def scope(r):
    """Plain-English description of the selected row, used to keep interpretations in step with filters."""
    return ', '.join(label(k,r[k]) for k in ('city','band','wk','arm'))

def steps(items):
    """One-line how-to strip: (title, short hint)."""
    body=''.join(f'<span><em>{i}</em><b>{html.escape(t)}</b>{html.escape(h)}</span>' for i,(t,h) in enumerate(items,1))
    st.html(f'<div class="no-steps"><b>Instructions</b>{body}</div>')

def table(head,rows,total=None,cls=''):
    """Small read-only HTML table. rows: lists of already-formatted strings. cls: extra style, e.g. 'plans' (rows become cards on phones)."""
    th=''.join(f'<th>{h}</th>' for h in head)
    tr=''.join('<tr>'+''.join(f'<td>{c}</td>' for c in r)+'</tr>' for r in rows)
    if total:
        tr+='<tr class="total">'+''.join(f'<td>{c}</td>' for c in total)+'</tr>'
    st.html(f'<div style="overflow-x:auto"><table class="no-table{" "+cls if cls else ""}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')
