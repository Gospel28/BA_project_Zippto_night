from pathlib import Path
import html as text_html
import json
import re

import streamlit as st
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from .chart_notes import narrow, note_for, present, scope_line
from .ui import callout, note


ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "reports"


# What kind of figures each page's charts hold, and what they do not respond to
CHART_BASIS = {
    "Financial Intelligence": (
        "Recorded results for all four cities and all 8 weeks. They do not "
        "follow the sidebar filters"
    ),
    "Experiment Analysis": "Estimates from the free-delivery test",
    "Demand Forecasting": "Recorded demand, forecast checks and forecasts",
    "Interactive Decision Simulator": (
        "Simulated results, except the minimum-basket chart. Each chart has "
        "its own assumptions and does not follow your settings, so figures "
        "can differ from your plan"
    ),
}


CHART_DIRECTORIES = {
    "Financial Intelligence":
        REPORTS / "economics" /
        "20261223_183614_948393" / "charts",

    "Experiment Analysis":
        REPORTS / "experiment" /
        "20261223_204917_844542" / "charts",

    "Demand Forecasting":
        REPORTS / "forecasting" /
        "20261223_224932_770230" / "charts",

    "Interactive Decision Simulator":
        REPORTS / "scenarios" /
        "20261223_231922_193584" / "charts",
}


@st.cache_data(show_spinner=False)
def load_chart(path, modified_time):

    html = Path(path).read_text(encoding="utf-8")

    matches = list(
        re.finditer(
            r'Plotly\.newPlot\(\s*["\'][^"\']+["\']\s*,',
            html,
        )
    )

    if not matches:
        raise ValueError("Plotly.newPlot definition not found.")

    content = html[matches[-1].end():].lstrip()

    decoder = json.JSONDecoder()

    data, position = decoder.raw_decode(content)

    content = content[position:].lstrip()

    content = content.removeprefix(",").lstrip()

    layout, _ = decoder.raw_decode(content)

    fig = go.Figure(
        data=data,
        layout=layout,
    )

    fig.update_layout(
        autosize=True,
        width=None,
        height=550,
    )

    return fig, html


DOWNLOAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ margin:0 auto; max-width:1200px; padding:12px; color:#1F2937; line-height:1.5;
  font-family:Inter,"Segoe UI",-apple-system,Roboto,Helvetica,Arial,sans-serif; }}
p {{ margin:.6rem 0; }} .caution {{ border-left:4px solid #C98A1B; padding-left:.7rem; }} .scope {{ color:#5B6778; font-size:.85rem; }}
</style>
</head>
<body>
{caution}<div id="chart"></div>
<p><b>Finding:</b> {finding}</p>
<p><b>Implication:</b> {meaning}</p>
<p class="scope">Zippto Night Owl · {scope}</p>
<script>{plotly}</script>
<script type="application/json" id="wide">{wide}</script>
<script type="application/json" id="narrow">{narrow}</script>
<script>
const small = window.matchMedia("(max-width: 700px)");
function draw() {{
  const fig = JSON.parse(document.getElementById(small.matches ? "narrow" : "wide").textContent);
  Plotly.react("chart", fig.data, fig.layout, {{responsive: true, displaylogo: false}});
}}
draw();
small.addEventListener("change", draw);
</script>
</body>
</html>
"""


@st.cache_data(show_spinner=False, max_entries=2)
def chart_html(path, modified_time, page_title):
    """The chart as shown on the page, with its notes, as one file that opens without any other file or connection."""

    stem = Path(path).stem

    note_text = note_for(page_title, stem)

    fig = present(load_chart(path, modified_time)[0], page_title, stem)

    embed = lambda f: f.to_json().replace("</", "<\\/")

    say = lambda key: text_html.escape(note_text[key])

    wide = embed(fig)

    return DOWNLOAD.format(
        title=say("title"),
        caution=(
            f'<p class="caution"><b>Interpretation note:</b> {say("caution")}</p>\n'
            if note_text["caution"] else ""
        ),
        finding=say("finding"),
        meaning=say("meaning"),
        scope=text_html.escape(scope_line(page_title, note_text)),
        plotly=get_plotlyjs(),
        wide=wide,
        narrow=embed(narrow(fig, stem)),
    ).encode("utf-8")


# Tells the page whether the browser window is phone-sized. Sends nothing else.
SCREEN_WIDTH = st.components.v2.component(
    "night_owl_screen_width",
    js="""
export default function ({ parentElement, data, setStateValue }) {
  const small = window.matchMedia("(max-width: 700px)");
  const tell = () => setStateValue("narrow", small.matches);
  if (parentElement.stopWatching) parentElement.stopWatching();
  parentElement.stopWatching = () => small.removeEventListener("change", tell);
  small.addEventListener("change", tell);
  if (small.matches !== data.narrow) tell();
  return () => parentElement.stopWatching();
}
""",
)


def narrow_screen():
    """True on screens under 700 px. Desktop is assumed until the browser answers."""

    known = st.session_state.get("narrow_screen", False)

    with st.container(key="screen_width"):
        answer = SCREEN_WIDTH(
            key="screen_width_check",
            data={"narrow": known},
            default={"narrow": known},
            on_narrow_change=lambda: None,
        )

    st.session_state["narrow_screen"] = bool(answer.narrow)

    return st.session_state["narrow_screen"]


def render_report_charts(page_title):

    directory = CHART_DIRECTORIES.get(page_title)

    if directory is None:
        return

    charts = sorted(directory.glob("*.html"))

    if not charts:
        st.warning("No analytical charts found.")
        return

    with st.expander(f"Supporting analysis: {len(charts)} study charts"):

        st.caption(
            f"{len(charts)} study charts. {CHART_BASIS[page_title]}. "
            "Choose a chart, then hover for exact values."
        )

        selected_chart = st.selectbox(
            "Choose a chart",
            options=charts,
            format_func=lambda x: note_for(page_title, x.stem)["title"],
            key=f"report_chart_{page_title}",
        )

        small = narrow_screen()

        try:

            fig, _ = load_chart(
                str(selected_chart),
                selected_chart.stat().st_mtime_ns,
            )

            text = note_for(page_title, selected_chart.stem)

            if text["caution"]:
                callout(text["caution"], "warn", "Interpretation note")

            fig = present(fig, page_title, selected_chart.stem)

            st.plotly_chart(
                narrow(fig, selected_chart.stem) if small else fig,
                width="stretch",
                theme=None,
                config={"displayModeBar": False} if small else None,
                key=f"plot_{page_title}_{selected_chart.stem}",
            )

            note(
                f'{text["finding"]} <b class="lbl">Implication:</b>{text["meaning"]}',
                "Finding",
            )

            st.caption(scope_line(page_title, text))

            st.download_button(
                "Download this chart (HTML)",
                data=chart_html(
                    str(selected_chart),
                    selected_chart.stat().st_mtime_ns,
                    page_title,
                ),
                file_name=selected_chart.name,
                mime="text/html",
                help="This chart and its notes as shown here. Opens in any browser, also offline.",
                on_click="ignore",
            )

        except Exception as error:
            st.error(str(error))
