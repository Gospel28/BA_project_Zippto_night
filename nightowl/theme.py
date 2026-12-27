"""Presentation layer only: colours, page CSS and the Plotly chart template.

Nothing here reads or changes data. Safe to remove: the app falls back to Streamlit defaults.
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

NAVY = '#133346'
NAVY_2 = '#2B5065'
TEAL = '#047563'
TEAL_SOFT = '#E6F6F1'
GREEN = '#047563'          # positive results share the brand teal
AMBER = '#A86A12'
RED = '#AD382A'            # losses, as text
CORAL = '#D9604C'          # losses, as bars
REFERENCE = '#91A7B7'      # the current operation
INK = '#133346'
MUTED = '#526B7D'
LINE = '#DCE5E9'
GRID = '#EDF1F5'
SURFACE = '#F4F6F8'
VIOLET = '#5B4BC4'          # simulated values

KIND = {  # how each data type is labelled everywhere
    'Recorded': (NAVY, '#E8EDF5', '28 Sep – 22 Nov 2026'),
    'Forecast': (TEAL, TEAL_SOFT, 'Projected demand, 23 Nov – 20 Dec 2026'),
    'Simulated': (VIOLET, '#EEEBFB', 'What-if estimate from your chosen assumptions'),
}

FONT = 'Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif'

pio.templates['nightowl'] = go.layout.Template(layout=dict(
    font=dict(family=FONT, size=13, color=INK),
    colorway=[NAVY, TEAL, '#8A9BB3', AMBER, '#5C8FA8', RED, VIOLET],
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    hoverlabel=dict(bgcolor='white', bordercolor=LINE, font=dict(family=FONT, color=INK, size=13)),
    xaxis=dict(showgrid=False, linecolor='#C9D3DF', ticks='', automargin=True,
               title=dict(font=dict(size=12, color=MUTED), standoff=10), tickfont=dict(color=INK)),
    yaxis=dict(gridcolor=GRID, zerolinecolor='#9AA8B8', zerolinewidth=1.4, ticks='', automargin=True,
               title=dict(font=dict(size=12, color=MUTED), standoff=10), tickfont=dict(color=MUTED)),
    legend=dict(orientation='h', x=0, y=1.02, yanchor='bottom', font=dict(size=12, color=MUTED),
                bgcolor='rgba(0,0,0,0)'),
    margin=dict(l=8, r=8, t=30, b=8),
    bargap=0.35,
))

CSS = f"""
<style>
:root {{
  --no-navy:{NAVY}; --no-teal:{TEAL}; --no-ink:{INK}; --no-muted:{MUTED}; --no-line:{LINE};
  --no-green:{GREEN}; --no-amber:{AMBER}; --no-red:{RED}; --no-violet:{VIOLET}; --no-surface:{SURFACE}; --no-teal-soft:{TEAL_SOFT};
}}
h1 {{ color:var(--no-navy); font-weight:700 !important; letter-spacing:-0.015em; }}
h2, h3 {{ color:var(--no-navy); font-weight:650 !important; letter-spacing:-0.01em; }}
h3 {{ font-size:1.35rem !important; }}

/* KPI panel: st.metric cards inside ui.cards. One white panel with fine dividers; it wraps to 3 or 2 columns when space is short */
[data-testid="stMetric"] {{ background:#fff; border-radius:12px; padding:10px 16px; container-type:inline-size; }}
[class*="st-key-no_kpis"] {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:14px 6px; container-type:inline-size; container-name:kpis; }}
[class*="st-key-no_kpis"] [data-testid="stHorizontalBlock"] {{ display:grid; gap:12px 0; grid-template-columns:repeat(auto-fit,minmax(0,1fr)); grid-auto-flow:column; grid-auto-columns:minmax(0,1fr); }}
[class*="st-key-no_kpis"] [data-testid="stColumn"] {{ width:auto; min-width:0; border-left:1px solid var(--no-line); }}
[class*="st-key-no_kpis"] [data-testid="stColumn"]:first-child {{ border-left:0; }}
[class*="st-key-no_kpis"] [data-testid="stMetric"] {{ background:none; border:0; border-radius:0; padding:0 12px; }}
[class*="st-key-no_kpis"] [data-testid="stColumn"] {{ display:flex; flex-direction:column; justify-content:flex-end; }} [class*="st-key-no_kpis"] [data-testid="stColumn"] > div {{ flex:0 0 auto; height:auto; }}
[class*="st-key-no_kpis"] [data-testid="stMetricLabel"] p {{ text-transform:none; font-size:.8rem; letter-spacing:0; }}
[class*="st-key-no_kpis_6"] [data-testid="stMetric"] {{ container-type:normal; }} [class*="st-key-no_kpis_6"] [data-testid="stMetricValue"] {{ font-size:clamp(1.15rem, 2.3cqi, 1.4rem); }}
@container kpis (min-width: 761px) {{ [class*="st-key-no_kpis_6"] [data-testid="stHorizontalBlock"] {{ grid-auto-flow:row; grid-template-columns:1fr 1.15fr 1fr 1.4fr 1fr 1fr; }} }}
@container kpis (max-width: 760px) {{ [class*="st-key-no_kpis_6"] [data-testid="stHorizontalBlock"] {{ grid-auto-flow:row; grid-template-columns:repeat(3,minmax(0,1fr)); }}
  [class*="st-key-no_kpis_6"] [data-testid="stColumn"]:nth-child(3n+1) {{ border-left:0; }} }}
@container kpis (max-width: 470px) {{ [class*="st-key-no_kpis"]:not([class*="_sim_"]) [data-testid="stHorizontalBlock"] {{ grid-auto-flow:row; grid-template-columns:repeat(2,minmax(0,1fr)); }}
  [class*="st-key-no_kpis"]:not([class*="_sim_"]) [data-testid="stColumn"]:nth-child(n) {{ border-left:1px solid var(--no-line); }}
  [class*="st-key-no_kpis"]:not([class*="_sim_"]) [data-testid="stColumn"]:nth-child(2n+1) {{ border-left:0; }} }}
/* Result panel of the Simulator. The key carries the sign of each figure: a1n = first figure negative */
[class*="st-key-no_kpis"][class*="_sim_"] {{ padding:14px 6px 12px; gap:.7rem; border-top:4px solid var(--no-teal); }}
[class*="st-key-no_kpis"][class*="_sim_"] .no-cap {{ padding:0 12px; }}
[class*="st-key-no_kpis"][class*="_sim_"] [data-testid="stMetricValue"] {{ font-size:clamp(1.1rem, 13cqi, 1.75rem); }}
[class*="a1p"] [data-testid="stColumn"]:nth-child(1) [data-testid="stMetricValue"], [class*="a2p"] [data-testid="stColumn"]:nth-child(2) [data-testid="stMetricValue"],
[class*="a3p"] [data-testid="stColumn"]:nth-child(3) [data-testid="stMetricValue"], [class*="a4p"] [data-testid="stColumn"]:nth-child(4) [data-testid="stMetricValue"] {{ color:var(--no-green); }}
[class*="a1n"] [data-testid="stColumn"]:nth-child(1) [data-testid="stMetricValue"], [class*="a2n"] [data-testid="stColumn"]:nth-child(2) [data-testid="stMetricValue"],
[class*="a3n"] [data-testid="stColumn"]:nth-child(3) [data-testid="stMetricValue"], [class*="a4n"] [data-testid="stColumn"]:nth-child(4) [data-testid="stMetricValue"] {{ color:var(--no-red); }}
/* Orders against break-even: one bar, one marker */
.no-orders {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:13px 18px 12px; font-variant-numeric:tabular-nums; }}
.no-orders .r {{ display:flex; justify-content:space-between; gap:6px 18px; }} .no-orders .r span {{ font-size:.8rem; color:var(--no-muted); font-weight:600; }} .no-orders .r span:last-child {{ text-align:right; }}
.no-orders .r b {{ display:block; font-size:1.2rem; color:var(--no-navy); line-height:1.3; }} .no-orders .r b.pos {{ color:var(--no-green); }} .no-orders .r b.neg {{ color:var(--no-red); }} .no-orders small {{ font-size:.85rem; font-weight:600; }}
.no-orders .track {{ position:relative; height:16px; background:#EDF1F4; border-radius:4px; margin:12px 0 0; }}
.no-orders .track i {{ position:absolute; left:0; top:0; bottom:0; border-radius:4px; background:var(--no-teal); }} .no-orders .track i.neg {{ background:{CORAL}; }}
.no-orders .track u {{ position:absolute; top:-5px; bottom:-5px; width:3px; margin-left:-1px; background:var(--no-navy); }}
.no-orders .at {{ position:relative; height:21px; font-size:.78rem; font-weight:650; color:var(--no-navy); }} .no-orders .at span {{ position:absolute; top:5px; transform:translateX(-82%); white-space:nowrap; }}
.no-orders p {{ margin:7px 0 0; font-size:.86rem; line-height:1.45; }}
.no-say {{ font-size:.92rem; line-height:1.5; color:var(--no-ink); }}
/* White panels around charts and settings */
[class*="st-key-no_panel"] {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:14px 16px 10px; gap:.6rem; }}
.no-cap {{ display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:2px 14px; font-size:.82rem; color:var(--no-muted); line-height:1.4; }}
.no-cap b {{ font-size:1.05rem; font-weight:700; color:var(--no-navy); }}
.no-cap h3 {{ margin:0; padding:0; }} .no-cap.head {{ margin-top:8px; }}
.no-cost {{ background:var(--no-teal-soft); color:#075F55; border-radius:8px; padding:9px 12px; font-size:.86rem; line-height:1.45; }}
/* Overview: summary, recorded results and the decision */
.no-verdict {{ background:#fff; border:1px solid var(--no-line); border-top:4px solid var(--no-red); border-radius:12px; padding:16px 22px 18px; }}
.no-verdict h2 {{ margin:4px 0 2px; padding:0; font-size:1.95rem; font-weight:750; letter-spacing:-.02em; line-height:1.2; color:var(--no-navy); }}
.no-verdict p {{ margin:4px 0 14px; font-size:1.05rem; line-height:1.5; }} .no-verdict p b.neg {{ color:var(--no-red); }} .no-verdict p b.pos {{ color:var(--no-green); }}
.no-verdict .g {{ display:grid; grid-template-columns:1fr 1.25fr 1fr; gap:12px 26px; }} .no-verdict .g div {{ font-size:.92rem; line-height:1.5; border-top:1px solid var(--no-line); padding-top:9px; }}
.no-verdict .g b {{ display:block; color:var(--no-navy); }}
.st-key-no_panel_history, .st-key-no_panel_strategy, .st-key-no_panel_risks {{ padding:16px 22px; }} .st-key-no_panel_strategy {{ border-top:4px solid var(--no-green); }} .st-key-no_panel_risks {{ border-top:4px solid var(--no-amber); gap:.75rem; }}
.no-loss {{ font-size:2rem; font-weight:700; letter-spacing:-.03em; line-height:1.2; }} .no-loss.neg {{ color:var(--no-red); }} .no-loss.pos {{ color:var(--no-green); }}
.no-lead {{ margin:7px 0 0; font-size:.94rem; line-height:1.5; }}
.no-ledger {{ border-left:1px solid var(--no-line); padding-left:26px; font-size:.9rem; font-variant-numeric:tabular-nums; }} .no-ledger > b {{ display:block; font-size:.98rem; margin-bottom:4px; }}
.no-ledger div {{ display:flex; justify-content:space-between; gap:12px; padding:3px 0; }} .no-ledger strong {{ white-space:nowrap; }} .no-ledger div:last-child {{ border-top:1px solid var(--no-line); margin-top:4px; padding-top:7px; font-weight:700; }}
.no-ledger .neg strong {{ color:var(--no-red); }} .no-ledger .pos strong {{ color:var(--no-green); }}
.st-key-no_panel_history [class*="st-key-no_kpis"] {{ border:0; border-top:1px solid var(--no-line); border-radius:0; padding:14px 0 0; }} .st-key-no_panel_history [data-testid="stColumn"]:first-child [data-testid="stMetric"] {{ padding-left:0; }}
@container kpis (max-width: 470px) {{ .st-key-no_panel_history [data-testid="stColumn"]:nth-child(2n+1) [data-testid="stMetric"] {{ padding-left:0; }} }}
.no-cap .tag {{ font-size:.74rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase; color:var(--no-green); }} .no-cap .tag.bad {{ color:var(--no-red); }} .no-cap .tag.warn {{ color:#8A560C; }} .no-cap.end {{ justify-content:flex-end; }}
.st-key-no_panel_strategy .no-plan {{ border:0; padding:0; margin:0; }} .st-key-no_panel_strategy .no-plan .h {{ margin:4px 0 12px; font-size:1.4rem; line-height:1.25; }}
.no-risks {{ background:#FDF0D9; border-radius:9px; padding:8px 14px; color:#5F3C08; font-size:.86rem; line-height:1.45; display:flex; gap:4px 16px; }}
.no-risks > b {{ white-space:nowrap; }} .no-risks ul {{ margin:0; padding-left:16px; }} .no-risks li {{ margin:1px 0; font-size:.9rem; }}
.no-basis {{ margin:0 0 14px; padding-left:18px; font-size:.9rem; line-height:1.5; color:var(--no-ink); }} .no-basis li {{ margin:3px 0; }}
.no-table.steps td:last-child, .no-table.steps th:last-child {{ text-align:right; white-space:nowrap; color:var(--no-ink); }}
@media (max-width: 700px) {{ .no-table.cases th, .no-table.cases td {{ padding-left:3px; padding-right:3px; font-size:.78rem; }} .no-table.cases th {{ font-size:.6rem; letter-spacing:0; }} }}
.no-say.rule {{ border-top:1px solid var(--no-line); padding-top:10px; }}
/* Comparison switch that looks like tabs */
.st-key-ov_compare [role="radiogroup"] {{ background:#EFF3F6; border-radius:10px; padding:4px; gap:2px; width:fit-content; }}
.st-key-ov_compare [data-testid="stRadioOption"] {{ margin:0; padding:6px 13px; border-radius:8px; min-height:34px; }} .st-key-ov_compare [data-testid="stRadioOption"] div:has(+ [data-testid="stMarkdownContainer"]) {{ display:none; }}
.st-key-ov_compare [data-testid="stRadioOption"]:has(input:checked) {{ background:#fff; box-shadow:0 1px 3px #14334633; }} .st-key-ov_compare [data-testid="stRadioOption"]:has(input:checked) p {{ color:var(--no-teal); font-weight:700; }}
.st-key-ov_compare [data-testid="stRadioOption"]:has(input:focus-visible) {{ outline:3px solid #3398CF; }}
/* Rows that can be selected: the button holds the name and its click area covers the row */
.st-key-no_panel_risks > div:has(> [class*="st-key-no_pick"]), .st-key-no_panel_risks [class*="st-key-no_pick"] {{ width:100%; }}
[class*="st-key-no_pick"] {{ position:relative; border-bottom:1px solid #E2E9EB; border-left:4px solid transparent; padding:5px 10px 5px 8px; margin-top:-.75rem; }}
[class*="st-key-no_pick"]:hover {{ background:#F4F8FA; }} [class*="st-key-no_pick"][class*="_on"] {{ background:#E8F6F2; border-left-color:var(--no-teal); }}
[class*="st-key-no_pick"] [data-testid="stColumn"], [class*="st-key-no_pick"] [data-testid="stColumn"] div, [class*="st-key-no_pick"] [data-testid="stHorizontalBlock"], [class*="st-key-no_pick"] button {{ position:static !important; }}
[class*="st-key-no_pick"] button {{ padding:0; min-height:2.1rem; justify-content:flex-start; text-align:left; background:none !important; }} [class*="st-key-no_pick"] button p {{ font-weight:700; color:var(--no-navy); }}
[class*="st-key-no_pick"] button::after {{ content:""; position:absolute; inset:0; cursor:pointer; z-index:1; }} [class*="st-key-no_pick"] button:focus-visible::after {{ outline:3px solid #3398CF; outline-offset:-3px; }}
.no-row {{ display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr); gap:14px; align-items:center; text-align:right; font-size:.92rem; font-variant-numeric:tabular-nums; }}
.no-row em {{ display:none; font-style:normal; font-size:.74rem; color:var(--no-muted); }} .no-row b.pos {{ color:var(--no-green); }} .no-row b.neg {{ color:var(--no-red); }} .no-row b {{ white-space:nowrap; }}
.no-row small {{ color:var(--no-muted); font-size:.78rem; white-space:nowrap; }}
.no-row.hd {{ grid-auto-flow:row; background:#F4F7F9; color:var(--no-muted); font-size:.8rem; padding:8px 10px 8px 12px; }} .no-row.hd span:first-child {{ text-align:left; }}
.no-row:has(.pair) {{ grid-template-columns:3.6fr 1fr; grid-auto-flow:row; }}
.no-row .pair > div {{ display:grid; grid-template-columns:118px minmax(0,1fr) 88px; gap:0 10px; align-items:center; line-height:1.5; }}
.no-row .pair em {{ display:block; grid-column:1; grid-row:1; text-align:left; font-size:.8rem; }} .no-row .pair b {{ font-weight:700; }}
.no-row .pair i {{ grid-column:2; grid-row:1; position:relative; display:block; height:13px; background:#F1F4F6; border-radius:2px; }}
.no-row .pair s {{ position:absolute; top:0; bottom:0; border-radius:2px; }} .no-row .pair s.now {{ background:#8FA5B2; }} .no-row .pair s.pos {{ background:var(--no-teal); }} .no-row .pair s.neg {{ background:{CORAL}; }}
.no-row .pair u {{ position:absolute; top:-3px; bottom:-3px; width:1px; background:#45606E; z-index:1; }}
.st-key-no_panel_strategy button[kind="tertiary"], .st-key-no_panel_risks button[kind="tertiary"] {{ min-height:2rem; }}
/* Labels and figures are never cut off: labels wrap, figures shrink with the card */
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] *, [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{
  white-space:normal !important; overflow:visible !important; text-overflow:clip !important; }}
[data-testid="stMetricLabel"] p {{ line-height:1.3; font-size:.75rem; font-weight:600; letter-spacing:.015em;
  text-transform:uppercase; color:var(--no-muted); }}
[data-testid="stMetricValue"] {{ color:var(--no-navy); font-weight:700; font-size:1.65rem; font-size:clamp(1rem, 15cqi, 1.65rem); line-height:1.3; }}

[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color:var(--no-muted); opacity:1; }}
[data-testid="stMainBlockContainer"] {{ padding-top:3.9rem; }}
/* Page menu: one row per page, current page highlighted */
.st-key-nav [data-testid="stRadio"], .st-key-nav [role="radiogroup"], .st-key-nav [role="radiogroup"] > div {{ width:100%; }}
.st-key-nav [role="radiogroup"] {{ gap:2px; }}
.st-key-nav [data-testid="stRadioOption"] {{ display:flex; width:100%; min-height:38px; margin:0; padding:6px 10px; border-radius:8px; align-items:center; }}
.st-key-nav [data-testid="stRadioOption"] p {{ font-size:.95rem; line-height:1.3; color:var(--no-ink); }}
.st-key-nav [data-testid="stRadioOption"]:hover {{ background:#E8EDF5; }}
.st-key-nav [data-testid="stRadioOption"]:has(input:checked) {{ background:#DDE8F1; box-shadow:inset 3px 0 0 var(--no-teal); }}
.st-key-nav [data-testid="stRadioOption"]:has(input:checked) p {{ font-weight:700; color:var(--no-navy); }}
[data-testid="stSidebar"] hr {{ margin:.5rem 0; }}

/* Own components: class names below are ours, not Streamlit's */
/* Page header band (a keyed Streamlit container) */
.st-key-no_header {{ background:var(--no-navy); border-radius:12px; padding:14px 22px 16px; margin:0; gap:.5rem; }}
.st-key-no_header h1 {{ color:#fff !important; margin:0; padding:0 0 .1rem; font-size:1.75rem; line-height:1.2; }}
.st-key-no_header h1 a {{ display:none !important; }}
.st-key-no_header .no-eyebrow {{ color:#AFC0D6; margin:0; }}
.st-key-no_header .no-badge {{ background:#fff !important; }}
.no-sub {{ color:#DCE5F0; font-size:.95rem; line-height:1.4; max-width:62rem; margin-top:.4rem; }}
/* Plan comparison values */
.no-table span.pos {{ color:var(--no-green); }} .no-table span.neg {{ color:var(--no-red); }}
.no-table td:nth-child(2) {{ text-align:left; color:var(--no-muted); }}
.no-table th:nth-child(2) {{ text-align:left; }}
/* Next-step card */
.st-key-no_next {{ background:#fff; border:1px solid var(--no-line); border-left:4px solid var(--no-teal);
  border-radius:12px; padding:14px 18px; margin:18px 0 6px; gap:.5rem; }}
.no-next small {{ display:block; font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase;
  color:var(--no-teal); }}
.no-next b {{ color:var(--no-navy); font-size:1rem; }}
/* Page summary: question, evidence, implication */
.no-sum {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:14px 18px; margin:18px 0 0; }}
.no-sum small {{ font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--no-teal); }}
.no-sum .row {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:18px; margin-top:6px; }}
.no-sum .row div {{ font-size:.9rem; line-height:1.5; color:var(--no-ink); }}
.no-sum .row b {{ display:block; font-size:.78rem; color:var(--no-muted); font-weight:650; margin-bottom:2px; }}
/* Recommended plan box */
.no-plan {{ background:#fff; border:1px solid var(--no-line); border-top:4px solid var(--no-teal); border-radius:12px;
  padding:16px 20px 14px; margin:6px 0 0; }}
.no-plan small {{ font-size:.7rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--no-teal); }}
.no-plan .h {{ font-size:1.3rem; font-weight:750; color:var(--no-navy); margin:2px 0 10px; }}
.no-plan .row {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }}
.no-plan .row div {{ background:var(--no-surface); border-radius:10px; padding:10px 14px; font-size:.84rem; color:var(--no-muted); }}
.no-plan .row b {{ display:block; font-size:1.2rem; color:var(--no-navy); }}
.no-plan .row b.pos {{ color:var(--no-green); }} .no-plan .row b.neg {{ color:var(--no-red); }}
.no-plan p {{ font-size:.92rem; line-height:1.5; color:var(--no-ink); margin:0 0 10px; }}
.no-call ul {{ margin:0; padding-left:18px; }}
.no-card {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:16px 20px; height:100%; }}
.no-card .t {{ font-size:1.02rem; font-weight:700; color:var(--no-navy); margin-bottom:10px; }}
.no-card ul {{ margin:10px 0 0; padding-left:18px; font-size:.88rem; line-height:1.5; color:var(--no-ink); }}
.no-card .no-table td.win {{ color:var(--no-green); font-weight:750; background:#EAF6EF; }}
.no-card .no-table td.neg {{ color:var(--no-red); }}
.no-card .no-table td.win, .no-card .no-table td.neg {{ white-space:nowrap; }}
.no-eyebrow {{ display:flex; gap:10px; align-items:center; flex-wrap:wrap; font-size:.74rem;
  font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--no-muted); margin-bottom:-6px; }}
.no-badge {{ display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px;
  font-size:.72rem; font-weight:650; letter-spacing:.04em; text-transform:uppercase; }}
.no-badge i {{ width:7px; height:7px; border-radius:50%; display:inline-block; }}
.no-intro {{ border-left:3px solid var(--no-teal); padding:2px 0 2px 14px; margin:0 0 16px; }}
.no-intro .q {{ font-size:1.1rem; font-weight:650; color:var(--no-navy); }}
.no-intro .m {{ display:flex; flex-wrap:wrap; gap:6px 22px; margin-top:3px; font-size:.86rem; color:var(--no-ink); }}
.no-intro .m b {{ font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase;
  color:var(--no-teal); margin-right:7px; }}
.no-showing {{ font-size:.84rem; color:var(--no-ink); margin:2px 0 12px; }}
.no-showing b {{ font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase;
  color:var(--no-muted); margin-right:8px; }}
.no-showing span {{ color:var(--no-muted); margin-left:10px; font-size:.78rem; }}
.no-showing span:before {{ content:"— "; }}
.no-steps {{ display:flex; flex-wrap:wrap; gap:6px 18px; align-items:baseline; font-size:.82rem;
  color:var(--no-muted); margin:0 0 12px; padding:8px 12px; background:var(--no-surface);
  border:1px solid var(--no-line); border-radius:10px; }}
.no-steps > b {{ font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--no-teal); }}
.no-steps span b {{ color:var(--no-navy); font-weight:650; margin-right:4px; }}
.no-steps span em {{ font-style:normal; color:#fff; background:var(--no-teal); border-radius:50%; display:inline-block;
  width:17px; height:17px; line-height:17px; text-align:center; font-size:.7rem; margin-right:5px; }}
.no-h {{ font-size:.7rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--no-muted);
  margin:2px 0 8px; }}
.no-why {{ display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:28px; margin:6px 0 4px; }}
.no-check {{ display:grid; grid-template-columns:22px 170px 1fr; align-items:center; gap:8px; padding:6px 0;
  border-bottom:1px solid var(--no-line); font-size:.88rem; }}
.no-check i {{ font-style:normal; font-weight:800; width:20px; height:20px; border-radius:50%; text-align:center;
  line-height:20px; font-size:.75rem; color:#fff; }}
.no-check.good i {{ background:var(--no-green); }} .no-check.warn i {{ background:var(--no-amber); }}
.no-check.bad i {{ background:var(--no-red); }}
.no-check b {{ color:var(--no-navy); font-weight:650; }} .no-check span {{ color:var(--no-ink); }}
.no-funnel-row {{ display:grid; grid-template-columns:78px 1fr; align-items:center; gap:10px; padding:3px 0; font-size:.86rem; }}
.no-funnel-row b {{ text-align:right; color:var(--no-navy); font-variant-numeric:tabular-nums; }}
.no-funnel-row span {{ position:relative; color:var(--no-ink); padding:3px 8px; }}
.no-funnel-row em {{ position:absolute; left:0; top:0; bottom:0; background:#E3F2F2; border-left:3px solid var(--no-teal);
  border-radius:0 4px 4px 0; z-index:-1; }}
.no-funnel-row:last-child b, .no-funnel-row:last-child span {{ color:var(--no-teal); font-weight:700; }}
.no-funnel {{ position:relative; z-index:0; }}
.no-range {{ margin:6px 0 4px; }}
.no-range-row {{ display:grid; grid-template-columns:120px minmax(0,1.5fr) minmax(0,1fr) 92px; gap:12px; align-items:center;
  padding:6px 0; border-bottom:1px solid var(--no-line); font-size:.86rem; }}
.no-range-row.hd {{ font-size:.68rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--no-muted); }}
.no-range-row b {{ color:var(--no-navy); }} .no-range-row .as {{ color:var(--no-muted); font-size:.82rem; }}
.no-range-row .bar {{ position:relative; height:14px; }}
.no-range-row.hd .bar {{ height:auto; text-align:center; }}
.no-range-row:not(.hd) .bar:before {{ content:""; position:absolute; left:50%; top:-4px; bottom:-4px; width:1px; background:#9AA8B8; }}
.no-range-row .bar em {{ position:absolute; top:0; bottom:0; border-radius:3px; }}
.no-range-row .bar em.pos {{ left:50%; background:var(--no-green); }}
.no-range-row .bar em.neg {{ right:50%; background:var(--no-red); }}
.no-range-row .v {{ text-align:right; font-weight:700; font-variant-numeric:tabular-nums; }}
.no-range-row .v.pos {{ color:var(--no-green); }} .no-range-row .v.neg {{ color:var(--no-red); }}
.no-strip {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin:2px 0 10px; }}
.no-strip div {{ border:1px solid var(--no-line); border-radius:10px; padding:8px 12px; background:#fff; }}
.no-strip div.on {{ border-color:var(--no-teal); box-shadow:inset 0 0 0 1px var(--no-teal); }}
.no-strip small {{ display:block; font-size:.68rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--no-muted); }}
.no-strip b {{ font-size:1.05rem; }} .no-strip b.pos {{ color:var(--no-green); }} .no-strip b.neg {{ color:var(--no-red); }}
.no-be {{ font-size:.84rem; color:var(--no-ink); margin:2px 0 10px; }}
/* Simulator: the shorter of the two columns stays in view while the other one scrolls */
[data-testid="stColumn"]:has(.st-key-sim_result) {{ position:sticky; top:3.75rem; align-self:flex-start; }}
.no-note {{ font-size:.9rem; line-height:1.5; color:var(--no-ink); background:var(--no-surface);
  border-radius:10px; padding:10px 14px; margin:2px 0 14px; border:1px solid var(--no-line); }}
.no-note.warn {{ background:#FDF4E4; border-color:#F0D29C; }} .no-note.warn b.lbl {{ color:#8A560C; }}
.no-note b.lbl {{ color:var(--no-navy); font-weight:700; margin-right:4px; }}
.no-call {{ border-radius:12px; padding:14px 18px; margin:6px 0 14px; border:1px solid; font-size:.95rem; line-height:1.5; }}
.no-call.good {{ background:var(--no-teal-soft); border-color:#B4DDD3; color:#0B4239; }}
.no-call.warn {{ background:#FDF4E4; border-color:#F0D29C; color:#4A3205; }}
.no-call.bad  {{ background:#FCEDEC; border-color:#F2C0BB; color:#5A1610; }}
.no-call.info {{ background:#EDF3F6; border-color:#C9D9E1; color:var(--no-navy); }}
.no-call .t {{ font-weight:700; display:block; margin-bottom:2px; }}
.no-chip {{ display:inline-block; background:#fff; border:1px solid var(--no-line); border-radius:999px;
  padding:3px 11px; margin:0 6px 6px 0; font-size:.8rem; color:var(--no-ink); }}
.no-chip b {{ color:var(--no-muted); font-weight:600; margin-right:4px; }}
.no-brand {{ padding:4px 2px 10px; }}
.no-brand .n {{ font-size:1.25rem; font-weight:750; color:var(--no-navy); letter-spacing:-.01em; }}
.no-brand .s {{ font-size:.78rem; color:var(--no-muted); }}
.no-section {{ font-size:.74rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase;
  color:var(--no-muted); margin:18px 0 4px; }}
.no-table {{ width:100%; border-collapse:collapse; font-size:.9rem; }}
.no-table td, .no-table th {{ padding:7px 10px; border-bottom:1px solid var(--no-line); text-align:right; }}
.no-table td:first-child, .no-table th:first-child {{ text-align:left; white-space:nowrap; }}
.no-table th {{ font-size:.72rem; letter-spacing:.05em; text-transform:uppercase; color:var(--no-muted); }}
.no-table td:has(> .l), .no-table th:has(> .l) {{ text-align:left; }}
.no-table tr.total td {{ font-weight:700; color:var(--no-navy); border-top:2px solid var(--no-navy); }}
.no-table.plans td:first-child {{ white-space:normal; min-width:170px; }} .no-table.plans td:first-child small {{ color:var(--no-muted); }}
.no-table.plans td:nth-child(2), .no-table.plans th:nth-child(2) {{ text-align:right; color:var(--no-ink); }}
.no-table.plans td > small {{ display:block; color:var(--no-muted); }}
.no-table.plans tr:has(.no-tag.pilot) td {{ background:#EFF8F8; }} .no-table.plans tr:has(.no-tag.pilot) td:first-child {{ box-shadow:inset 4px 0 0 var(--no-teal); }}
.no-table.plans td span.loss {{ color:var(--no-red); background:#FCEDEC; border-radius:6px; padding:2px 6px; }}
.no-table.plans em {{ display:none; font-style:normal; }}
.no-tag {{ display:inline-block; border-radius:6px; padding:1px 8px; margin-top:4px; font-size:.76rem; font-weight:650; }}
.no-tag.pilot {{ background:var(--no-teal); color:#fff; }} .no-tag.ok {{ background:#EAF6EF; color:var(--no-green); }}
.no-tag.out {{ background:#FCEDEC; color:var(--no-red); }} .no-tag.ref {{ background:#E8EDF5; color:var(--no-navy); }}
.st-key-screen_width {{ display:none; }}
.st-key-no_menu {{ position:absolute; width:0; height:0; overflow:hidden; }}
/* Ask the Data */
.no-labels {{ display:flex; flex-wrap:wrap; gap:6px; }}
.no-read {{ font-size:.84rem; line-height:1.5; color:var(--no-ink); background:var(--no-surface); border:1px solid var(--no-line); border-radius:10px; padding:8px 12px; overflow-wrap:anywhere; }}
.no-read b {{ font-size:.68rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--no-teal); margin-right:8px; }}
.no-points {{ margin:0; padding-left:20px; font-size:.95rem; line-height:1.55; color:var(--no-ink); }}
.no-table.wrap td, .no-table.wrap td:nth-child(2) {{ white-space:nowrap; color:var(--no-ink); text-align:right; }} .no-table.wrap th:nth-child(2) {{ text-align:right; }}
.no-table.wrap td:first-child, .no-table.wrap td:has(> .l) {{ white-space:normal; text-align:left; min-width:110px; }} .no-table.wrap th:has(> .l) {{ text-align:left; }}
[class*="st-key-no_ask_"] button, [class*="st-key-no_ask_"] button * {{ white-space:normal; overflow:visible; text-overflow:clip; }}
@media (max-width: 1100px) {{ .no-why {{ grid-template-columns:1fr; }} }}
@media (max-width: 700px) {{ .st-key-nav [data-testid="stRadioOption"] {{ min-height:46px; }} .no-plan .row, .no-sum .row {{ grid-template-columns:1fr; }}
  .no-range-row {{ grid-template-columns:96px 1fr 70px; }} .no-range-row .as {{ display:none; }}
  .no-check {{ grid-template-columns:22px 1fr; }} .no-check span {{ grid-column:2; }}
  .no-table td, .no-table th {{ padding:6px 6px; font-size:.82rem; }} .no-table th {{ font-size:.66rem; }}
  .no-table.plans, .no-table.plans tbody {{ display:block; }} .no-table.plans thead {{ display:none; }}
  .no-table.plans tr {{ display:grid; grid-template-columns:1fr 1fr; border:1px solid var(--no-line); border-radius:12px; margin:0 0 10px; overflow:hidden; background:#fff; }}
  .no-table.plans tr:has(.no-tag.pilot) {{ background:#EFF8F8; }}
  .no-table.plans td, .no-table.plans td:nth-child(2) {{ text-align:left; border-bottom:0; padding:8px 12px; }} .no-table.plans td:first-child, .no-table.plans td.wide, .no-table.plans td:has(> .wide) {{ grid-column:1 / -1; }}
  .no-table.plans em {{ display:block; font-size:.7rem; font-weight:650; color:var(--no-muted); text-transform:uppercase; }}
  .no-table td:first-child, .no-table th:first-child {{ white-space:normal; }} .no-table td:has(> .m), .no-table th:has(> .m) {{ display:none; }}
  [data-testid="stColumn"]:has(.st-key-sim_result) {{ position:static; }} }}
/* Tables of original, adjusted and effective values */
.no-table.values {{ font-size:.84rem; }} .no-table.values td, .no-table.values th {{ padding:5px 6px; }} .no-table.values td:nth-child(2), .no-table.values th:nth-child(2) {{ text-align:right; }} .no-table.values td {{ white-space:nowrap; }}
/* Simulator on phones: result and orders first (the figures stay in view), then the settings and the charts */
@media (max-width: 640px) {{
  .st-key-sim_split [data-testid="stColumn"]:has(.st-key-sim_top), .st-key-sim_split [data-testid="stColumn"] :has(.st-key-sim_top), .st-key-sim_split [data-testid="stColumn"] :has(.st-key-sim_rest),
  .st-key-sim_top, .st-key-sim_top :has(> [class*="_sim_"]) {{ display:contents; }}
  .st-key-sim_top > * {{ order:-1; width:100%; }} .st-key-sim_rest {{ order:1; width:100%; }}
  .st-key-sim_top [class*="st-key-no_kpis"] {{ order:-2; position:sticky; top:3.75rem; z-index:5; padding:9px 2px 8px; gap:.35rem; }}
  .st-key-sim_top [class*="st-key-no_kpis"] [data-testid="stHorizontalBlock"] {{ grid-auto-flow:row; grid-template-columns:repeat(2,minmax(0,1fr)); gap:5px 0; }} .st-key-sim_top [data-testid="stColumn"]:nth-child(3) {{ border-left:0; }}
  .st-key-sim_top [class*="st-key-no_kpis"] [data-testid="stMetric"] {{ padding:0 10px; }} .st-key-sim_top [data-testid="stMetricLabel"] p {{ font-size:.72rem !important; }}
  .st-key-sim_top [data-testid="stMetricValue"] {{ font-size:1.2rem !important; }} .st-key-sim_top [class*="_sim_"] .no-cap {{ padding:0 10px; }} .st-key-sim_top [class*="_sim_"] .no-cap span, .st-key-sim_top .no-cap.low {{ display:none; }}
  .st-key-sim_top [data-testid="stMetricLabel"] [data-testid="stTooltipIcon"] {{ display:none; }}
  .st-key-no_panel_settings [data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap; }} .st-key-no_panel_settings [data-testid="stColumn"] {{ min-width:0; }}
  .no-orders .r b {{ font-size:1.05rem; }} .no-orders {{ padding:12px 14px; }}
  .no-verdict .g {{ grid-template-columns:1fr; }} .no-verdict h2 {{ font-size:1.6rem; }} .no-verdict, .st-key-no_panel_history, .st-key-no_panel_strategy, .st-key-no_panel_risks {{ padding:14px; }} .no-loss {{ font-size:1.6rem; }} .no-ledger {{ border-left:0; border-top:1px solid var(--no-line); padding:10px 0 0; }}
  .no-risks {{ flex-direction:column; }} .no-row.hd {{ display:none; }} .no-row, .no-row:has(.pair) {{ grid-auto-flow:row; grid-template-columns:repeat(3,minmax(0,1fr)); text-align:left; align-items:start; font-size:.86rem; gap:6px 8px; }}
  .no-row em {{ display:block; }} .no-row:has(.pair) {{ grid-template-columns:1fr; }} .no-row .pair > div {{ grid-template-columns:104px minmax(0,1fr) 78px; }} .no-row:has(.pair) > span:last-child em {{ display:inline; margin-right:6px; }} .no-row > span:has(.pair) > em {{ display:none; }} [class*="st-key-no_pick"] [data-testid="stHorizontalBlock"] {{ gap:0; }}
  .st-key-ov_compare, .st-key-ov_compare [role="radiogroup"] {{ width:100%; }} .no-cap.end {{ justify-content:flex-start; }} }}
</style>
"""


def apply():
    """Inject page CSS once per run. Style-only st.html takes no layout space."""
    st.html(CSS)
