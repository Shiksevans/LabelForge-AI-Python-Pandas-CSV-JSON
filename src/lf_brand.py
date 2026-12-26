"""Shared presentation helpers. No external fonts or network calls."""
from pathlib import Path
from urllib.parse import quote
import streamlit as st

HERE = Path(__file__).resolve().parent
ICON = str(HERE / "labelforge.png")
NAV = [
    "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "M3 4h18v16H3z M3 9h18 M3 14h18 M10 9v11",
    "M5 5h14 M5 12h14 M5 19h14 M9 3v4 M15 10v4 M10 17v4",
    "M12 16V3 M6 9l6-6 6 6 M3 15v5h18v-5",
    "M4 20V10 M10 20V4 M16 20v-7 M22 20H2",
    "M20 12a8 8 0 1 1-8-8 M9 11l3 3 9-10",
    "M4 4h16v13H9l-5 4z M8 10l3 3 5-6",
    "M12 3v13 M6 10l6 6 6-6 M3 16v5h18v-5",
]


def css():
    rules = [(HERE / "labelforge.css").read_text(encoding="utf-8")]
    for i, path in enumerate(NAV, 1):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{path}" stroke="black" stroke-width="1.8" fill="none" '
               'stroke-linecap="round" stroke-linejoin="round"/></svg>')
        rules.append(f'[data-testid="stSidebar"] [role="radiogroup"] > :nth-child({i} of label, :has(label)) label::before, [data-testid="stSidebar"] [role="radiogroup"] > label:nth-of-type({i})::before'
                     + '{mask:url("data:image/svg+xml,' + quote(svg, safe="") + '") center/contain no-repeat;}')
    return "\n".join(rules)


def sidebar_brand():
    col, title = st.columns([1, 4], vertical_alignment="center")
    col.image(ICON, width=42)
    title.markdown('<div class="lf-word">LabelForge <span>AI</span></div>'
                   '<div class="lf-small">Annotation lab</div>', unsafe_allow_html=True)


def banner(section, title, description):
    with st.container(key="lfhero"):
        st.markdown(f'<div class="lf-small">{section}</div>', unsafe_allow_html=True)
        st.title(title, anchor=False)
        st.write(description)


def chart(fig, **kwargs):
    fig.update_layout(font=dict(family="Segoe UI, Arial, sans-serif", size=13, color="#344e61"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hoverlabel=dict(bgcolor="#102b41", font_color="#ffffff"))
    fig.update_xaxes(gridcolor="#e4ecf1", automargin=True)
    fig.update_yaxes(gridcolor="#e4ecf1", automargin=True)
    return st.plotly_chart(fig, config={"displaylogo": False, "responsive": True}, **kwargs)
