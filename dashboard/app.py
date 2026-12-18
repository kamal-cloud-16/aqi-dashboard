"""India Air Quality: executive dashboard (Streamlit).

Design system
-------------
* Neutral surfaces, one accent (blue), hairline borders, no decorative colour.
* Categorical colour is reserved for at most 3 highlighted cities (validated palette,
  colour-blind safe on all pairs); every other city is drawn in neutral grey.
* AQI bands use the official CPCB scale in muted tones, only where the chart *is* about bands.
* Magnitude uses one warm sequential ramp; signed change uses a blue / grey / red diverging ramp.
* No dual axes, no rainbow scales, light & dark themes follow the viewer's device.

Run from the project root:   streamlit run dashboard/app.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FC = ROOT / "outputs" / "forecast"
QR = ROOT / "outputs" / "query_results"

st.set_page_config(page_title="India Air Quality | Executive Dashboard", page_icon="▪", layout="wide",
                   initial_sidebar_state="auto")

# =============================================================================== design tokens
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASONS = ["Winter", "Summer", "Monsoon", "Post-monsoon"]
CAT_ORDER = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]
CAT_RANGE = ["0–50", "51–100", "101–200", "201–300", "301–400", "401–500"]

THEMES = {
    "light": dict(
        BG="#F6F7F9", PANEL="#FFFFFF", GRID="#E6E8EC", AXIS="#D5D9E0", MUTED="#6B7280", TXT="#111827",
        TXT2="#374151", NEUTRAL="#C4C9D2", ACCENT="#257de0", HL=["#257de0", "#f47230", "#00b894"],
        GOOD="#0F7B3D", BAD="#C2342F", LAND="#EEF0F3", SIDEBAR="#EEF0F3",
        CAT={"Good": "#5E9E6E", "Satisfactory": "#A7C46B", "Moderate": "#E2C356", "Poor": "#E39046",
             "Very Poor": "#CC5A4E", "Severe": "#8F3B3B"},
        HEAT=["#FBF3EA", "#F6D3AE", "#EE9E6A", "#D4603C", "#9E2F25", "#5E1A16"],
        SEQ=["#EEF4FD", "#B6D5F8", "#6AABF1", "#257de0", "#0F4A96"],
        DIV=["#1b64be", "#84b9f3", "#EFEFEF", "#F0A39A", "#C2342F"]),
    "dark": dict(
        BG="#0F1115", PANEL="#16191F", GRID="#262A33", AXIS="#323844", MUTED="#8B93A1", TXT="#E8EAED",
        TXT2="#C3C8D0", NEUTRAL="#3C424D", ACCENT="#338ced", HL=["#338ced", "#e76624", "#00a888"],
        GOOD="#3FB950", BAD="#F47067", LAND="#1C2027", SIDEBAR="#13161B",
        CAT={"Good": "#4E8C5D", "Satisfactory": "#8FAE58", "Moderate": "#C9AB45", "Poor": "#CF7F3B",
             "Very Poor": "#BF5045", "Severe": "#8E3A3A"},
        HEAT=["#1E2228", "#4A3426", "#874A2C", "#C2602F", "#E8854F", "#FFC19A"],
        SEQ=["#1A2230", "#173B66", "#1b64be", "#519ced", "#B6D5F8"],
        DIV=["#519ced", "#1F4E86", "#383838", "#8C3A36", "#F47067"]),
}
# Streamlit does not rerun the script when a viewer switches theme in ⋮ → Settings (GitHub #11920),
# so the charts and custom CSS would keep the old colours. This tiny watcher reads the text colour
# Streamlit applies to the app (never overridden by our CSS), and when the theme flips it sends the
# new mode to Python, which triggers a rerun with the right palette.
_THEME_JS = """
export default function(component) {
  const { setTriggerValue } = component;
  const detect = () => {
    const app = document.querySelector('.stApp');
    if (!app) return null;
    const m = getComputedStyle(app).color.match(/\\d+(\\.\\d+)?/g);
    if (!m) return null;
    const [r, g, b] = m.map(Number);
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) > 128 ? 'dark' : 'light';
  };
  const check = () => {
    const mode = detect();
    if (mode && mode !== window.__aqiThemeSent) {
      window.__aqiThemeSent = mode;
      setTriggerValue('mode', mode);
    }
  };
  check();
  const id = setInterval(check, 400);
  return () => clearInterval(id);
}
"""
MODE = None
try:
    _probe = st.components.v2.component("aqi_theme_watch", html="<span></span>", js=_THEME_JS)
    _res = _probe(key="aqi_theme_watch", on_mode_change=lambda: None)
    if getattr(_res, "mode", None) in ("light", "dark"):
        st.session_state["aqi_mode"] = _res.mode
    MODE = st.session_state.get("aqi_mode")
except Exception:  # noqa: BLE001  (older Streamlit without components v2)
    pass
if MODE is None:
    try:
        MODE = "light" if st.context.theme.type == "light" else "dark"
    except Exception:  # noqa: BLE001  (bare mode)
        MODE = "dark"
T = THEMES[MODE]
BG, PANEL, GRID, AXIS, MUTED, TXT, TXT2 = T["BG"], T["PANEL"], T["GRID"], T["AXIS"], T["MUTED"], T["TXT"], T["TXT2"]
NEUTRAL, ACCENT, HL, CAT_COL = T["NEUTRAL"], T["ACCENT"], T["HL"], T["CAT"]
FONT = "Inter, -apple-system, 'Segoe UI', Roboto, sans-serif"


def scale(colors):
    return [[i / (len(colors) - 1), c] for i, c in enumerate(colors)]


HEAT, SEQ, DIV = scale(T["HEAT"]), scale(T["SEQ"]), scale(T["DIV"])

# =============================================================================== CSS
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea {{font-family: {FONT} !important;}}
.stApp {{background: {BG};}}
.block-container {{padding: 3.6rem 2.2rem 3rem 2.2rem; max-width: 1480px;}}
header[data-testid="stHeader"] {{background: {BG}E6; backdrop-filter: blur(6px);}}
.st-key-aqi_theme_watch {{display: none !important;}}
footer, [data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{display: none !important;}}
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {{background: {T["SIDEBAR"]} !important; border-right: 1px solid {GRID};}}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p, section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{color: {TXT2};}}
section[data-testid="stSidebar"] [data-baseweb="tag"] span, section[data-testid="stSidebar"] [data-baseweb="tag"] {{color: #fff !important;}}
section[data-testid="stSidebar"] label p {{font-size: .78rem; color: {MUTED}; font-weight: 500;}}

/* header */
.hdr {{display: flex; justify-content: space-between; align-items: flex-end; gap: 24px;
      padding: 4px 0 16px 0; border-bottom: 1px solid {GRID}; margin-bottom: 6px;}}
.hdr .eyebrow {{font-size: .72rem; letter-spacing: .08em; text-transform: uppercase; color: {MUTED}; font-weight: 600;}}
.hdr h1 {{font-size: 1.6rem; font-weight: 700; letter-spacing: -.015em; color: {TXT}; margin: 4px 0 4px 0; padding: 0;}}
.hdr .sub {{color: {MUTED}; font-size: .88rem;}}
.hdr .meta {{text-align: right; font-size: .78rem; color: {MUTED}; white-space: nowrap;}}
.hdr .meta b {{display: block; color: {TXT}; font-size: .95rem; font-weight: 600;}}
.legend-aqi {{display: flex; flex-wrap: wrap; gap: 14px; font-size: .74rem; color: {MUTED}; margin: 10px 0 2px 0;}}
.legend-aqi span {{display: inline-flex; align-items: center; gap: 6px;}}
.legend-aqi i {{width: 10px; height: 10px; border-radius: 2px; display: inline-block;}}

/* tabs: underline style */
div[data-testid="stTabs"] [role="tablist"] {{gap: 2px; border-bottom: 1px solid {GRID}; flex-wrap: nowrap;
      overflow-x: auto; scrollbar-width: none;}}
div[data-testid="stTabs"] [role="tab"] {{padding: 10px 14px; height: auto; white-space: nowrap;}}
div[data-testid="stTabs"] [role="tab"] p {{font-size: .88rem !important; color: {MUTED}; font-weight: 500;}}
div[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{color: {TXT}; font-weight: 600;}}
div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{background: {ACCENT}; height: 2px;}}
div[data-testid="stTabs"] [data-baseweb="tab-border"] {{display: none;}}

/* cards */
div[data-testid="stPlotlyChart"] {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; padding: 4px 6px 0 6px;}}
.kpis {{display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 14px 0 14px 0;}}
.kpi {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; padding: 14px 16px 12px 16px; position: relative;
      min-height: 112px;}}
.kpi .l {{font-size: .7rem; letter-spacing: .07em; text-transform: uppercase; color: {MUTED}; font-weight: 600;}}
.kpi .v {{font-size: 1.7rem; font-weight: 650; color: {TXT}; margin-top: 6px; line-height: 1.1; letter-spacing: -.01em;}}
.kpi .d {{font-size: .76rem; font-weight: 600; margin-top: 6px;}}
.kpi .s {{font-size: .76rem; color: {MUTED}; margin-top: 3px; max-width: calc(100% - 86px);}}
.kpi svg {{position: absolute; right: 14px; bottom: 14px;}}
.panel {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px;}}
.panel h4 {{margin: 0 0 10px 0; font-size: .9rem; font-weight: 600; color: {TXT};}}
.findings {{display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px 28px;}}
.finding {{display: flex; gap: 12px; font-size: .86rem; color: {TXT2}; line-height: 1.5;}}
.finding .ix {{color: {MUTED}; font-weight: 600; font-size: .78rem; min-width: 18px; padding-top: 2px;}}
.finding b {{color: {TXT}; font-weight: 600;}}
.note {{color: {MUTED}; font-size: .76rem; line-height: 1.45; margin: 6px 2px 20px 2px;}}
.note b {{color: {TXT2}; font-weight: 600;}}
.h2 {{font-size: 1rem; font-weight: 600; color: {TXT}; margin: 18px 0 2px 0;}}
.h2sub {{font-size: .8rem; color: {MUTED}; margin-bottom: 10px;}}
.info {{border: 1px solid {GRID}; border-left: 3px solid {T['CAT']['Poor']}; background: {PANEL}; border-radius: 6px;
       padding: 10px 14px; font-size: .82rem; color: {TXT2}; margin: 12px 0;}}
.info b {{color: {TXT};}}
.profile {{display: flex; flex-wrap: wrap; align-items: center; gap: 28px; background: {PANEL}; border: 1px solid {GRID};
          border-radius: 10px; padding: 16px 20px; margin: 10px 0 14px 0;}}
.profile .name {{font-size: 1.35rem; font-weight: 700; color: {TXT};}}
.profile .where {{font-size: .8rem; color: {MUTED};}}
.chip {{display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: .72rem; font-weight: 600;
       border: 1px solid {GRID}; color: {TXT2}; margin-left: 8px; vertical-align: middle;}}
.chip i {{display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 6px;}}
.stats {{display: flex; flex-wrap: wrap; gap: 32px; margin-left: auto;}}
.stat .v {{font-size: 1.25rem; font-weight: 650; color: {TXT};}}
.stat .l {{font-size: .68rem; letter-spacing: .07em; text-transform: uppercase; color: {MUTED}; font-weight: 600;}}
.cmp {{display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin: 10px 0 14px 0;}}
.cmp .panel {{margin: 0;}}
.cmp table, .cmp tr, .cmp td {{border: none !important; background: transparent !important;}}
.cmp table {{width: 100%; border-collapse: collapse; font-size: .85rem;}}
.cmp td {{padding: 7px 0 !important; border-bottom: 1px solid {GRID} !important; color: {TXT2};}}
.cmp td:last-child {{text-align: right; color: {TXT}; font-weight: 600;}}
.swatch {{display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 8px;}}
.steps {{display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 8px 0 18px 0;}}
.step {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; padding: 14px 16px; font-size: .82rem; color: {TXT2};}}
.step .n {{font-size: .7rem; font-weight: 600; color: {MUTED}; letter-spacing: .08em;}}
.step b {{display: block; color: {TXT}; margin: 4px 0 4px 0; font-size: .9rem;}}
.brand {{display: flex; align-items: center; gap: 10px; padding-bottom: 10px; margin-bottom: 8px; border-bottom: 1px solid {GRID};}}
.brand .m {{width: 28px; height: 28px; border-radius: 6px; background: {ACCENT}; color: #fff; font-size: .72rem;
           font-weight: 700; display: flex; align-items: center; justify-content: center; letter-spacing: .03em;}}
.brand .t {{font-weight: 650; font-size: .92rem; color: {TXT};}} .brand .s {{font-size: .7rem; color: {MUTED};}}
.foot {{color: {MUTED}; font-size: .72rem; border-top: 1px solid {GRID}; padding-top: 12px; margin-top: 28px;}}

@media (max-width: 1100px) {{
  .findings {{grid-template-columns: 1fr;}}
  .stats {{margin-left: 0;}}
}}
@media (max-width: 640px) {{
  .block-container {{padding: 3.4rem .8rem 2rem .8rem !important;}}
  .legend-aqi {{gap: 4px 12px; font-size: .7rem; line-height: 1.3;}}
  .legend-aqi span {{gap: 4px;}}
  .hdr {{flex-direction: column; align-items: flex-start; gap: 8px;}}
  .hdr h1 {{font-size: 1.22rem;}} .hdr .meta {{text-align: left;}}
  .kpis {{grid-template-columns: 1fr 1fr; gap: 8px;}}
  .kpis .kpi:last-child:nth-child(odd) {{grid-column: span 2;}}
  .kpi {{min-height: 92px; padding: 12px;}} .kpi .v {{font-size: 1.25rem;}} .kpi .s {{max-width: 100%;}}
  .kpi svg {{display: none;}}
  .cmp {{grid-template-columns: 1fr;}}
  .stats {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; width: 100%;}}
  .stat .v {{font-size: 1.05rem;}}
  .profile {{gap: 14px;}}
  div[data-testid="stTabs"] [role="tab"] {{padding: 8px 10px;}}
  div[data-testid="stPlotlyChart"] {{padding: 0 2px;}}
}}
</style>
""", unsafe_allow_html=True)


# =============================================================================== helpers
def style(fig: go.Figure, title: str, x: str | None = None, y: str | None = None, h: int = 360,
          legend: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0.01, xanchor="left", y=0.975, yanchor="top",
                   font=dict(size=14, color=TXT, family=FONT, weight=600)),
        paper_bgcolor=PANEL, plot_bgcolor=PANEL, height=h, autosize=True, dragmode=False,
        font=dict(family=FONT, color=MUTED, size=11.5),
        margin=dict(l=10, r=18, t=76 if legend else 52, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None,
                    bgcolor="rgba(0,0,0,0)", font=dict(size=11, color=TXT2), itemsizing="constant"),
        showlegend=legend, hoverlabel=dict(bgcolor=PANEL, bordercolor=AXIS, font=dict(color=TXT, family=FONT)),
        barcornerradius=3, bargap=0.32,
    )
    ax = dict(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS, ticks="", showline=False,
              tickfont=dict(color=MUTED, size=11), title_font=dict(color=MUTED, size=11))
    fig.update_xaxes(**ax, title_text=x)
    fig.update_yaxes(**ax, title_text=y)
    return fig


def chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch",
                    config={"displaylogo": False, "scrollZoom": False, "displayModeBar": False, "responsive": True})


def note(shows: str, not_shows: str) -> None:
    st.markdown(f"<div class='note'><b>Shows</b> {shows} &nbsp;&nbsp;<b>Does not show</b> {not_shows}</div>",
                unsafe_allow_html=True)


def h2(title: str, sub: str = "") -> None:
    st.markdown(f"<div class='h2'>{title}</div>" + (f"<div class='h2sub'>{sub}</div>" if sub else ""),
                unsafe_allow_html=True)


def category(v: float) -> str:
    if pd.isna(v):
        return "n/a"
    for c, hi in zip(CAT_ORDER, [50, 100, 200, 300, 400, 10_000]):
        if v <= hi:
            return c
    return "Severe"


def chip(v: float) -> str:
    c = category(v)
    return f"<span class='chip'><i style='background:{CAT_COL.get(c, NEUTRAL)}'></i>{c}</span>"


def pct(v: float) -> str:
    return f"{v:.1f}%" if v < 10 else f"{v:.0f}%"


def sparkline(vals, w=76, h=26) -> str:
    v = [x for x in vals if pd.notna(x)]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(v) - 1):.1f},{h - 2 - (x - lo) / rng * (h - 4):.1f}" for i, x in enumerate(v))
    return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'><polyline points='{pts}' fill='none' "
            f"stroke='{MUTED}' stroke-width='1.5' stroke-linejoin='round' opacity='.8'/></svg>")


def kpi(label: str, value: str, sub: str = "", delta: float | None = None, unit: str = "", spark=None) -> str:
    d = ""
    if delta is not None and pd.notna(delta):
        better = delta < 0  # lower AQI = better air
        d = (f"<div class='d' style='color:{T['GOOD'] if better else T['BAD']}'>"
             f"{'▼' if delta < 0 else '▲'} {abs(delta):.1f}{unit} <span style='color:{MUTED};font-weight:500'>"
             f"vs prior year</span></div>")
    return (f"<div class='kpi'><div class='l'>{label}</div><div class='v'>{value}</div>{d}"
            f"<div class='s'>{sub}</div>{sparkline(spark) if spark is not None else ''}</div>")


def kpis(items: list[str]) -> None:
    st.markdown("<div class='kpis'>" + "".join(items) + "</div>", unsafe_allow_html=True)


def emphasis_lines(fig, data, x, y, key="City", hover_fmt=":.0f", end_labels=True, markers=False):
    """Grey context lines + coloured highlighted lines (max 3) with direct end labels."""
    mode = "lines+markers" if markers else "lines"
    for k, g in data.groupby(key):
        if k in hl_color:
            continue
        fig.add_trace(go.Scatter(x=g[x], y=g[y], mode=mode, name=k, showlegend=False,
                                 line=dict(color=NEUTRAL, width=1), marker=dict(size=5, color=NEUTRAL),
                                 hovertemplate=f"{k}: %{{y{hover_fmt}}}<extra></extra>"))
    for k in hl_order:
        g = data[data[key] == k].dropna(subset=[y])
        if g.empty:
            continue
        fig.add_trace(go.Scatter(x=g[x], y=g[y], mode=mode, name=k, line=dict(color=hl_color[k], width=2.2),
                                 marker=dict(size=8, color=hl_color[k], line=dict(color=PANEL, width=1.5)),
                                 hovertemplate=f"<b>{k}</b>: %{{y{hover_fmt}}}<extra></extra>"))
        if end_labels:
            last = g.iloc[-1]
            fig.add_annotation(x=last[x], y=last[y], text=f" {k}", showarrow=False, xanchor="left",
                               font=dict(color=TXT2, size=11))


# =============================================================================== data
@st.cache_data
def load():
    k = pd.read_csv(CLEAN / "fact_city_day.csv", parse_dates=["Date"])
    e = pd.read_csv(CLEAN / "fact_aqi_daily_ext.csv", parse_dates=["Date"])
    city = pd.read_csv(CLEAN / "dim_city.csv")
    e = e.merge(city, on="City", how="left")
    fc = pd.read_csv(FC / "forecast.csv")
    met = pd.read_csv(FC / "model_metrics.csv")
    hold = pd.read_csv(FC / "holdout_predictions.csv")
    fest = pd.read_csv(ROOT / "data" / "external" / "festivals.csv", parse_dates=["date"])
    cs = pd.read_csv(QR / "q22_cross_source_check.csv")
    return k, e, city, fc, met, hold, fest, cs


kag, ext, dim_city, fc, metrics, hold, fest, cross = load()

# =============================================================================== sidebar
with st.sidebar:
    st.markdown("<div class='brand'><div class='m'>AQ</div><div><div class='t'>Air Quality Analytics</div>"
                "<div class='s'>India · 10 cities · CPCB data</div></div></div>", unsafe_allow_html=True)
    source = st.radio("Data source", ["CPCB bulletins · 2015–2023", "Kaggle city_day · 2015–2020"],
                      help="CPCB bulletins: official daily AQI, most recent. "
                           "Kaggle: the approved project dataset, includes pollutant concentrations.")
    src = "cpcb" if source.startswith("CPCB") else "kaggle"
    df_all = ext if src == "cpcb" else kag
    cities_all = sorted(df_all.City.unique())
    cities = st.multiselect("Cities", cities_all, default=cities_all, placeholder="All cities") or cities_all
    years_all = sorted(df_all.Year.unique())
    yr = st.select_slider("Years", options=years_all, value=(years_all[0], years_all[-1]))
    mr = st.select_slider("Months", options=MONTHS, value=("Jan", "Dec"))
    months = MONTHS[MONTHS.index(mr[0]): MONTHS.index(mr[1]) + 1]
    seasons = st.pills("Seasons", SEASONS, default=SEASONS, selection_mode="multi") or SEASONS
    default_hl = [c for c in ["Delhi", "Mumbai", "Bengaluru"] if c in cities]
    hl_order = st.multiselect("Highlight cities (max 3)", cities, default=default_hl, max_selections=3,
                              help="Highlighted cities get a colour in every chart; others stay grey.")
    st.caption("Poor or worse = AQI above 200 (CPCB). Missing days are excluded, never filled. "
               "Patterns are associations, not causes.")
    st.caption(f"Theme follows your device ({MODE}). Change it in ⋮ → Settings.")

hl_color = {c: HL[i] for i, c in enumerate(hl_order)}
m_idx = [MONTHS.index(m) + 1 for m in months]
df = df_all[df_all.City.isin(cities) & df_all.Year.between(*yr) & df_all.Month.isin(m_idx)
            & df_all.Season.isin(seasons)].copy()
dv = df.dropna(subset=["AQI"])
if dv.empty:
    st.warning("No data for the current filters.")
    st.stop()
st.sidebar.download_button("Download filtered data (CSV)", df.to_csv(index=False).encode(),
                           file_name=f"aqi_{src}_{yr[0]}_{yr[1]}.csv", mime="text/csv", width="stretch")

summ = (dv.groupby("City").agg(avg_aqi=("AQI", "mean"), days=("AQI", "size"),
                               poor=("AQI", lambda s: (s > 200).sum()))
        .assign(pct_poor=lambda d: 100 * d.poor / d.days).reset_index()
        .sort_values("avg_aqi", ascending=False))
ranked = summ.City.tolist()


LABEL_POS = {"Jaipur": "middle left", "Delhi": "top center", "Lucknow": "bottom center", "Patna": "top center",
             "Kolkata": "bottom right", "Ahmedabad": "top center", "Mumbai": "middle left",
             "Hyderabad": "middle right", "Bengaluru": "middle left", "Chennai": "middle right"}


def bar_colors(names):
    """Highlighted cities in their colour; others accent (no highlight) or neutral grey."""
    return [hl_color.get(c, NEUTRAL if hl_color else ACCENT) for c in names]


# =============================================================================== header
legend_html = "".join(f"<span><i style='background:{CAT_COL[c]}'></i>{c} {r}</span>"
                      for c, r in zip(CAT_ORDER, CAT_RANGE))
st.markdown(f"""
<div class='hdr'>
  <div>
    <div class='eyebrow'>Urban air quality · India</div>
    <h1>Which Indian cities breathe the worst air, and when?</h1>
    <div class='sub'>{dv.City.nunique()} cities · {dv.Date.min():%b %Y} – {dv.Date.max():%b %Y} ·
      {len(dv):,} city-days · Source: {source}</div>
    <div class='legend-aqi'>CPCB AQI&nbsp; {legend_html}</div>
  </div>
  <div class='meta'>Data through<b>{dv.Date.max():%d %b %Y}</b></div>
</div>""", unsafe_allow_html=True)

(t_over, t_city, t_cmp, t_season, t_health, t_fc, t_events, t_pol, t_dq, t_about) = st.tabs(
    ["Overview", "City profile", "Compare", "Seasonality", "Health days", "Forecast", "Events",
     "Pollutants", "Data quality", "Methodology"])

# =============================================================================== OVERVIEW
with t_over:
    if src == "kaggle" and "Ahmedabad" in cities:
        st.markdown("<div class='info'><b>Data note · Ahmedabad (Kaggle).</b> AQI is inflated by implausible CO "
                    "readings (average 22 mg/m³, about 10× other cities). Official CPCB bulletins report ~143 for "
                    "the same days versus ~360 here. Interpret Ahmedabad figures with caution.</div>",
                    unsafe_allow_html=True)
    yrs = dv.groupby("Year").AQI.agg(["mean", "size", lambda s: 100 * (s > 200).mean()])
    yrs.columns = ["mean", "n", "pct_poor"]
    yrs = yrs[yrs.n >= 0.5 * yrs.n.max()]
    d_aqi = yrs["mean"].iloc[-1] - yrs["mean"].iloc[-2] if len(yrs) > 1 else None
    d_poor = yrs.pct_poor.iloc[-1] - yrs.pct_poor.iloc[-2] if len(yrs) > 1 else None
    monthly = dv.set_index("Date").AQI.resample("MS").mean().tail(36)
    worst, best = summ.iloc[0], summ.iloc[-1]
    cov = (100 * df.AQI.notna().mean() if src == "kaggle" else
           100 * len(dv) / dv.groupby("City").Date.agg(lambda s: (s.max() - s.min()).days + 1).sum())
    kpis([
        kpi("Average AQI", f"{dv.AQI.mean():.0f}", category(dv.AQI.mean()), d_aqi, spark=monthly),
        kpi("Poor-or-worse days", pct(100 * (dv.AQI > 200).mean()),
            f"{(dv.AQI > 200).sum():,} of {len(dv):,} city-days", d_poor, " pts",
            spark=dv.set_index("Date").AQI.resample("MS").apply(lambda s: (s > 200).mean()).tail(36)),
        kpi("Most polluted", worst.City, f"Average AQI {worst.avg_aqi:.0f} · {category(worst.avg_aqi)}"),
        kpi("Cleanest", best.City, f"Average AQI {best.avg_aqi:.0f} · {category(best.avg_aqi)}"),
        kpi("Data coverage", f"{cov:.0f}%", "Valid AQI days / calendar days"),
    ])

    # key findings, generated from the current selection
    mon_avg = dv.groupby("Month").AQI.mean()
    cy = dv.groupby(["City", "Year"]).AQI.agg(["mean", "size"]).reset_index()
    cy = cy[cy["size"] >= 150]
    chg = []
    for c_, g in cy.groupby("City"):
        if len(g) >= 2:
            a, b = g.iloc[0], g.iloc[-1]
            chg.append((c_, 100 * (b["mean"] - a["mean"]) / a["mean"], int(a.Year), int(b.Year)))
    chg.sort(key=lambda t: t[1])
    sea = dv.groupby("Season").AQI.mean()
    ratio = sea.get("Winter", np.nan) / sea.get("Monsoon", np.nan)
    items = [f"<b>{worst.City} is the most polluted city</b>, averaging AQI {worst.avg_aqi:.0f}; "
             f"{pct(worst.pct_poor)} of its days are poor or worse.",
             f"<b>{MONTHS[int(mon_avg.idxmax()) - 1]} is the worst month</b> and "
             f"{MONTHS[int(mon_avg.idxmin()) - 1]} the cleanest"
             + (f"; winter AQI is {ratio:.1f}× the monsoon level." if pd.notna(ratio) else ".")]
    if chg:
        items.append(f"<b>{chg[0][0]} improved the most</b>: average AQI changed {chg[0][1]:+.0f}% "
                     f"between {chg[0][2]} and {chg[0][3]}.")
        w0 = chg[-1]
        items.append(f"<b>{w0[0]} {'is getting worse' if w0[1] > 0 else 'improved the least'}</b>: "
                     f"average AQI changed {w0[1]:+.0f}% between {w0[2]} and {w0[3]}.")
    st.markdown("<div class='panel'><h4>Key findings</h4><div class='findings'>" + "".join(
        f"<div class='finding'><span class='ix'>{i:02d}</span><span>{t}</span></div>" for i, t in enumerate(items, 1))
        + "</div></div>", unsafe_allow_html=True)

    l, r = st.columns([1.4, 1])
    with l:
        s2 = summ.sort_values("avg_aqi")
        fig = go.Figure(go.Bar(x=s2.avg_aqi, y=s2.City, orientation="h", marker_color=bar_colors(s2.City),
                               text=[f"{v:.0f}" for v in s2.avg_aqi], textposition="outside", cliponaxis=False,
                               textfont=dict(color=TXT2, size=11),
                               customdata=np.stack([s2.avg_aqi.map(category), s2.pct_poor], axis=1),
                               hovertemplate="<b>%{y}</b><br>Average AQI %{x:.0f} (%{customdata[0]})"
                                             "<br>Poor-or-worse days %{customdata[1]:.1f}%<extra></extra>"))
        for v, lab in [(100, "Satisfactory limit"), (200, "Poor threshold")]:
            fig.add_vline(x=v, line_width=1, line_color=AXIS)
            fig.add_annotation(x=v, y=1.0, yref="paper", text=lab, showarrow=False, yanchor="bottom",
                               font=dict(size=10, color=MUTED))
        fig.update_xaxes(range=[0, s2.avg_aqi.max() * 1.12], showgrid=False)
        fig.update_yaxes(showgrid=False)
        chart(style(fig, "Average AQI by city", "Average daily AQI", None, 420, legend=False))
        note("cities ranked by mean daily AQI for the selected period; highlighted cities in colour.",
             "day-to-day variation, or how much data each city is missing.")
    with r:
        mp = summ.merge(dim_city, on="City")
        span = max(1.0, mp.avg_aqi.max() - mp.avg_aqi.min())
        fig = go.Figure(go.Scattergeo(
            lat=mp.Lat, lon=mp.Lon, mode="markers+text", text=mp.City,
            textposition=[LABEL_POS.get(c, "top center") for c in mp.City],
            textfont=dict(size=10, color=TXT2),
            marker=dict(size=(8 + 26 * (mp.avg_aqi - mp.avg_aqi.min()) / span).tolist(),
                        color=[hl_color.get(c, ACCENT) for c in mp.City], opacity=.75,
                        line=dict(color=PANEL, width=2)),
            customdata=mp.avg_aqi, hovertemplate="<b>%{text}</b><br>Average AQI %{customdata:.0f}<extra></extra>"))
        fig.update_geos(projection_type="mercator", lataxis_range=[6, 36], lonaxis_range=[67, 97],
                        showcountries=True, countrycolor=AXIS, showland=True, landcolor=T["LAND"],
                        showocean=True, oceancolor=PANEL, bgcolor=PANEL, showframe=False, showcoastlines=False)
        chart(style(fig, "Geographic distribution", h=420, legend=False))
        note("city location; marker size is proportional to average AQI.", "pollution between or around cities.")

    cat = dv.groupby(["City", "AQI_Bucket"]).size().rename("days").reset_index()
    cat["pct"] = 100 * cat.days / cat.groupby("City").days.transform("sum")
    fig = go.Figure()
    for c_ in CAT_ORDER:
        g = cat[cat.AQI_Bucket == c_].set_index("City").reindex(ranked[::-1])
        fig.add_trace(go.Bar(y=g.index, x=g.pct, name=c_, orientation="h", marker_color=CAT_COL[c_],
                             marker_line=dict(color=PANEL, width=1.5), customdata=g.days.fillna(0),
                             hovertemplate=f"%{{y}} · {c_}: %{{x:.1f}}%% (%{{customdata:.0f}} days)<extra></extra>"))
    fig.update_layout(barmode="stack", barcornerradius=0, bargap=0.28)
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False)
    fig.update_yaxes(showgrid=False)
    chart(style(fig, "Share of days by CPCB category", None, None, 400))
    note("the mix of good-to-severe days in each city.", "when in the year those days occur (see Seasonality).")

    if cy.Year.nunique() > 1:
        cy["rank"] = cy.groupby("Year")["mean"].rank(ascending=False, method="first")
        fig = go.Figure()
        emphasis_lines(fig, cy, "Year", "rank", hover_fmt=":.0f", markers=True)
        fig.update_yaxes(autorange="reversed", dtick=1, showgrid=False, title_text="Rank (1 = most polluted)")
        fig.update_xaxes(dtick=1, showgrid=False, range=[cy.Year.min() - .2, cy.Year.max() + .8])
        chart(style(fig, "Pollution ranking over time", None, None, 380))
        note("each city's rank by annual average AQI (years with at least 150 valid days).",
             "the size of the gap between ranks.")

# =============================================================================== CITY PROFILE
with t_city:
    opts = sorted(ranked)
    pc = st.selectbox("City", opts, index=opts.index("Delhi") if "Delhi" in opts else 0)
    g = dv[dv.City == pc]
    row = summ[summ.City == pc].iloc[0]
    mavg = g.groupby("Month").AQI.mean().reindex(range(1, 13))
    info = dim_city[dim_city.City == pc].iloc[0]
    st.markdown(f"""
    <div class='profile'>
      <div><div class='name'>{pc}{chip(row.avg_aqi)}</div>
           <div class='where'>{info.State} · {info.Region} India · {len(g):,} days with data</div></div>
      <div class='stats'>
        <div class='stat'><div class='v'>{row.avg_aqi:.0f}</div><div class='l'>Average AQI</div></div>
        <div class='stat'><div class='v'>{ranked.index(pc) + 1} of {len(ranked)}</div><div class='l'>Pollution rank</div></div>
        <div class='stat'><div class='v'>{pct(row.pct_poor)}</div><div class='l'>Poor+ days</div></div>
        <div class='stat'><div class='v'>{MONTHS[int(mavg.idxmax()) - 1]}</div><div class='l'>Worst month</div></div>
        <div class='stat'><div class='v'>{MONTHS[int(mavg.idxmin()) - 1]}</div><div class='l'>Cleanest month</div></div>
      </div>
    </div>""", unsafe_allow_html=True)

    ly = int(g.Year.max())
    val, prev = g[g.Year == ly].AQI.mean(), g[g.Year == ly - 1].AQI.mean()
    fig = go.Figure(go.Indicator(
        mode="number+gauge+delta" if pd.notna(prev) else "number+gauge", value=val,
        number=dict(font=dict(size=30, color=TXT), valueformat=".0f"),
        delta=dict(reference=prev, valueformat=".0f", increasing=dict(color=T["BAD"]),
                   decreasing=dict(color=T["GOOD"])) if pd.notna(prev) else None,
        gauge=dict(shape="bullet", axis=dict(range=[0, 500], tickcolor=AXIS, tickfont=dict(color=MUTED, size=10)),
                   bar=dict(color=TXT, thickness=0.28), bgcolor=PANEL, borderwidth=0,
                   threshold=dict(line=dict(color=MUTED, width=2), thickness=0.8,
                                  value=prev if pd.notna(prev) else val),
                   steps=[dict(range=[lo, hi], color=CAT_COL[c]) for c, lo, hi in
                          zip(CAT_ORDER, [0, 50, 100, 200, 300, 400], [50, 100, 200, 300, 400, 500])]),
        domain=dict(x=[0.2, 1], y=[0.1, 0.9])))
    fig = style(fig, f"Average AQI in {ly}, against the CPCB scale", h=170, legend=False)
    fig.update_layout(margin=dict(l=10, r=24, t=48, b=10))
    chart(fig)
    note(f"{ly} average (the bar) against the CPCB bands; the thin grey tick marks the {ly - 1} average.",
         "daily extremes within the year.")

    l, r = st.columns(2)
    with l:
        wm = int(mavg.idxmax())
        fig = go.Figure(go.Bar(x=MONTHS, y=mavg.values,
                               marker_color=[T["CAT"]["Very Poor"] if i == wm else ACCENT for i in range(1, 13)],
                               hovertemplate="%{x}: AQI %{y:.0f}<extra></extra>"))
        fig.add_hline(y=200, line_width=1, line_color=TXT2, opacity=.5)
        fig.update_xaxes(showgrid=False)
        chart(style(fig, "Average AQI by calendar month", None, "Average AQI", 340, legend=False))
        note("the yearly cycle; the worst month is in red, the horizontal line is the Poor threshold (200).",
             "variation between years.")
    with r:
        fig = go.Figure()
        for c_, lo, hi in zip(CAT_ORDER, [0, 50, 100, 200, 300, 400], [50, 100, 200, 300, 400, 500]):
            fig.add_vrect(x0=lo, x1=hi, fillcolor=CAT_COL[c_], opacity=.12, line_width=0)
        fig.add_trace(go.Histogram(x=g.AQI, xbins=dict(start=0, end=500, size=10), marker_color=ACCENT,
                                   marker_line=dict(color=PANEL, width=1),
                                   hovertemplate="AQI %{x}: %{y} days<extra></extra>"))
        fig.update_xaxes(range=[0, 500], showgrid=False)
        chart(style(fig, "Distribution of daily AQI", "Daily AQI (background = CPCB band)", "Days", 340, legend=False))
        note("how often each AQI level occurs.", "when those days happen.")

    yy = g.groupby("Year").AQI.agg(["mean", "size", lambda s: 100 * (s > 200).mean()]).reset_index()
    yy.columns = ["Year", "mean", "n", "pct"]
    fig = go.Figure(go.Bar(x=yy.Year, y=yy["mean"], marker_color=ACCENT,
                           text=[f"{v:.0f}" for v in yy["mean"]], textposition="outside", cliponaxis=False,
                           textfont=dict(color=TXT2, size=11), customdata=np.stack([yy.pct, yy.n], axis=1),
                           hovertemplate="%{x}: AQI %{y:.0f}<br>Poor+ days %{customdata[0]:.1f}%"
                                         "<br>%{customdata[1]} days of data<extra></extra>"))
    fig.update_xaxes(dtick=1, showgrid=False)
    fig.update_yaxes(range=[0, yy["mean"].max() * 1.18])
    chart(style(fig, "Annual average AQI", None, "Average AQI", 320, legend=False))
    note("whether the city is getting cleaner (hover for share of poor days and data volume).",
         "partial years: check Data quality before comparing first and last years.")

# =============================================================================== COMPARE
with t_cmp:
    opts = sorted(ranked)
    a1, a2 = st.columns(2)
    ca = a1.selectbox("City A", opts, index=opts.index("Delhi") if "Delhi" in opts else 0, key="ca")
    cb = a2.selectbox("City B", opts, index=opts.index("Bengaluru") if "Bengaluru" in opts else min(1, len(opts) - 1),
                      key="cb")
    ccol = {cb: HL[1], ca: HL[0]}

    def stats(c_):
        g_ = dv[dv.City == c_]
        m_ = g_.groupby("Month").AQI.mean()
        return dict(avg=g_.AQI.mean(), poor=100 * (g_.AQI > 200).mean(), worst=MONTHS[int(m_.idxmax()) - 1],
                    best=MONTHS[int(m_.idxmin()) - 1], peak=g_.AQI.max(), days=len(g_), rank=ranked.index(c_) + 1)

    A, B = stats(ca), stats(cb)

    def side(name, d):
        rows = [("Average AQI", f"{d['avg']:.0f} · {category(d['avg'])}"), ("Poor-or-worse days", pct(d["poor"])),
                ("Pollution rank", f"{d['rank']} of {len(ranked)}"), ("Worst month", d["worst"]),
                ("Cleanest month", d["best"]), ("Highest daily AQI", f"{d['peak']:.0f}"),
                ("Days with data", f"{d['days']:,}")]
        return (f"<div class='panel'><h4><span class='swatch' style='background:{ccol[name]}'></span>{name}</h4>"
                "<table>" + "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows) + "</table></div>")

    st.markdown(f"<div class='cmp'>{side(ca, A)}{side(cb, B)}</div>", unsafe_allow_html=True)
    if ca != cb and B["avg"]:
        ratio = A["avg"] / B["avg"]
        st.markdown(f"<div class='panel'><h4>Summary</h4><div class='finding'><span>On average, <b>{ca}</b> records "
                    f"an AQI <b>{ratio:.1f}×</b> that of <b>{cb}</b> ({A['avg']:.0f} vs {B['avg']:.0f}). "
                    f"Poor-or-worse air occurs on <b>{pct(A['poor'])}</b> of days in {ca} and <b>{pct(B['poor'])}</b> "
                    f"in {cb}.</span></div></div>", unsafe_allow_html=True)
    l, r = st.columns(2)
    with l:
        fig = go.Figure()
        for c_ in dict.fromkeys([ca, cb]):
            m_ = dv[dv.City == c_].groupby("Month").AQI.mean().reindex(range(1, 13))
            fig.add_trace(go.Scatter(x=MONTHS, y=m_.values, name=c_, mode="lines+markers",
                                     line=dict(color=ccol[c_], width=2),
                                     marker=dict(size=7, line=dict(color=PANEL, width=1.5)),
                                     hovertemplate=f"<b>{c_}</b> %{{x}}: %{{y:.0f}}<extra></extra>"))
        fig.add_hline(y=200, line_width=1, line_color=AXIS)
        fig.update_xaxes(showgrid=False)
        chart(style(fig, "Seasonal profile", None, "Average AQI", 340))
        note("average AQI in each calendar month for both cities.", "differences between years.")
    with r:
        yy = dv[dv.City.isin([ca, cb])].groupby(["City", "Year"]).AQI.agg(["mean", "size"]).reset_index()
        yy = yy[yy["size"] >= 150]
        fig = go.Figure()
        for c_ in dict.fromkeys([ca, cb]):
            g_ = yy[yy.City == c_]
            fig.add_trace(go.Bar(x=g_.Year, y=g_["mean"], name=c_, marker_color=ccol[c_],
                                 marker_line=dict(color=PANEL, width=2),
                                 hovertemplate=f"<b>{c_}</b> %{{x}}: %{{y:.0f}}<extra></extra>"))
        fig.update_layout(barmode="group")
        fig.update_xaxes(dtick=1, showgrid=False)
        chart(style(fig, "Annual average AQI", None, "Average AQI", 340))
        note("which city improved faster (years with at least 150 valid days).", "the causes of change.")

# =============================================================================== SEASONALITY
with t_season:
    mon = dv.groupby([dv.Date.dt.to_period("M").dt.to_timestamp().rename("Month_start"), "City"]) \
        .AQI.agg(["mean", "size"]).reset_index()
    mon = mon[mon["size"] >= 15].rename(columns={"mean": "aqi"})
    fig = go.Figure()
    emphasis_lines(fig, mon, "Month_start", "aqi")
    fig.add_hline(y=200, line_width=1, line_color=AXIS)
    fig.add_annotation(x=mon.Month_start.min(), y=200, text="Poor threshold", showarrow=False, xanchor="left",
                       yanchor="bottom", font=dict(size=10, color=MUTED), bgcolor=PANEL)
    fig.update_xaxes(showgrid=False)
    chart(style(fig, "Monthly average AQI", None, "Average AQI", 420))
    note("monthly mean AQI; highlighted cities in colour, all others in grey. Months with under 15 valid days hidden.",
         "daily peaks within a month.")

    l, r = st.columns([1.35, 1])
    with l:
        hm = dv.groupby(["City", "Month"]).AQI.mean().unstack().reindex(columns=range(1, 13)).reindex(ranked)
        fig = go.Figure(go.Heatmap(z=hm.values, x=MONTHS, y=hm.index, colorscale=HEAT, zmin=0, zmax=400,
                                   xgap=2, ygap=2, texttemplate="%{z:.0f}", textfont=dict(size=10),
                                   hovertemplate="%{y} · %{x}: AQI %{z:.0f}<extra></extra>",
                                   colorbar=dict(thickness=8, outlinewidth=0, tickfont=dict(color=MUTED, size=10),
                                                 title=dict(text="AQI", font=dict(color=MUTED, size=10)))))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=False, side="top")
        chart(style(fig, "City × month", None, None, 440, legend=False))
        note("typical AQI for each city in each calendar month, cities ranked worst first.", "year-to-year change.")
    with r:
        sm = dv.groupby(["City", "Season"]).AQI.mean().unstack().reindex(columns=SEASONS).reindex(ranked)
        fig = go.Figure(go.Heatmap(z=sm.values, x=SEASONS, y=sm.index, colorscale=HEAT, zmin=0, zmax=400,
                                   xgap=2, ygap=2, texttemplate="%{z:.0f}", textfont=dict(size=11), showscale=False,
                                   hovertemplate="%{y} · %{x}: AQI %{z:.0f}<extra></extra>"))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=False, side="top")
        chart(style(fig, "City × season (IMD)", None, None, 440, legend=False))
        note("winter versus monsoon contrast for each city.", "the cause: weather, crop burning and festivals overlap.")

    opts = sorted(dv.City.unique())
    cc = st.selectbox("Daily calendar for", opts, index=opts.index("Delhi") if "Delhi" in opts else 0)
    cal = dv[dv.City == cc].assign(doy=lambda d: d.Date.dt.day_of_year)
    piv = cal.pivot_table(index="Year", columns="doy", values="AQI")
    fig = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=piv.index.astype(str), colorscale=HEAT, zmin=0, zmax=500,
                               ygap=2, hovertemplate="%{y}, day %{x}: AQI %{z:.0f}<extra></extra>",
                               colorbar=dict(thickness=8, outlinewidth=0, tickfont=dict(color=MUTED, size=10))))
    fig.update_xaxes(tickvals=[1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335], ticktext=MONTHS, showgrid=False)
    fig.update_yaxes(showgrid=False)
    chart(style(fig, f"{cc}: every day, every year", None, None, 300, legend=False))
    note("one cell per day; blank cells are missing data.", "variation within a day.")

# =============================================================================== HEALTH DAYS
with t_health:
    yy = dv.groupby(["City", "Year"]).AQI.agg(days="size", poor=lambda s: (s > 200).sum()).reset_index()
    yy["pct"] = 100 * yy.poor / yy.days
    l, r = st.columns(2)
    with l:
        s2 = summ.sort_values("poor")
        fig = go.Figure(go.Bar(x=s2.poor, y=s2.City, orientation="h", marker_color=bar_colors(s2.City),
                               text=[f"{p:,} · {pct(q)}" for p, q in zip(s2.poor, s2.pct_poor)],
                               textposition="outside", cliponaxis=False, textfont=dict(color=TXT2, size=11),
                               hovertemplate="%{y}: %{x:,} days<extra></extra>"))
        fig.update_xaxes(range=[0, max(1, s2.poor.max()) * 1.3], showgrid=False)
        fig.update_yaxes(showgrid=False)
        chart(style(fig, "Poor-or-worse days (AQI > 200)", "Number of days", None, 420, legend=False))
        note("count and share of unhealthy days per city.", "missing days: cities with gaps look better than they are.")
    with r:
        fig = go.Figure()
        emphasis_lines(fig, yy[yy.days >= 150], "Year", "pct", hover_fmt=":.1f", markers=True)
        fig.update_xaxes(dtick=1, showgrid=False)
        fig.update_yaxes(ticksuffix="%")
        chart(style(fig, "Share of poor-or-worse days by year", None, "% of valid days", 420))
        note("whether unhealthy days are rising or falling (years with at least 150 valid days).",
             "statistical significance of the change.")

    def streak(g_):
        b = g_.sort_values("Date").set_index("Date").AQI > 200
        best_, cur, start, bs, prev_ = 0, 0, None, None, None
        for d, v in b.items():
            if v and prev_ is not None and (d - prev_).days == 1 and cur > 0:
                cur += 1
            elif v:
                cur, start = 1, d
            else:
                cur = 0
            if cur > best_:
                best_, bs = cur, start
            prev_ = d
        return pd.Series({"Longest streak (days)": best_, "Starting": bs})

    stk = dv.groupby("City")[["Date", "AQI"]].apply(streak).reset_index() \
        .sort_values("Longest streak (days)", ascending=False)
    stk["Starting"] = pd.to_datetime(stk["Starting"]).dt.strftime("%d %b %Y")
    l, r = st.columns([1, 1.25])
    with l:
        h2("Longest run of consecutive poor-or-worse days")
        st.dataframe(stk, hide_index=True, width="stretch",
                     column_config={"Longest streak (days)": st.column_config.ProgressColumn(
                         format="%d", min_value=0, max_value=int(stk["Longest streak (days)"].max() or 1))})
        note("the longest unbroken stretch of unhealthy air.", "streaks interrupted by a single missing day.")
    with r:
        dow = dv.assign(dow=dv.Date.dt.day_name().str[:3]).groupby(["City", "dow"]).AQI.mean().unstack() \
            .reindex(columns=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]).reindex(ranked)
        dev = dow.sub(dow.mean(axis=1), axis=0)
        lim = max(1.0, float(np.nanmax(np.abs(dev.values))))
        fig = go.Figure(go.Heatmap(z=dev.values, x=dev.columns, y=dev.index, colorscale=DIV, zmin=-lim, zmax=lim,
                                   xgap=2, ygap=2, texttemplate="%{z:+.0f}", textfont=dict(size=10),
                                   hovertemplate="%{y} · %{x}: %{z:+.1f} vs city average<extra></extra>",
                                   colorbar=dict(thickness=8, outlinewidth=0, tickfont=dict(color=MUTED, size=10))))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=False, side="top")
        chart(style(fig, "Day-of-week effect (vs each city's own average)", None, None, 400, legend=False))
        note("red = worse than usual for that city, blue = better.", "traffic volumes directly.")

# =============================================================================== FORECAST
with t_fc:
    f = fc[(fc.source == src) & fc.City.isin(cities)]
    avail = sorted(f.City.unique())
    if not avail:
        st.info("No forecast is available for the selected cities with this data source.")
    else:
        fcity = st.selectbox("City", avail, index=avail.index("Delhi") if "Delhi" in avail else 0, key="fc")
        g = f[f.City == fcity].copy()
        g["ds"] = pd.to_datetime(g.ds)
        act, pr = g[g.type == "actual"], g[g.type == "forecast"]
        best_model = pr.model.iloc[0]
        m = metrics[(metrics.source == src) & (metrics.City == fcity)].sort_values("MAE")
        nxt = pr.iloc[0]
        kpis([kpi("Selected model", best_model, "Lowest error on 6-month hold-out"),
              kpi("Hold-out MAE", f"{m.MAE.iloc[0]:.1f}", "Mean absolute error, AQI points"),
              kpi("Hold-out MAPE", f"{m.MAPE.iloc[0]:.1f}%", "Mean absolute percentage error"),
              kpi(f"Forecast · {nxt.ds:%b %Y}", f"{nxt.avg_aqi:.0f}", category(nxt.avg_aqi))])
        tail = act[act.ds >= act.ds.max() - pd.DateOffset(months=36)]
        fig = go.Figure()
        if pr.upper.notna().any():
            fig.add_trace(go.Scatter(x=list(pr.ds) + list(pr.ds[::-1]), y=list(pr.upper) + list(pr.lower[::-1]),
                                     fill="toself", fillcolor=HL[1] + "26", line=dict(width=0), mode="lines",
                                     name="80% interval", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=tail.ds, y=tail.avg_aqi, name="Actual", mode="lines",
                                 line=dict(color=ACCENT, width=2), hovertemplate="%{x|%b %Y}: %{y:.0f}<extra></extra>"))
        bridge = pd.concat([tail.tail(1), pr])
        fig.add_trace(go.Scatter(x=bridge.ds, y=bridge.avg_aqi, name=f"Forecast ({best_model})", mode="lines+markers",
                                 line=dict(color=HL[1], width=2, dash="dash"), marker=dict(size=7),
                                 hovertemplate="%{x|%b %Y}: %{y:.0f}<extra></extra>"))
        fig.add_hline(y=200, line_width=1, line_color=AXIS)
        fig.update_xaxes(showgrid=False)
        chart(style(fig, f"{fcity}: monthly AQI, last 36 months and 3-month forecast", None, "Average AQI", 400))
        note("expected monthly average AQI for the next 3 months (dashed), with an 80% interval where available.",
             "single-day spikes; the forecast assumes past seasonal patterns continue.")
        l, r = st.columns(2)
        with l:
            mm = m.sort_values("MAE", ascending=False)
            fig = go.Figure(go.Bar(x=mm.MAE, y=mm.model, orientation="h",
                                   marker_color=[ACCENT if x == best_model else NEUTRAL for x in mm.model],
                                   text=[f"{v:.1f}" for v in mm.MAE], textposition="outside", cliponaxis=False,
                                   textfont=dict(color=TXT2, size=11),
                                   customdata=mm[["RMSE", "MAPE"]].values,
                                   hovertemplate="%{y}: MAE %{x:.1f} · RMSE %{customdata[0]:.1f} · "
                                                 "MAPE %{customdata[1]:.1f}%<extra></extra>"))
            fig.update_xaxes(range=[0, mm.MAE.max() * 1.25], showgrid=False)
            fig.update_yaxes(showgrid=False)
            chart(style(fig, "Model comparison: hold-out MAE (lower is better)", "AQI points", None, 300, legend=False))
            note("error of each model on the last 6 known months; the selected model is in blue.",
                 "performance for other cities.")
        with r:
            h = hold[(hold.source == src) & (hold.City == fcity)]
            fig = go.Figure()
            for mdl in ["MA3", "SeasonalNaive", "HoltWinters", "SARIMA"]:
                if mdl == best_model:
                    continue
                hh = h[h.model == mdl]
                fig.add_trace(go.Scatter(x=hh.ds, y=hh.predicted, name=mdl, mode="lines",
                                         line=dict(color=NEUTRAL, width=1), showlegend=False,
                                         hovertemplate=f"{mdl}: %{{y:.0f}}<extra></extra>"))
            hb = h[h.model == best_model]
            fig.add_trace(go.Scatter(x=hb.ds, y=hb.actual, name="Actual", mode="lines+markers",
                                     line=dict(color=ACCENT, width=2), marker=dict(size=7)))
            fig.add_trace(go.Scatter(x=hb.ds, y=hb.predicted, name=best_model, mode="lines+markers",
                                     line=dict(color=HL[1], width=2, dash="dash"), marker=dict(size=7)))
            fig.update_xaxes(showgrid=False)
            chart(style(fig, "Hold-out check: actual vs predicted", None, "Average AQI", 300))
            note("selected model against actuals; other models in grey.", "uncertainty of each model.")
        if src == "kaggle":
            st.markdown("<div class='info'><b>Note.</b> The Kaggle hold-out period (Jan–Jun 2020) includes the COVID "
                        "lockdown, so errors are larger than usual: no model could anticipate the sudden drop.</div>",
                        unsafe_allow_html=True)

# =============================================================================== EVENTS
with t_events:
    base = df_all[df_all.City.isin(cities)].dropna(subset=["AQI"])
    rows = []
    for _, fr in fest.iterrows():
        d = fr.date
        w = base[(base.Date >= d - pd.Timedelta(days=10)) & (base.Date <= d + pd.Timedelta(days=3))]
        for c_, g_ in w.groupby("City"):
            dwk = g_[g_.Date >= d - pd.Timedelta(days=3)].AQI.mean()
            wb = g_[g_.Date <= d - pd.Timedelta(days=4)].AQI.mean()
            if pd.notna(dwk) and pd.notna(wb):
                rows.append(dict(City=c_, Year=fr.year, diwali=dwk, before=wb, diff=dwk - wb))
    dw = pd.DataFrame(rows)
    l, r = st.columns(2)
    with l:
        if not dw.empty:
            avg = dw.groupby("City")[["before", "diwali"]].mean().reset_index().sort_values("diwali")
            fig = go.Figure()
            for _, rr in avg.iterrows():
                fig.add_trace(go.Scatter(x=[rr.before, rr.diwali], y=[rr.City] * 2, mode="lines",
                                         line=dict(color=AXIS, width=2), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=avg.before, y=avg.City, mode="markers", name="Week before (D−10 to D−4)",
                                     marker=dict(size=10, color=NEUTRAL, line=dict(color=PANEL, width=2)),
                                     hovertemplate="%{y}: %{x:.0f}<extra>Week before</extra>"))
            fig.add_trace(go.Scatter(x=avg.diwali, y=avg.City, mode="markers", name="Diwali week (D−3 to D+3)",
                                     marker=dict(size=10, color=HL[1], line=dict(color=PANEL, width=2)),
                                     hovertemplate="%{y}: %{x:.0f}<extra>Diwali week</extra>"))
            fig.update_yaxes(showgrid=False)
            chart(style(fig, "Diwali week vs the week before (average across years)", "Average AQI", None, 420))
            note("AQI around Diwali compared with the preceding week.",
                 "the effect of fireworks alone: Diwali coincides with the seasonal post-monsoon rise.")
    with r:
        lk = []
        for c_, g_ in base.groupby("City"):
            a = g_[(g_.Date >= "2019-03-25") & (g_.Date <= "2019-05-31")].AQI.mean()
            b = g_[(g_.Date >= "2020-03-25") & (g_.Date <= "2020-05-31")].AQI.mean()
            if pd.notna(a) and pd.notna(b):
                lk.append(dict(City=c_, pct=100 * (b - a) / a, a=a, b=b))
        if lk:
            lk = pd.DataFrame(lk).sort_values("pct", ascending=False)
            fig = go.Figure(go.Bar(x=lk.pct, y=lk.City, orientation="h", marker_color=ACCENT,
                                   text=[f"{p:.0f}%" for p in lk.pct], textposition="outside", cliponaxis=False,
                                   textfont=dict(color=TXT2, size=11), customdata=np.stack([lk.a, lk.b], axis=1),
                                   hovertemplate="%{y}: %{customdata[0]:.0f} → %{customdata[1]:.0f}<extra></extra>"))
            fig.update_xaxes(range=[min(lk.pct.min() * 1.25, -1), 0], ticksuffix="%", showgrid=False)
            fig.update_yaxes(showgrid=False)
            chart(style(fig, "COVID lockdown: 25 Mar–31 May 2020 vs same dates 2019", "Change in average AQI",
                        None, 420, legend=False))
            note("how much lower AQI was during the lockdown.",
                 "weather differences between the two years: a natural experiment, not a controlled one.")
    if not dw.empty:
        pv = dw.pivot(index="City", columns="Year", values="diff").reindex([c for c in ranked if c in set(dw.City)])
        lim = max(1.0, float(np.nanmax(np.abs(pv.values))))
        fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns.astype(str), y=pv.index, colorscale=DIV, zmin=-lim,
                                   zmax=lim, xgap=2, ygap=2, texttemplate="%{z:+.0f}", textfont=dict(size=10),
                                   hovertemplate="%{y} %{x}: %{z:+.0f} AQI vs week before<extra></extra>",
                                   colorbar=dict(thickness=8, outlinewidth=0, tickfont=dict(color=MUTED, size=10))))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=False, side="top")
        chart(style(fig, "Diwali effect by year (Diwali week minus week before)", None, None, 380, legend=False))
        note("red = AQI rose during Diwali week, blue = it fell.", "the separate effect of later firecracker bans.")

# =============================================================================== POLLUTANTS
with t_pol:
    if src != "kaggle":
        st.info("Pollutant concentrations (PM2.5, PM10, NO₂, SO₂, CO, O₃) are only available in the Kaggle dataset. "
                "Switch the data source in the sidebar to view this page.")
    else:
        pol = ["PM2_5", "PM10", "NO2", "SO2", "CO", "O3"]
        l, r = st.columns([1.15, 1])
        with l:
            p = df.groupby("City").agg(cpcb=("PM2_5", lambda s: 100 * (s > 60).sum() / max(1, s.notna().sum())),
                                       who=("PM2_5", lambda s: 100 * (s > 15).sum() / max(1, s.notna().sum()))) \
                .reset_index().sort_values("who")
            fig = go.Figure()
            fig.add_trace(go.Bar(y=p.City, x=p.who, orientation="h", name="Above WHO guideline (15 µg/m³)",
                                 marker_color=NEUTRAL))
            fig.add_trace(go.Bar(y=p.City, x=p.cpcb, orientation="h", name="Above Indian standard (60 µg/m³)",
                                 marker_color=ACCENT))
            fig.update_layout(barmode="group", bargap=0.25)
            fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False)
            fig.update_yaxes(showgrid=False)
            chart(style(fig, "Days with PM2.5 above the 24-hour limit", "% of days", None, 440))
            note("how often fine particulate matter breaches each standard.", "health outcomes directly.")
        with r:
            pm = df.groupby("City")[pol].mean().reindex([c for c in ranked if c in set(df.City)])
            z = (pm - pm.mean()) / pm.std()
            fig = go.Figure(go.Heatmap(z=z.values, x=["PM2.5", "PM10", "NO₂", "SO₂", "CO", "O₃"], y=z.index,
                                       text=pm.round(1).values, texttemplate="%{text}", textfont=dict(size=10),
                                       colorscale=DIV, zmid=0, xgap=2, ygap=2,
                                       hovertemplate="%{y} · %{x}: %{text} (z = %{z:.1f})<extra></extra>",
                                       colorbar=dict(thickness=8, outlinewidth=0,
                                                     title=dict(text="z", font=dict(color=MUTED)),
                                                     tickfont=dict(color=MUTED, size=10))))
            fig.update_yaxes(autorange="reversed", showgrid=False)
            fig.update_xaxes(showgrid=False, side="top")
            chart(style(fig, "Pollutant profile (average concentration)", None, None, 440, legend=False))
            note("cell = average concentration; colour = how unusual vs other cities (red = high). CO in mg/m³.",
                 "the sources of each pollutant.")
        mm = df.groupby("Month")[["PM2_5", "PM10", "NO2", "O3"]].mean().reindex(range(1, 13))
        fig = go.Figure()
        for col, name, colr in zip(["PM2_5", "PM10", "NO2"], ["PM2.5", "PM10", "NO₂"], HL):
            fig.add_trace(go.Scatter(x=MONTHS, y=mm[col], name=name, mode="lines+markers",
                                     line=dict(color=colr, width=2), marker=dict(size=6)))
        fig.add_trace(go.Scatter(x=MONTHS, y=mm["O3"], name="O₃", mode="lines+markers",
                                 line=dict(color=TXT2, width=2, dash="dot"), marker=dict(size=6)))
        fig.update_xaxes(showgrid=False)
        chart(style(fig, "Seasonal cycle of key pollutants", None, "Concentration (µg/m³)", 340))
        note("particulates and NO₂ peak in winter; ozone (dotted) peaks in the sunny pre-monsoon months.",
             "city-level differences (use the city filter).")

# =============================================================================== DATA QUALITY
with t_dq:
    comp = df_all[df_all.City.isin(cities)].copy()
    if src == "kaggle":
        cv = comp.groupby(["City", "Year"]).agg(pct=("AQI", lambda s: 100 * s.notna().mean())).reset_index()
    else:
        cv = comp.groupby(["City", "Year"]).size().rename("n").reset_index()
        cv["pct"] = 100 * cv.n / cv.Year.map(lambda y_: 366 if y_ % 4 == 0 else 365)
        cv.loc[cv.Year == 2015, "pct"] = 100 * cv.n / 245  # bulletins start 1 May 2015
    pv = cv.pivot(index="City", columns="Year", values="pct").reindex([c for c in ranked if c in set(cv.City)])
    l, r = st.columns([1.2, 1])
    with l:
        fig = go.Figure(go.Heatmap(z=pv.values.clip(0, 100), x=pv.columns.astype(str), y=pv.index, colorscale=SEQ,
                                   zmin=0, zmax=100, xgap=2, ygap=2, texttemplate="%{z:.0f}%", textfont=dict(size=10),
                                   hovertemplate="%{y} %{x}: %{z:.0f}% of days<extra></extra>",
                                   colorbar=dict(thickness=8, outlinewidth=0, ticksuffix="%",
                                                 tickfont=dict(color=MUTED, size=10))))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=False, side="top")
        chart(style(fig, "Data completeness: share of days with a valid AQI", None, None, 420, legend=False))
        note("where the evidence is thin (lighter = more missing days).", "changes in station count or location.")
    with r:
        cs = cross.sort_values("kaggle_avg")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=cs.City, x=cs.cpcb_avg, orientation="h", name="CPCB bulletin", marker_color=NEUTRAL))
        fig.add_trace(go.Bar(y=cs.City, x=cs.kaggle_avg, orientation="h", name="Kaggle", marker_color=ACCENT))
        fig.update_layout(barmode="group", bargap=0.25)
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False)
        chart(style(fig, "Cross-check: two sources, same days", "Average AQI on overlapping days", None, 420))
        note("the sources agree within roughly 10–40 points, except Ahmedabad.",
             "which source is correct: both derive from CPCB stations.")
    h2("Cleaning decisions applied", "Full log with row counts: docs/cleaning_log.md in the project repository.")
    st.dataframe(pd.DataFrame([
        ("C1", "Kept 10 focus cities", "Major metros with at least 3 years of data"),
        ("C2", "Standardised city names", "One entry per city (e.g. Bangalore → Bengaluru)"),
        ("C5", "AQI above 500 capped at 500 (504 rows)", "The CPCB AQI scale ends at 500"),
        ("C6", "Missing AQI left blank", "Averages use valid days only; nothing is invented"),
        ("F1", "Months with under 15 valid days excluded from trends and forecasts", "Avoid unrepresentative averages"),
        ("Q1", "Ahmedabad (Kaggle) flagged", "CO readings about 10× other cities inflate AQI"),
    ], columns=["ID", "Decision", "Reason"]), hide_index=True, width="stretch")

# =============================================================================== METHODOLOGY
with t_about:
    h2("How this analysis was built")
    steps = [("Collect", "Kaggle city_day (2015–2020, pollutants) and CPCB daily AQI bulletins (2015–2023)."),
             ("Load", "Raw files loaded unchanged into SQLite."),
             ("Clean", "Names standardised, AQI capped at 500, missing days kept blank; every decision logged."),
             ("Model", "Star schema with fact, date, city and AQI-category tables; 22 SQL queries."),
             ("Verify", "Key totals re-computed in Excel; 8 automated data-quality tests."),
             ("Forecast", "Moving average, seasonal naive, Holt-Winters and SARIMA compared on a 6-month hold-out."),
             ("Present", "This dashboard and a one-page City Air Report Card.")]
    st.markdown("<div class='steps'>" + "".join(
        f"<div class='step'><div class='n'>STEP {i:02d}</div><b>{t}</b>{d}</div>" for i, (t, d) in enumerate(steps, 1))
        + "</div>", unsafe_allow_html=True)
    l, r = st.columns(2)
    with l:
        h2("CPCB AQI categories")
        st.dataframe(pd.DataFrame({
            "Category": CAT_ORDER, "AQI": CAT_RANGE,
            "Health impact": ["Minimal impact", "Minor breathing discomfort to sensitive people",
                              "Discomfort for people with lung or heart disease, children and older adults",
                              "Breathing discomfort to most people on prolonged exposure",
                              "Respiratory illness on prolonged exposure",
                              "Affects healthy people; serious impact on those with existing disease"]}),
            hide_index=True, width="stretch")
        st.caption("In this analysis, “poor or worse” means AQI above 200.")
    with r:
        h2("Limitations")
        st.markdown("- Monitoring coverage is uneven across cities and changed over time.\n"
                    "- Missing days are excluded, not filled (see Data quality).\n"
                    "- A city average is not the same as personal exposure.\n"
                    "- Kaggle Ahmedabad AQI is inflated by faulty CO readings and is flagged.\n"
                    "- Patterns are associations, not causes: weather, festivals and policy overlap.\n"
                    "- Forecasts assume past seasonal patterns continue.")

st.markdown("<div class='foot'>Sources: Kaggle “Air Quality Data in India” (CPCB stations, 2015–2020); CPCB National "
            "AQI daily bulletins 2015–2023 via urbanemissions.info. Built with SQLite, pandas, statsmodels, Plotly and "
            "Streamlit.</div>", unsafe_allow_html=True)
