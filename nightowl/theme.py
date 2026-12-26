"""Presentation layer only: colours, page CSS and the Plotly chart template.

Nothing here reads or changes data. Safe to remove: the app falls back to Streamlit defaults.
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

NAVY = '#0B2545'
NAVY_2 = '#1D3B66'
TEAL = '#0E7C86'
TEAL_SOFT = '#E3F2F2'
GREEN = '#1E7B4F'
AMBER = '#A86A12'
RED = '#B42318'
INK = '#0F1B2D'
MUTED = '#5B6B7F'
LINE = '#E3E8EF'
GRID = '#EDF1F5'
SURFACE = '#F6F8FB'
VIOLET = '#5B4BC4'          # simulated values

KIND = {  # how each data type is labelled everywhere
    'Recorded': (NAVY, '#E8EDF5', '28 Sep – 22 Nov 2026'),
    'Forecast': (TEAL, TEAL_SOFT, 'Projected demand, 23 Nov – 20 Dec 2026'),
    'Simulated': (VIOLET, '#EEEBFB', 'What-if estimate from your chosen assumptions'),
}

FONT = 'Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif'

pio.templates['nightowl'] = go.layout.Template(layout=dict(
    font=dict(family=FONT, size=13, color=INK),
    colorway=[NAVY, TEAL, '#8A9BB3', AMBER, GREEN, RED, VIOLET],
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
  --no-green:{GREEN}; --no-amber:{AMBER}; --no-red:{RED}; --no-violet:{VIOLET}; --no-surface:{SURFACE};
}}
h1 {{ color:var(--no-navy); font-weight:700 !important; letter-spacing:-0.015em; }}
h2, h3 {{ color:var(--no-navy); font-weight:650 !important; letter-spacing:-0.01em; }}

/* KPI cards (st.metric with border=True) */
[data-testid="stMetric"] {{ background:#fff; border-radius:12px; padding:14px 16px 12px;
  box-shadow:0 1px 2px rgba(15,27,45,.05); container-type:inline-size; }}
/* Labels and figures are never cut off: labels wrap, figures shrink with the card */
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] *, [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{
  white-space:normal !important; overflow:visible !important; text-overflow:clip !important; }}
[data-testid="stMetricLabel"] p {{ line-height:1.3; font-size:.75rem; font-weight:600; letter-spacing:.015em;
  text-transform:uppercase; color:var(--no-muted); }}
[data-testid="stMetricValue"] {{ color:var(--no-navy); font-weight:700; font-size:1.65rem; font-size:clamp(1rem, 15cqi, 1.65rem); line-height:1.3; }}

[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color:var(--no-muted); opacity:1; }}
[data-testid="stMainBlockContainer"] {{ padding-top:4rem; }}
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
.st-key-no_header {{ background:var(--no-navy); border-radius:14px; padding:20px 26px 20px; margin:0 0 10px; gap:.55rem; }}
.st-key-no_header h1 {{ color:#fff !important; margin:0; padding:0 0 .1rem; font-size:2.1rem; line-height:1.2; }}
.st-key-no_header h1 a {{ display:none !important; }}
.st-key-no_header .no-eyebrow {{ color:#AFC0D6; margin:0; }}
.st-key-no_header .no-badge {{ background:#fff !important; }}
.no-sub {{ color:#DCE5F0; font-size:1rem; line-height:1.45; max-width:62rem; margin-top:.45rem; }}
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
.no-plan.watch {{ border-top-color:var(--no-amber); }} .no-plan.watch small {{ color:#8A560C; }}
.no-plan.watch .row {{ margin-top:8px; }} .no-plan.watch p {{ margin:10px 0 0; }}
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
.no-strip div.on {{ border-color:var(--no-violet); box-shadow:inset 0 0 0 1px var(--no-violet); }}
.no-strip small {{ display:block; font-size:.68rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--no-muted); }}
.no-strip b {{ font-size:1.05rem; }} .no-strip b.pos {{ color:var(--no-green); }} .no-strip b.neg {{ color:var(--no-red); }}
.no-be {{ font-size:.84rem; color:var(--no-ink); margin:2px 0 10px; }}
.no-be .track {{ position:relative; height:10px; background:var(--no-surface); border:1px solid var(--no-line);
  border-radius:6px; margin:6px 0 4px; }}
.no-be .fill {{ position:absolute; left:0; top:0; bottom:0; border-radius:6px; background:var(--no-violet); }}
.no-be .mark {{ position:absolute; top:-5px; bottom:-5px; width:2px; background:var(--no-navy); }}
.no-be .lg {{ display:flex; justify-content:space-between; color:var(--no-muted); font-size:.76rem; }}
/* Simulator: keep the result panel in view while the controls scroll */
[data-testid="stColumn"]:has(.st-key-sim_result) {{ position:sticky; top:3.75rem; align-self:flex-start; }}
.no-note {{ font-size:.9rem; line-height:1.5; color:var(--no-ink); background:var(--no-surface);
  border-radius:10px; padding:10px 14px; margin:2px 0 14px; border:1px solid var(--no-line); }}
.no-note b.lbl {{ color:var(--no-teal); font-weight:700; margin-right:4px; }}
.no-call {{ border-radius:12px; padding:14px 18px; margin:6px 0 14px; border:1px solid; font-size:.95rem; line-height:1.5; }}
.no-call.good {{ background:#EAF6EF; border-color:#B9E0C8; color:#123D27; }}
.no-call.warn {{ background:#FDF4E4; border-color:#F0D29C; color:#4A3205; }}
.no-call.bad  {{ background:#FCEDEC; border-color:#F2C0BB; color:#5A1610; }}
.no-call.info {{ background:#EEF3FA; border-color:#C9D7EA; color:#0B2545; }}
.no-call .t {{ font-weight:700; display:block; margin-bottom:2px; }}
.no-tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(168px,1fr)); gap:12px; margin:6px 0 10px; }}
.no-tile {{ background:#fff; border:1px solid var(--no-line); border-radius:12px; padding:14px 16px;
  border-top:4px solid var(--no-navy); display:flex; flex-direction:column; gap:4px; }}
.no-tile.bad {{ border-top-color:var(--no-red); }} .no-tile.good {{ border-top-color:var(--no-green); }}
.no-tile.warn {{ border-top-color:var(--no-amber); }} .no-tile.info {{ border-top-color:var(--no-teal); }}
.no-tile .q {{ font-size:.72rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase; color:var(--no-muted); }}
.no-tile .a {{ font-size:1.18rem; font-weight:750; color:var(--no-navy); line-height:1.2; }}
.no-tile.bad .a {{ color:var(--no-red); }} .no-tile.good .a {{ color:var(--no-green); }}
.no-tile .s {{ font-size:.84rem; line-height:1.4; color:var(--no-ink); }}
.no-tile .f {{ font-size:.74rem; color:var(--no-muted); margin-top:auto; padding-top:6px; }}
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
@media (max-width: 700px) {{ .st-key-nav [data-testid="stRadioOption"] {{ min-height:46px; }} .no-tiles, .no-plan .row, .no-sum .row {{ grid-template-columns:1fr; }}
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
</style>
"""


def apply():
    """Inject page CSS once per run. Style-only st.html takes no layout space."""
    st.html(CSS)
