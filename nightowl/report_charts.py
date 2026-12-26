from pathlib import Path
import json
import re

import streamlit as st
import plotly.graph_objects as go


ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "reports"


# What kind of figures each page's charts hold
CHART_BASIS = {
    "Financial Intelligence": "recorded results",
    "Experiment Analysis": "experimental estimates",
    "Demand Forecasting": "recorded demand and forecasts",
    "Interactive Decision Simulator": (
        "simulated results. Each chart tests its own assumptions, so figures "
        "can differ from your plan; the delivery-fee chart assumes no further "
        "orders are lost above ₹25"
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


def render_report_charts(page_title):

    directory = CHART_DIRECTORIES.get(page_title)

    if directory is None:
        return

    charts = sorted(directory.glob("*.html"))

    if not charts:
        st.warning("No analytical charts found.")
        return

    st.divider()

    st.subheader("Supporting analysis")

    st.caption(
        f"{len(charts)} interactive charts from the validated study "
        f"({CHART_BASIS[page_title]}). Choose a chart, then hover for exact values."
    )

    selected_chart = st.selectbox(
        "Choose a chart",
        options=charts,
        format_func=lambda x: (
            x.stem[3:].replace("_", " ").title()
        ),
        key=f"report_chart_{page_title}",
    )

    try:

        fig, html = load_chart(
            str(selected_chart),
            selected_chart.stat().st_mtime_ns,
        )

        st.plotly_chart(
            fig,
            width="stretch",
            theme=None,
            key=f"plot_{page_title}_{selected_chart.stem}",
        )

        st.download_button(
            "Download this chart (HTML)",
            data=html,
            file_name=selected_chart.name,
            mime="text/html",
        )

    except Exception as error:
        st.error(str(error))