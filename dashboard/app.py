"""India Urban Air Quality Dashboard (Mac-friendly alternative to Power BI).

Run from the project root:
    source .venv/bin/activate
    streamlit run dashboard/app.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FC = ROOT / "outputs" / "forecast"
QR = ROOT / "outputs" / "query_results"

st.set_page_config(page_title="India Air Quality Intelligence", page_icon="🌫️", layout="wide",
                   initial_sidebar_state="auto")

# --------------------------------------------------------------------------- style
CAT_ORDER = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]
CAT_COL = {"Good": "#55A84F", "Satisfactory": "#A3C853", "Moderate": "#E8D63A",
           "Poor": "#F29C33", "Very Poor": "#E93F33", "Severe": "#AF2D24"}
SEASONS = ["Winter", "Summer", "Monsoon", "Post-monsoon"]
SEASON_COL = {"Winter": "#5B8DEF", "Summer": "#F2B33D", "Monsoon": "#38B2AC", "Post-monsoon": "#C2410C"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CITY_PALETTE = ["#60A5FA", "#F472B6", "#34D399", "#FBBF24", "#A78BFA",
                "#F87171", "#22D3EE", "#FB923C", "#A3E635", "#E879F9"]
THEMES = {
    "dark": dict(BG="#0B1220", PANEL="#121A2B", GRID="#22304A", MUTED="#8A97B1", TXT="#E6EAF2", TXT2="#C9D3E6",
                 CHIP="#0E1626", INS="#15213A", HERO1="#13203A", HERO2="#1B2B4B", HERO3="#3A1F2B", LAND="#18233A",
                 LINE="#3A4A6B", GLOW="#1A2A4A55", WARN_BG="#2A1E10", WARN_BD="#6B4A16", WARN_TX="#F6D7A7",
                 SHADOW="rgba(0,0,0,.28)"),
    "light": dict(BG="#F4F6FB", PANEL="#FFFFFF", GRID="#E2E8F0", MUTED="#64748B", TXT="#0F172A", TXT2="#334155",
                  CHIP="#F1F5F9", INS="#F7F9FD", HERO1="#FFFFFF", HERO2="#EEF3FC", HERO3="#FDE9D8", LAND="#E8EEF6",
                  LINE="#CBD5E1", GLOW="#DCE7FB88", WARN_BG="#FFF4E5", WARN_BD="#F5C98B", WARN_TX="#7A4A0E",
                  SHADOW="rgba(15,23,42,.08)"),
}
try:
    _mode = "light" if (st.context.theme.type == "light") else "dark"
except Exception:  # noqa: BLE001  (older Streamlit / bare mode)
    _mode = "dark"
globals().update(THEMES[_mode])

st.markdown(f"""
<style>
  .block-container {{padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1500px;}}
  header[data-testid="stHeader"] {{background: {BG}cc; backdrop-filter: blur(8px);}}
  .hero {{background: linear-gradient(120deg, {HERO1} 0%, {HERO2} 55%, {HERO3} 100%);
          border: 1px solid {GRID}; border-radius: 16px; padding: 22px 28px; margin-bottom: 18px;}}
  .hero h1 {{color: {TXT}; font-size: 1.85rem; margin: 0; letter-spacing: -0.02em;}}
  .hero p  {{color: {MUTED}; margin: 6px 0 0 0; font-size: 0.95rem;}}
  .pill {{display:inline-block; padding:3px 10px; border-radius:999px; font-size:0.75rem;
          background:{CHIP}; border:1px solid {GRID}; color:{TXT2}; margin-right:6px; margin-top:10px;}}
  .kpi {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 14px; padding: 16px 18px;
         height: 118px; position: relative; overflow: hidden;}}
  .kpi::before {{content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background: var(--accent);}}
  .kpi .label {{color: {MUTED}; font-size: 0.74rem; text-transform: uppercase; letter-spacing: .08em;}}
  .kpi .value {{font-size: 1.85rem; font-weight: 700; margin-top: 4px; line-height: 1.1;}}
  .kpi .sub   {{color: {MUTED}; font-size: 0.8rem; margin-top: 4px;}}
  .note {{color: {MUTED}; font-size: 0.8rem; border-left: 2px solid {GRID}; padding: 2px 0 2px 10px;
          margin: -6px 0 18px 0;}}
  .note b {{color: {TXT2}; font-weight: 600;}}
  .section {{font-size: 1.05rem; font-weight: 600; margin: 10px 0 2px 0;}}
  .warn {{background:{WARN_BG}; border:1px solid {WARN_BD}; color:{WARN_TX}; border-radius:10px;
          padding:10px 14px; font-size:0.85rem; margin-bottom:14px;}}
  div[data-testid="stTabs"] button p {{font-size: 0.95rem;}}
  section[data-testid="stSidebar"] {{border-right: 1px solid {GRID};}}
</style>
""", unsafe_allow_html=True)

st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
  html, body, [class*="css"], .stMarkdown, button, input {{font-family: 'Inter', -apple-system, sans-serif !important;}}
  footer, [data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{display: none !important;}}
  .stApp {{background: radial-gradient(1200px 600px at 85% -10%, {GLOW} 0%, transparent 60%), {BG};}}
  /* navigation tabs as pills */
  div[data-testid="stTabs"] [role="tablist"] {{gap: 6px; border-bottom: none; background: {CHIP};
       padding: 6px; border-radius: 12px; border: 1px solid {GRID};}}
  div[data-testid="stTabs"] [role="tab"] {{border-radius: 8px; padding: 6px 14px; height: auto;}}
  div[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{background: linear-gradient(135deg,#F29C33,#E0702A);}}
  div[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{color: #0B1220 !important; font-weight: 700;}}
  div[data-testid="stTabs"] [data-baseweb="tab-highlight"], div[data-testid="stTabs"] [data-baseweb="tab-border"] {{display:none;}}
  /* chart panels */
  div[data-testid="stPlotlyChart"] {{background: {PANEL}; border: 1px solid {GRID}; border-radius: 14px;
       padding: 6px 8px 2px 8px; box-shadow: 0 8px 24px {SHADOW};}}
  .kpi {{box-shadow: 0 8px 24px {SHADOW}; transition: transform .15s ease, border-color .15s ease; height: 132px;}}
  .kpi:hover {{transform: translateY(-2px); border-color: {LINE};}}
  .kpi .delta {{font-size: .78rem; font-weight: 600; margin-left: 6px;}}
  .kpi svg {{position: absolute; right: 12px; bottom: 12px; opacity: .9;}}
  .kpi .sub {{max-width: calc(100% - 92px); line-height: 1.3;}}
  .hero {{box-shadow: 0 12px 32px {SHADOW}; position: relative;}}
  .hero .stamp {{position: absolute; right: 24px; top: 20px; color: {MUTED}; font-size: .75rem; text-align: right;}}
  .hero .stamp b {{color: {TXT}; font-size: 1.1rem; display: block;}}
  .insights {{display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 6px 0 18px 0;}}
  .insight {{background: linear-gradient(160deg, {INS}, {PANEL}); border: 1px solid {GRID}; border-radius: 14px;
       padding: 14px 16px; font-size: .86rem; color: {TXT2}; line-height: 1.45;}}
  .insight .ic {{font-size: 1.2rem;}} .insight b {{color: {TXT};}}
  .insight .tag {{color: #F29C33; font-size: .68rem; text-transform: uppercase; letter-spacing: .1em; font-weight: 700;}}
  .profile {{display:flex; gap: 22px; align-items:center; background: linear-gradient(120deg,{HERO1},#121A2B);
       border:1px solid {GRID}; border-radius: 16px; padding: 18px 22px; margin-bottom: 14px;}}
  .profile .grade {{width: 74px; height: 74px; border-radius: 16px; display:flex; align-items:center;
       justify-content:center; font-size: 2.3rem; font-weight: 800; color: #0B1220;}}
  .profile h2 {{margin: 0; font-size: 1.6rem;}} .profile .meta {{color: {MUTED}; font-size: .85rem;}}
  .profile .stats {{margin-left: auto; display:flex; gap: 28px;}}
  .profile .stat .v {{font-size: 1.4rem; font-weight: 700;}} .profile .stat .l {{color:{MUTED}; font-size:.72rem;
       text-transform: uppercase; letter-spacing: .08em;}}
  .brand {{display:flex; align-items:center; gap:10px; margin-bottom: 6px;}}
  .brand .logo {{width:36px; height:36px; border-radius:10px; background: linear-gradient(135deg,#F29C33,#E93F33);
       display:flex; align-items:center; justify-content:center; font-weight:800; color:#0B1220;}}
  .brand .t {{font-weight:700; line-height:1.1;}} .brand .s {{color:{MUTED}; font-size:.72rem;}}
  .note {{margin: 2px 0 20px 0;}}
  .kpi-grid {{display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 16px;}}
  .scale {{display: flex; margin-top: 14px; border-radius: 8px; overflow: hidden; max-width: 640px;
       font-size: .68rem; font-weight: 700; color: #0B1220; text-align: center;}}
  .scale div {{flex: 1; padding: 5px 2px; line-height: 1.15;}} .scale small {{display:block; font-weight:500; opacity:.8;}}
  div[data-testid="stTabs"] [role="tablist"] {{flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none;}}
  div[data-testid="stTabs"] [role="tab"] {{padding: 6px 11px; white-space: nowrap;}}
  div[data-testid="stTabs"] [role="tab"] p {{font-size: .9rem !important;}}
  .vs table, .vs tr, .vs td {{border: none !important; background: transparent !important;}}
  .vs td {{border-bottom: 1px solid {GRID} !important; padding: 7px 0 !important;}}
  .vs {{display:grid; grid-template-columns: 1fr auto 1fr; gap: 14px; align-items: stretch; margin-bottom: 14px;}}
  .vs .side {{background:{PANEL}; border:1px solid {GRID}; border-radius:14px; padding:16px 18px; box-shadow:0 8px 24px {SHADOW};}}
  .vs .side h3 {{margin:0 0 8px 0; font-size:1.25rem;}} .vs .mid {{display:flex; align-items:center; font-weight:800;
       font-size:1.3rem; color:{MUTED};}}
  .vs table {{width:100%; font-size:.86rem; border-collapse:collapse;}} .vs td {{padding:4px 0; border-bottom:1px solid {GRID};}}
  .vs td:last-child {{text-align:right; font-weight:700;}}
  .steps {{display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:12px; margin: 6px 0 18px 0;}}
  .step {{background:{PANEL}; border:1px solid {GRID}; border-radius:14px; padding:14px; font-size:.84rem; color:{TXT2};}}
  .step .n {{width:26px; height:26px; border-radius:8px; background:linear-gradient(135deg,#F29C33,#E0702A);
       color:#0B1220; font-weight:800; display:flex; align-items:center; justify-content:center; margin-bottom:8px;}}
  .step b {{color:{TXT}; display:block; margin-bottom:2px;}}
  /* ---------- responsive: tablet ---------- */
  @media (max-width: 1100px) {{
    .insights {{grid-template-columns: repeat(2, 1fr);}}
    .profile {{flex-wrap: wrap;}} .profile .stats {{margin-left: 0; flex-wrap: wrap; gap: 18px;}}
  }}
  /* ---------- responsive: phone ---------- */
  @media (max-width: 640px) {{
    .block-container {{padding: 0.6rem 0.7rem 2rem 0.7rem !important;}}
    .hero {{padding: 16px 16px; border-radius: 12px;}}
    .hero h1 {{font-size: 1.25rem; line-height: 1.25;}}
    .hero p {{font-size: .82rem;}}
    .hero .stamp {{position: static; text-align: left; margin-bottom: 8px;}}
    .pill {{font-size: .68rem; margin-top: 6px;}}
    .insights {{grid-template-columns: 1fr; gap: 8px;}}
    .kpi-grid {{grid-template-columns: 1fr 1fr; gap: 10px;}}
    .kpi-grid .kpi:last-child:nth-child(odd) {{grid-column: span 2;}}
    .kpi {{height: auto; min-height: 96px; padding: 12px 12px 12px 16px;}}
    .kpi .value {{font-size: 1.25rem;}} .kpi .label {{font-size: .64rem;}}
    .kpi .sub {{max-width: 100%; font-size: .72rem;}} .kpi svg {{display: none;}}
    .kpi .delta {{display: block; margin: 2px 0 0 0;}}
    .scale {{font-size: .58rem;}} .scale small {{display: none;}}
    .vs {{grid-template-columns: 1fr;}} .vs .mid {{justify-content: center;}}
    div[data-testid="stTabs"] [role="tablist"] {{flex-wrap: nowrap;}}
    .profile {{padding: 14px; gap: 14px;}}
    .profile .grade {{width: 56px; height: 56px; font-size: 1.7rem;}}
    .profile h2 {{font-size: 1.3rem;}}
    .profile .stats {{width: 100%; display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;}}
    .profile .stat .v {{font-size: 1.1rem;}}
    div[data-testid="stTabs"] [role="tablist"] {{overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none;}}
    div[data-testid="stTabs"] [role="tab"] {{padding: 5px 10px; white-space: nowrap;}}
    div[data-testid="stPlotlyChart"] {{padding: 2px; border-radius: 10px;}}
    .note {{font-size: .74rem;}}
  }}
</style>
""", unsafe_allow_html=True)


def style(fig: go.Figure, title: str, x: str | None = None, y: str | None = None, h: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=TXT), x=0, xanchor="left", y=0.985, yanchor="top"),
        paper_bgcolor=PANEL, plot_bgcolor=PANEL, height=h,
        font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", color=TXT2, size=12),
        margin=dict(l=8, r=8, t=84, b=8), autosize=True,
        title_automargin=True,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=11), title=None, orientation="h",
                    yanchor="bottom", y=1.01, xanchor="left", x=0),
        dragmode=False,
        hoverlabel=dict(bgcolor=CHIP, bordercolor=GRID, font_color=TXT),
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, title_text=x)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, title_text=y)
    return fig


def note(shows: str, not_shows: str) -> None:
    st.markdown(f"<div class='note'><b>Shows:</b> {shows} &nbsp;·&nbsp; <b>Does not show:</b> {not_shows}</div>",
                unsafe_allow_html=True)


def sparkline(vals, color="#60A5FA", w=84, h=30) -> str:
    v = [x for x in vals if pd.notna(x)]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(v) - 1):.1f},{h - 3 - (x - lo) / rng * (h - 6):.1f}" for i, x in enumerate(v))
    area = f"0,{h} {pts} {w},{h}"
    return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'><polygon points='{area}' fill='{color}' "
            f"opacity='.12'/><polyline points='{pts}' fill='none' stroke='{color}' stroke-width='1.8' "
            f"stroke-linejoin='round'/></svg>")


def kpi(col, label: str, value: str, sub: str, accent: str = "#F29C33", delta: float | None = None,
        delta_suffix: str = "", spark=None) -> None:
    d = ""
    if delta is not None and pd.notna(delta):
        good = delta < 0  # for air quality, lower is better
        d = (f"<span class='delta' style='color:{'#34D399' if good else '#F87171'}'>"
             f"{'▼' if delta < 0 else '▲'} {abs(delta):.1f}{delta_suffix}</span>")
    sp = sparkline(spark, accent) if spark is not None else ""
    if isinstance(col, list):
        col.append(f"<div class='kpi' style='--accent:{accent}'><div class='label'>{label}</div>"
                   f"<div class='value'>{value}{d}</div><div class='sub'>{sub}</div>{sp}</div>")
        return
    col.markdown(f"<div class='kpi' style='--accent:{accent}'><div class='label'>{label}</div>"
                 f"<div class='value'>{value}{d}</div><div class='sub'>{sub}</div>{sp}</div>",
                 unsafe_allow_html=True)


def pct(v: float) -> str:
    return f"{v:.1f}%" if v < 10 else f"{v:.0f}%"


def kpi_row(n: int) -> list:
    return [[] for _ in range(n)]


def render_kpis(cols: list) -> None:
    st.markdown("<div class='kpi-grid'>" + "".join(h for c in cols for h in c) + "</div>", unsafe_allow_html=True)


def category(aqi: float) -> str:
    if pd.isna(aqi):
        return "n/a"
    for c, hi in zip(CAT_ORDER, [50, 100, 200, 300, 400, 10_000]):
        if aqi <= hi:
            return c
    return "Severe"


def chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "scrollZoom": False,
                                                  "displayModeBar": False, "responsive": True})


# --------------------------------------------------------------------------- data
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
    return k, e, city, fc, met, hold, fest


kag, ext, dim_city, fc, metrics, hold, fest = load()

# --------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("<div class='brand'><div class='logo'>AQ</div><div><div class='t'>Air Quality Intelligence</div>"
                "<div class='s'>India · 10 cities · CPCB</div></div></div>", unsafe_allow_html=True)
    st.caption(f"{'☀️ Light' if _mode == 'light' else '🌙 Dark'} theme · follows your device. "
               "Switch: ⋮ menu (top-right) → Settings → Theme")
    st.markdown("#### Filters")
    source = st.radio("Data source", ["CPCB bulletins 2015–2023", "Kaggle city_day 2015–2020"],
                      help="CPCB: official daily AQI bulletins (newer, AQI only). "
                           "Kaggle: approved project dataset with pollutant detail (PM2.5, NO2…).")
    src = "cpcb" if source.startswith("CPCB") else "kaggle"
    df_all = ext if src == "cpcb" else kag
    cities_all = sorted(df_all.City.unique())
    cities = st.multiselect("Cities", cities_all, default=cities_all,
                            placeholder="All cities") or cities_all
    years_all = sorted(df_all.Year.unique())
    yr = st.select_slider("Years", options=years_all, value=(years_all[0], years_all[-1]))
    mr = st.select_slider("Months", options=MONTHS, value=("Jan", "Dec"))
    months = MONTHS[MONTHS.index(mr[0]): MONTHS.index(mr[1]) + 1]
    seasons = st.pills("Seasons", SEASONS, default=SEASONS, selection_mode="multi") or SEASONS
    st.markdown("---")
    st.caption("**Poor or worse** = AQI > 200 (CPCB). AQI capped at 500 (CPCB scale). "
               "Missing days are excluded, not filled.")
    st.caption("Correlation ≠ causation. City averages ≠ personal exposure.")

city_color = {c: CITY_PALETTE[i % len(CITY_PALETTE)] for i, c in enumerate(sorted(set(kag.City) | set(ext.City)))}
m_idx = [MONTHS.index(m) + 1 for m in months]
df = df_all[df_all.City.isin(cities) & df_all.Year.between(*yr) & df_all.Month.isin(m_idx)
            & df_all.Season.isin(seasons)].copy()
dv = df.dropna(subset=["AQI"])

if dv.empty:
    st.warning("No data for the current filters.")
    st.stop()

st.sidebar.download_button("⬇️ Download filtered data (CSV)", df.to_csv(index=False).encode(),
                           file_name=f"aqi_{src}_{yr[0]}_{yr[1]}.csv", mime="text/csv", width="stretch")

# --------------------------------------------------------------------------- header
period = f"{dv.Date.min():%b %Y} – {dv.Date.max():%b %Y}"
st.markdown(f"""
<div class='hero'>
  <div class='stamp'>Latest data<b>{dv.Date.max():%d %b %Y}</b></div>
  <h1>Which Indian cities breathe the worst air, and when?</h1>
  <p>Daily Air Quality Index across {dv.City.nunique()} major Indian cities · {period}</p>
  <span class='pill'>Source: {source}</span><span class='pill'>{len(dv):,} city-days analysed</span>
  <span class='pill'>CPCB AQI categories</span><span class='pill'>SQLite → Python → Streamlit</span>
  <div class='scale'>""" + "".join(f"<div style='background:{CAT_COL[c]}'>{c}<small>{r}</small></div>" for c, r in zip(
    CAT_ORDER, ["0–50", "51–100", "101–200", "201–300", "301–400", "401–500"])) + """</div>
</div>""", unsafe_allow_html=True)

(t_over, t_city, t_cmp, t_season, t_health, t_fc, t_events, t_pol, t_dq, t_about) = st.tabs(
    ["📊 Overview", "🏙️ City Profile", "⚖️ Compare", "📅 Seasons", "🫁 Health Days", "🔮 Forecast",
     "🪔 Diwali & Lockdown", "🧪 Pollutants", "✅ Data Quality", "ℹ️ About"])

# summary per city (used in several tabs)
summ = (dv.groupby("City").agg(avg_aqi=("AQI", "mean"), days=("AQI", "size"),
                               poor=("AQI", lambda s: (s > 200).sum()))
        .assign(pct_poor=lambda d: 100 * d.poor / d.days).reset_index()
        .sort_values("avg_aqi", ascending=False))
summ["category"] = summ.avg_aqi.apply(category)

# =========================================================================== 1 overview
with t_over:
    if src == "kaggle" and "Ahmedabad" in cities:
        st.markdown("<div class='warn'>⚠️ <b>Ahmedabad (Kaggle source)</b>: AQI is inflated by implausibly high CO "
                    "readings (avg 22 mg/m³, ~10× other cities). Official CPCB bulletins give ~143 vs ~360 here. "
                    "Treat Ahmedabad Kaggle figures with caution — switch source to CPCB to compare.</div>",
                    unsafe_allow_html=True)
    worst, best = summ.iloc[0], summ.iloc[-1]
    yrs = dv.groupby("Year").AQI.agg(["mean", "size", lambda s: 100 * (s > 200).mean()])
    yrs.columns = ["mean", "n", "pct_poor"]
    yrs = yrs[yrs.n >= 0.5 * yrs.n.max()]  # ignore partial years for deltas
    d_aqi = yrs["mean"].iloc[-1] - yrs["mean"].iloc[-2] if len(yrs) > 1 else None
    d_poor = yrs.pct_poor.iloc[-1] - yrs.pct_poor.iloc[-2] if len(yrs) > 1 else None
    vs = f" · vs {yrs.index[-2]}→{yrs.index[-1]}" if len(yrs) > 1 else ""
    monthly = dv.set_index("Date").AQI.resample("MS").mean().tail(36)
    poor_m = dv.set_index("Date").AQI.resample("MS").apply(lambda s: (s > 200).mean()).tail(36)
    c = kpi_row(5)
    kpi(c[0], "Average AQI", f"{dv.AQI.mean():.0f}", category(dv.AQI.mean()) + vs,
        CAT_COL.get(category(dv.AQI.mean())), d_aqi, spark=monthly)
    kpi(c[1], "Most polluted city", worst.City, f"avg AQI {worst.avg_aqi:.0f} · {worst.category}", "#E93F33",
        spark=dv[dv.City == worst.City].set_index("Date").AQI.resample("MS").mean().tail(36))
    kpi(c[2], "Cleanest city", best.City, f"avg AQI {best.avg_aqi:.0f} · {best.category}", "#55A84F",
        spark=dv[dv.City == best.City].set_index("Date").AQI.resample("MS").mean().tail(36))
    kpi(c[3], "Poor-or-worse days", f"{100 * (dv.AQI > 200).mean():.1f}%",
        f"{(dv.AQI > 200).sum():,} of {len(dv):,} city-days", "#F29C33", d_poor, " pts", spark=poor_m)
    cov = 100 * df.AQI.notna().mean() if src == "kaggle" else 100 * len(dv) / (
        dv.groupby("City").Date.agg(lambda s: (s.max() - s.min()).days + 1).sum())
    kpi(c[4], "Data coverage", f"{cov:.0f}%", "valid AQI days / calendar days", "#60A5FA")
    render_kpis(c)

    # ---- smart narrative: auto-generated insights from the current selection
    mon_avg = dv.groupby("Month").AQI.mean()
    wmon, bmon = MONTHS[int(mon_avg.idxmax()) - 1], MONTHS[int(mon_avg.idxmin()) - 1]
    cy = dv.groupby(["City", "Year"]).AQI.agg(["mean", "size"]).reset_index()
    cy = cy[cy["size"] >= 150]
    chg = []
    for cty, g in cy.groupby("City"):
        if len(g) >= 2:
            a, b = g.iloc[0], g.iloc[-1]
            chg.append((cty, 100 * (b["mean"] - a["mean"]) / a["mean"], int(a.Year), int(b.Year)))
    chg.sort(key=lambda t: t[1])
    sea = dv.groupby("Season").AQI.mean()
    ratio = sea.get("Winter", np.nan) / sea.get("Monsoon", np.nan)
    cards = [("🔥", "Worst city", f"<b>{worst.City}</b> averages AQI <b>{worst.avg_aqi:.0f}</b>; "
                                 f"<b>{worst.pct_poor:.0f}%</b> of its days are poor or worse."),
             ("📅", "Peak season", f"<b>{wmon}</b> is the worst month and <b>{bmon}</b> the cleanest"
                                  + (f"; winter air is <b>{ratio:.1f}×</b> worse than monsoon." if pd.notna(ratio) else "."))]
    if chg:
        b0, w0 = chg[0], chg[-1]
        cards.append(("📉", "Most improved", f"<b>{b0[0]}</b> changed <b>{b0[1]:+.0f}%</b> ({b0[2]}→{b0[3]})."))
        cards.append(("⚠️", "Watch list", f"<b>{w0[0]}</b> changed <b>{w0[1]:+.0f}%</b> ({w0[2]}→{w0[3]})"
                                         + (" and is getting worse." if w0[1] > 0 else ", the least improvement.")))
    st.markdown("<div class='insights'>" + "".join(
        f"<div class='insight'><span class='ic'>{i}</span> <span class='tag'>{t}</span><br>{txt}</div>"
        for i, t, txt in cards) + "</div>", unsafe_allow_html=True)

    l, r = st.columns([1.35, 1])
    with l:
        fig = go.Figure(go.Bar(x=summ.avg_aqi, y=summ.City, orientation="h",
                               marker_color=[CAT_COL[c] for c in summ.category],
                               text=summ.avg_aqi.round(0).astype(int), textposition="outside", cliponaxis=False,
                               customdata=np.stack([summ.category, summ.pct_poor], axis=1),
                               hovertemplate="<b>%{y}</b><br>Avg AQI %{x:.0f} (%{customdata[0]})"
                                             "<br>Poor+ days %{customdata[1]:.1f}%<extra></extra>"))
        for v, lab in [(100, "Satisfactory"), (200, "Poor threshold")]:
            fig.add_vline(x=v, line_dash="dot", line_color=MUTED, annotation_text=lab,
                          annotation_font_color=MUTED, annotation_position="top")
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, summ.avg_aqi.max() * 1.12])
        chart(style(fig, "Average AQI by city (bar colour = CPCB category)", "Average AQI", None, 420))
        note("mean daily AQI over the selected period, ranked.",
             "day-to-day spread or how many days were missing for each city.")
    with r:
        mp = summ.merge(dim_city, on="City")
        fig = px.scatter_geo(mp, lat="Lat", lon="Lon", size="avg_aqi", color="category",
                             color_discrete_map=CAT_COL, hover_name="City", size_max=30,
                             category_orders={"category": CAT_ORDER},
                             hover_data={"avg_aqi": ":.0f", "pct_poor": ":.1f", "Lat": False, "Lon": False})
        fig.update_traces(mode="markers+text", text=mp.City.str.slice(0, 3).str.upper(),
                          textposition="top center", textfont=dict(color=TXT2, size=10),
                          marker=dict(line=dict(color=PANEL, width=1)))
        fig.update_geos(projection_type="mercator", lataxis_range=[6, 36], lonaxis_range=[66, 98],
                        showcountries=True, countrycolor=LINE, showland=True, landcolor=LAND,
                        showocean=True, oceancolor=BG, bgcolor=PANEL, showframe=False, showcoastlines=False)
        chart(style(fig, "Where the air is worst", h=420))
        note("city location; bubble size = average AQI.", "pollution between cities or rural areas.")

    cat = (dv.groupby(["City", "AQI_Bucket"]).size().rename("days").reset_index())
    cat["pct"] = 100 * cat.days / cat.groupby("City").days.transform("sum")
    fig = px.bar(cat, x="pct", y="City", color="AQI_Bucket", orientation="h", color_discrete_map=CAT_COL,
                 category_orders={"AQI_Bucket": CAT_ORDER, "City": summ.City.tolist()},
                 hover_data={"days": True, "pct": ":.1f"})
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=1.08, x=0))
    chart(style(fig, "Share of days in each AQI category", "% of valid days", None, 400))
    note("the mix of good-to-severe days per city.", "when in the year those days fall (see Seasonal Trends).")

    if cy.Year.nunique() > 1:
        cy["rank"] = cy.groupby("Year")["mean"].rank(ascending=False, method="first")
        fig = go.Figure()
        for cty, g in cy.groupby("City"):
            fig.add_trace(go.Scatter(x=g.Year, y=g["rank"], mode="lines+markers+text", name=cty,
                                     line=dict(color=city_color[cty], width=3, shape="spline"),
                                     marker=dict(size=22, color=city_color[cty], line=dict(color=PANEL, width=2)),
                                     text=g["rank"].astype(int), textfont=dict(color="#0B1220", size=11),
                                     customdata=g["mean"],
                                     hovertemplate=f"<b>{cty}</b> %{{x}}: rank %{{y}} (AQI %{{customdata:.0f}})<extra></extra>"))
            last = g.iloc[-1]
            fig.add_annotation(x=last.Year, y=last["rank"], text=f"  {cty}", showarrow=False, xanchor="left",
                               font=dict(color=city_color[cty], size=12))
        fig.update_yaxes(autorange="reversed", dtick=1, showgrid=False)
        fig.update_xaxes(dtick=1, showgrid=False, range=[cy.Year.min() - 0.3, cy.Year.max() + 0.9])
        fig.update_layout(showlegend=False)
        chart(style(fig, "Pollution ranking by year (1 = most polluted)", "Year", "Rank", 440))
        note("how cities moved up or down the pollution league table (years with ≥150 valid days).",
             "the size of the gap between ranks.")

# =========================================================================== City profile (drill-through)
with t_city:
    clist = summ.City.tolist()
    pc = st.selectbox("Choose a city", sorted(clist), index=sorted(clist).index("Delhi") if "Delhi" in clist else 0)
    g = dv[dv.City == pc]
    row = summ[summ.City == pc].iloc[0]
    rank = clist.index(pc) + 1
    gr = next((L, col) for L, hi, col in [("A", 50, "#55A84F"), ("B", 100, "#A3C853"), ("C", 150, "#E8D63A"),
                                          ("D", 200, "#F2B33D"), ("E", 300, "#F29C33"), ("F", 999, "#E93F33")]
              if row.avg_aqi <= hi)
    mavg = g.groupby("Month").AQI.mean()
    info = dim_city[dim_city.City == pc].iloc[0]
    st.markdown(f"""
    <div class='profile'>
      <div class='grade' style='background:{gr[1]}'>{gr[0]}</div>
      <div><h2>{pc}</h2><div class='meta'>{info.State} · {info.Region} India · {len(g):,} days with data</div></div>
      <div class='stats'>
        <div class='stat'><div class='v'>{row.avg_aqi:.0f}</div><div class='l'>Avg AQI</div></div>
        <div class='stat'><div class='v'>#{rank}<span style='font-size:.9rem;color:{MUTED}'> / {len(clist)}</span></div><div class='l'>Most polluted</div></div>
        <div class='stat'><div class='v'>{row.pct_poor:.0f}%</div><div class='l'>Poor+ days</div></div>
        <div class='stat'><div class='v'>{MONTHS[int(mavg.idxmax()) - 1]}</div><div class='l'>Worst month</div></div>
        <div class='stat'><div class='v'>{MONTHS[int(mavg.idxmin()) - 1]}</div><div class='l'>Cleanest month</div></div>
      </div>
    </div>""", unsafe_allow_html=True)

    a, b, c3 = st.columns([1, 1.1, 1.2])
    with a:
        ly = g.Year.max()
        val = g[g.Year == ly].AQI.mean()
        prev = g[g.Year == ly - 1].AQI.mean()
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta", value=val,
            delta=dict(reference=prev, increasing=dict(color="#F87171"), decreasing=dict(color="#34D399"))
            if pd.notna(prev) else None,
            number=dict(font=dict(size=46)),
            gauge=dict(axis=dict(range=[0, 500], tickcolor=MUTED), bar=dict(color=TXT, thickness=0.22),
                       bgcolor=PANEL, borderwidth=0,
                       steps=[dict(range=[lo, hi], color=CAT_COL[cname]) for cname, lo, hi in
                              [("Good", 0, 50), ("Satisfactory", 50, 100), ("Moderate", 100, 200),
                               ("Poor", 200, 300), ("Very Poor", 300, 400), ("Severe", 400, 500)]])))
        fig = style(fig, f"Average AQI in {ly} (vs {ly - 1})", h=330)
        fig.update_layout(margin=dict(l=34, r=34, t=60, b=10))
        chart(fig)
        note(f"{ly} average on the CPCB scale.", "daily extremes within the year.")
    with b:
        fig = go.Figure(go.Barpolar(r=mavg.reindex(range(1, 13)).values, theta=MONTHS,
                                    marker_color=[CAT_COL.get(category(v), "#444") for v in mavg.reindex(range(1, 13))],
                                    marker_line_color=PANEL, marker_line_width=2,
                                    hovertemplate="%{theta}: AQI %{r:.0f}<extra></extra>"))
        fig.update_layout(polar=dict(bgcolor=PANEL, radialaxis=dict(gridcolor=GRID, showticklabels=False),
                                     angularaxis=dict(gridcolor=GRID, direction="clockwise", rotation=90)))
        fig = style(fig, "Seasonal wheel: average AQI by month", h=330)
        fig.update_layout(margin=dict(l=40, r=40, t=64, b=28))
        chart(fig)
        note("the yearly pollution cycle at a glance.", "variation between years.")
    with c3:
        hist = g.assign(b=g.AQI_Bucket)
        fig = px.histogram(hist, x="AQI", color="b", nbins=50, color_discrete_map=CAT_COL,
                           category_orders={"b": CAT_ORDER})
        fig.update_layout(bargap=0.05, legend=dict(orientation="h", y=1.12, x=0))
        chart(style(fig, "Distribution of daily AQI", "Daily AQI", "Days", 330))
        note("how often each AQI level occurs.", "when those days happen.")

    yy = g.groupby("Year").AQI.agg(["mean", "size", lambda s: 100 * (s > 200).mean()]).reset_index()
    yy.columns = ["Year", "mean", "n", "pct"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=yy.Year, y=yy["mean"], name="Average AQI",
                         marker_color=[CAT_COL.get(category(v)) for v in yy["mean"]],
                         text=yy["mean"].round(0).astype(int), textposition="outside", cliponaxis=False))
    fig.add_trace(go.Scatter(x=yy.Year, y=yy.pct, name="% poor+ days", yaxis="y2", mode="lines+markers",
                             line=dict(color=TXT, width=2.5)))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, title="% poor+ days",
                                  range=[0, max(100, yy.pct.max() * 1.1)]),
                      legend=dict(orientation="h", y=1.12, x=0))
    fig.update_xaxes(dtick=1)
    chart(style(fig, f"{pc}: yearly average AQI and share of unhealthy days", "Year", "Average AQI", 360))
    note("whether the city is getting cleaner.", "partial years are marked by fewer days. Check Data Quality.")

# =========================================================================== Compare two cities
with t_cmp:
    opts = sorted(summ.City)
    a1, a2 = st.columns(2)
    ca = a1.selectbox("City A", opts, index=opts.index("Delhi") if "Delhi" in opts else 0, key="ca")
    cb = a2.selectbox("City B", opts, index=opts.index("Bengaluru") if "Bengaluru" in opts else min(1, len(opts) - 1),
                      key="cb")
    def stats(cty):
        g = dv[dv.City == cty]
        m = g.groupby("Month").AQI.mean()
        return dict(avg=g.AQI.mean(), poor=100 * (g.AQI > 200).mean(), worst=MONTHS[int(m.idxmax()) - 1],
                    best=MONTHS[int(m.idxmin()) - 1], peak=g.AQI.max(), days=len(g),
                    rank=summ.City.tolist().index(cty) + 1)
    A, B = stats(ca), stats(cb)
    def side(name, d, col):
        rows = [("Average AQI", f"{d['avg']:.0f} · {category(d['avg'])}"), ("Poor-or-worse days", pct(d["poor"])),
                ("Pollution rank", f"#{d['rank']} of {len(summ)}"), ("Worst month", d["worst"]),
                ("Cleanest month", d["best"]), ("Highest daily AQI", f"{d['peak']:.0f}"), ("Days with data", f"{d['days']:,}")]
        return (f"<div class='side' style='border-top:4px solid {col}'><h3>{name}</h3><table>"
                + "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows) + "</table></div>")
    ratio = A["avg"] / B["avg"] if B["avg"] else np.nan
    st.markdown(f"<div class='vs'>{side(ca, A, city_color[ca])}<div class='mid'>VS</div>"
                f"{side(cb, B, city_color[cb])}</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='insight' style='margin-bottom:16px'><span class='tag'>Verdict</span><br>"
                f"On average, <b>{ca}</b>'s air is <b>{ratio:.1f}×</b> {'worse' if ratio >= 1 else 'cleaner'} than "
                f"<b>{cb}</b>'s ({A['avg']:.0f} vs {B['avg']:.0f}). {ca} has poor-or-worse air on <b>{pct(A['poor'])}</b> "
                f"of days, {cb} on <b>{pct(B['poor'])}</b>.</div>", unsafe_allow_html=True)
    l, r = st.columns(2)
    with l:
        fig = go.Figure()
        for cty in (ca, cb):
            m = dv[dv.City == cty].groupby("Month").AQI.mean().reindex(range(1, 13))
            fig.add_trace(go.Scatter(x=MONTHS, y=m.values, name=cty, mode="lines+markers",
                                     line=dict(color=city_color[cty], width=3, shape="spline"),
                                     fill="tozeroy", fillcolor=city_color[cty] + "22"))
        fig.add_hline(y=200, line_dash="dot", line_color="#E93F33")
        chart(style(fig, "Seasonal profile: average AQI by month", None, "Average AQI", 360))
        note("when each city's air is worst during the year.", "differences between years.")
    with r:
        yy = dv[dv.City.isin([ca, cb])].groupby(["City", "Year"]).AQI.agg(["mean", "size"]).reset_index()
        yy = yy[yy["size"] >= 150]
        fig = go.Figure()
        for cty in (ca, cb):
            g = yy[yy.City == cty]
            fig.add_trace(go.Bar(x=g.Year, y=g["mean"], name=cty, marker_color=city_color[cty]))
        fig.update_layout(barmode="group"); fig.update_xaxes(dtick=1)
        chart(style(fig, "Year by year", "Year", "Average AQI", 360))
        note("which city improved faster (years with ≥150 valid days).", "the reasons for change.")
    cat2 = dv[dv.City.isin([ca, cb])].groupby(["City", "AQI_Bucket"]).size().rename("days").reset_index()
    cat2["pct"] = 100 * cat2.days / cat2.groupby("City").days.transform("sum")
    fig = px.bar(cat2, x="pct", y="City", color="AQI_Bucket", orientation="h", color_discrete_map=CAT_COL,
                 category_orders={"AQI_Bucket": CAT_ORDER, "City": [ca, cb]}, hover_data={"days": True, "pct": ":.1f"})
    fig.update_layout(barmode="stack")
    chart(style(fig, "Share of days in each AQI category", "% of valid days", None, 260))
    note("the mix of good-to-severe days in both cities.", "when those days happen.")

# =========================================================================== 2 seasonal
with t_season:
    mon = dv.groupby([dv.Date.dt.to_period("M").dt.to_timestamp().rename("Month_start"), "City"]) \
        .AQI.agg(["mean", "size"]).reset_index()
    mon = mon[mon["size"] >= 15]
    present = sorted(mon.City.unique())
    hl = st.multiselect("Highlight cities", present,
                        default=[c for c in ["Delhi", "Bengaluru"] if c in present] or present[:2])
    fig = go.Figure()
    for cty in present:
        g = mon[mon.City == cty]
        on = cty in hl
        fig.add_trace(go.Scatter(x=g.Month_start, y=g["mean"], name=cty, mode="lines",
                                 line=dict(color=city_color[cty] if on else LINE, width=2.8 if on else 1),
                                 opacity=1 if on else 0.55, showlegend=on,
                                 hovertemplate=f"<b>{cty}</b> %{{x|%b %Y}}: AQI %{{y:.0f}}<extra></extra>"))
    fig.data = tuple(sorted(fig.data, key=lambda t: t.showlegend))  # highlighted lines on top
    fig.add_hrect(y0=200, y1=520, fillcolor="#E93F33", opacity=0.06, line_width=0)
    fig.add_hline(y=200, line_dash="dot", line_color="#E93F33", annotation_text="Poor (200)",
                  annotation_font_color="#E93F33", annotation_position="top left")
    chart(style(fig, "Monthly average AQI — highlighted cities vs the rest (grey)", "Month", "Average AQI", 430))
    note("monthly mean AQI; months with fewer than 15 valid days are hidden.", "daily peaks inside a month.")

    l, r = st.columns([1.25, 1])
    with l:
        hm = dv.groupby(["City", "Month"]).AQI.mean().unstack().reindex(columns=range(1, 13))
        hm = hm.loc[hm.mean(axis=1).sort_values(ascending=False).index]
        fig = go.Figure(go.Heatmap(z=hm.values, x=MONTHS, y=hm.index, zmin=0, zmax=400,
                                   colorscale=[[0, "#55A84F"], [.125, "#A3C853"], [.375, "#E8D63A"],
                                               [.6, "#F29C33"], [.8, "#E93F33"], [1, "#7A1F19"]],
                                   text=np.round(hm.values).astype("float"), texttemplate="%{text:.0f}",
                                   hovertemplate="%{y} · %{x}: AQI %{z:.0f}<extra></extra>",
                                   colorbar=dict(title="AQI", thickness=10)))
        chart(style(fig, "City × month heatmap (all selected years pooled)", "Month", None, 430))
        note("typical AQI for each city in each calendar month.", "year-to-year change.")
    with r:
        sea = dv.groupby(["City", "Season"]).AQI.mean().reset_index()
        fig = px.bar(sea, x="City", y="AQI", color="Season", barmode="group", color_discrete_map=SEASON_COL,
                     category_orders={"Season": SEASONS, "City": summ.City.tolist()})
        fig.update_layout(legend=dict(orientation="h", y=1.1, x=0))
        chart(style(fig, "Average AQI by season (IMD seasons)", None, "Average AQI", 430))
        note("winter vs monsoon contrast per city.", "the cause — weather, stubble burning, festivals overlap.")

    st.markdown("<div class='section'>Daily calendar view</div>", unsafe_allow_html=True)
    cc = st.selectbox("City for calendar", sorted(dv.City.unique()),
                      index=sorted(dv.City.unique()).index("Delhi") if "Delhi" in dv.City.unique() else 0)
    cal = dv[dv.City == cc].copy()
    cal["doy"] = cal.Date.dt.day_of_year
    piv = cal.pivot_table(index="Year", columns="doy", values="AQI")
    fig = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=piv.index.astype(str), zmin=0, zmax=500,
                               colorscale=[[0, "#55A84F"], [.1, "#A3C853"], [.3, "#E8D63A"], [.5, "#F29C33"],
                                           [.7, "#E93F33"], [1, "#7A1F19"]],
                               hovertemplate="Year %{y}, day %{x}: AQI %{z:.0f}<extra></extra>",
                               colorbar=dict(title="AQI", thickness=10)))
    fig.update_xaxes(tickvals=[1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335], ticktext=MONTHS)
    chart(style(fig, f"{cc}: every day, every year", "Day of year", "Year", 300))
    note("each cell is one day; gaps are missing data.", "hourly variation within a day.")

# =========================================================================== 3 health days
with t_health:
    yy = dv.groupby(["City", "Year"]).AQI.agg(days="size", poor=lambda s: (s > 200).sum()).reset_index()
    yy["pct"] = 100 * yy.poor / yy.days
    l, r = st.columns(2)
    with l:
        s2 = summ.sort_values("poor", ascending=True)
        fig = go.Figure(go.Bar(x=s2.poor, y=s2.City, orientation="h", marker_color="#E93F33",
                               text=[f"{p:,}  ({q:.0f}%)" for p, q in zip(s2.poor, s2.pct_poor)],
                               textposition="outside", cliponaxis=False))
        fig.update_xaxes(range=[0, s2.poor.max() * 1.25])
        chart(style(fig, "Poor-or-worse days (AQI > 200) per city", "Number of days", None, 420))
        note("count and share of unhealthy days.", "days that were missing — cities with gaps look better than they are.")
    with r:
        fig = px.line(yy[yy.days >= 150], x="Year", y="pct", color="City", markers=True,
                      color_discrete_map=city_color)
        chart(style(fig, "% of poor-or-worse days by year", "Year", "% of valid days", 420))
        note("whether unhealthy days are rising or falling (years with ≥150 valid days).",
             "statistical significance of the change.")

    # longest streak
    def streak(g):
        b = (g.sort_values("Date").set_index("Date").AQI > 200)
        best, cur, start, bs = 0, 0, None, None
        prev = None
        for d, v in b.items():
            if v and prev is not None and (d - prev).days == 1 and cur > 0:
                cur += 1
            elif v:
                cur, start = 1, d
            else:
                cur = 0
            if cur > best:
                best, bs = cur, start
            prev = d
        return pd.Series({"Longest streak (days)": best, "From": bs})
    stk = dv.groupby("City")[["Date", "AQI"]].apply(streak).reset_index().sort_values("Longest streak (days)",
                                                                                         ascending=False)
    l, r = st.columns([1, 1.3])
    with l:
        st.markdown("<div class='section'>Longest run of consecutive poor-or-worse days</div>",
                    unsafe_allow_html=True)
        stk["From"] = pd.to_datetime(stk["From"]).dt.strftime("%d %b %Y")
        st.dataframe(stk, hide_index=True, width="stretch",
                     column_config={"Longest streak (days)": st.column_config.ProgressColumn(
                         format="%d", min_value=0, max_value=int(stk["Longest streak (days)"].max() or 1))})
        note("the longest unbroken stretch of unhealthy air.", "streaks broken by a single missing day.")
    with r:
        dow = dv.assign(dow=dv.Date.dt.day_name().str[:3]).groupby(["City", "dow"]).AQI.mean().reset_index()
        fig = px.line(dow, x="dow", y="AQI", color="City", markers=True, color_discrete_map=city_color,
                      category_orders={"dow": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]})
        chart(style(fig, "Average AQI by day of week", None, "Average AQI", 360))
        note("weekday vs weekend pattern (traffic proxy).", "traffic volumes themselves.")

# =========================================================================== 4 forecast
with t_fc:
    f = fc[(fc.source == src) & fc.City.isin(cities)]
    avail = sorted(f.City.unique())
    if not avail:
        st.info("No forecast for the selected cities with this source.")
    else:
        fcity = st.selectbox("City", avail, index=avail.index("Delhi") if "Delhi" in avail else 0, key="fc")
        g = f[f.City == fcity].copy()
        g["ds"] = pd.to_datetime(g.ds)
        act, pr = g[g.type == "actual"], g[g.type == "forecast"]
        best_model = pr.model.iloc[0]
        m = metrics[(metrics.source == src) & (metrics.City == fcity)].sort_values("MAE")
        c = kpi_row(4)
        kpi(c[0], "Best model", best_model, "lowest MAE on 6-month hold-out", "#A78BFA")
        kpi(c[1], "Hold-out MAE", f"{m.MAE.iloc[0]:.1f}", "avg absolute error (AQI points)", "#60A5FA")
        kpi(c[2], "Hold-out MAPE", f"{m.MAPE.iloc[0]:.1f}%", "avg % error", "#60A5FA")
        nxt = pr.iloc[0]
        kpi(c[3], f"Forecast {nxt.ds:%b %Y}", f"{nxt.avg_aqi:.0f}", category(nxt.avg_aqi),
            CAT_COL.get(category(nxt.avg_aqi), "#888"))
        render_kpis(c)
        tail = act[act.ds >= act.ds.max() - pd.DateOffset(months=36)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=tail.ds, y=tail.avg_aqi, name="Actual (monthly)", line=dict(color="#60A5FA", width=2.5)))
        bridge = pd.concat([tail.tail(1), pr])
        if pr.upper.notna().any():
            fig.add_trace(go.Scatter(x=list(pr.ds) + list(pr.ds[::-1]), y=list(pr.upper) + list(pr.lower[::-1]),
                                     fill="toself", fillcolor="rgba(242,156,51,0.18)", line=dict(width=0), mode="lines",
                                     name="80% interval", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=bridge.ds, y=bridge.avg_aqi, name=f"Forecast ({best_model})",
                                 line=dict(color="#F29C33", width=3, dash="dash"), mode="lines+markers"))
        fig.add_hline(y=200, line_dash="dot", line_color="#E93F33", annotation_text="Poor (200)",
                      annotation_font_color="#E93F33", annotation_position="top left")
        chart(style(fig, f"{fcity}: last 3 years and 3-month forecast", "Month", "Average AQI", 420))
        note("expected monthly average AQI for the next 3 months.",
             "single-day spikes; forecasts assume past seasonal patterns continue.")

        l, r = st.columns(2)
        with l:
            fig = px.bar(m, x="model", y=["MAE", "RMSE"], barmode="group",
                         color_discrete_sequence=["#60A5FA", "#A78BFA"])
            chart(style(fig, "Model comparison on hold-out (lower is better)", None, "Error (AQI points)", 340))
            note("how each model did on the last 6 known months.", "performance on other cities.")
        with r:
            h = hold[(hold.source == src) & (hold.City == fcity)]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=h[h.model == best_model].ds, y=h[h.model == best_model].actual,
                                     name="Actual", line=dict(color=TXT, width=3)))
            for mdl, colr in zip(["MA3", "SeasonalNaive", "HoltWinters", "SARIMA"],
                                 ["#FBBF24", "#34D399", "#F472B6", "#A78BFA"]):
                hh = h[h.model == mdl]
                fig.add_trace(go.Scatter(x=hh.ds, y=hh.predicted, name=mdl, line=dict(color=colr, dash="dot")))
            chart(style(fig, "Hold-out: actual vs predicted", "Month", "Average AQI", 340))
            note("forecast vs what really happened.", "uncertainty of each model.")
        if src == "kaggle":
            st.markdown("<div class='warn'>Kaggle hold-out = Jan–Jun 2020, which includes the COVID lockdown. "
                        "Errors are therefore larger than usual — models could not anticipate the sudden drop.</div>",
                        unsafe_allow_html=True)

# =========================================================================== 5 events
with t_events:
    base = df_all[df_all.City.isin(cities)].dropna(subset=["AQI"])
    rows = []
    for _, fr in fest.iterrows():
        d = fr.date
        w = base[(base.Date >= d - pd.Timedelta(days=10)) & (base.Date <= d + pd.Timedelta(days=3))]
        for cty, g in w.groupby("City"):
            dw = g[g.Date >= d - pd.Timedelta(days=3)].AQI.mean()
            wb = g[g.Date <= d - pd.Timedelta(days=4)].AQI.mean()
            if pd.notna(dw) and pd.notna(wb):
                rows.append(dict(City=cty, Year=fr.year, diwali=dw, before=wb, diff=dw - wb))
    dw = pd.DataFrame(rows)
    l, r = st.columns(2)
    with l:
        if not dw.empty:
            avg = dw.groupby("City")[["before", "diwali"]].mean().reset_index().sort_values("diwali")
            fig = go.Figure()
            for _, rr in avg.iterrows():
                fig.add_trace(go.Scatter(x=[rr.before, rr.diwali], y=[rr.City] * 2, mode="lines",
                                         line=dict(color=GRID, width=4), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=avg.before, y=avg.City, mode="markers", name="Week before (D-10..D-4)",
                                     marker=dict(size=12, color="#60A5FA")))
            fig.add_trace(go.Scatter(x=avg.diwali, y=avg.City, mode="markers", name="Diwali week (D-3..D+3)",
                                     marker=dict(size=12, color="#F29C33")))
            fig.update_layout(legend=dict(orientation="h", y=1.1, x=0))
            chart(style(fig, "Diwali week vs the week before (avg across years)", "Average AQI", None, 420))
            note("AQI around Diwali compared with the preceding week.",
                 "firecrackers alone — Diwali coincides with the seasonal post-monsoon rise and stubble burning.")
    with r:
        lk = []
        for cty, g in base.groupby("City"):
            a = g[(g.Date >= "2019-03-25") & (g.Date <= "2019-05-31")].AQI.mean()
            b = g[(g.Date >= "2020-03-25") & (g.Date <= "2020-05-31")].AQI.mean()
            if pd.notna(a) and pd.notna(b):
                lk.append(dict(City=cty, pct=100 * (b - a) / a, a=a, b=b))
        lk = pd.DataFrame(lk).sort_values("pct") if lk else pd.DataFrame()
        if not lk.empty:
            fig = go.Figure(go.Bar(x=lk.pct, y=lk.City, orientation="h", marker_color="#38B2AC",
                                   text=[f"{p:.0f}%" for p in lk.pct], textposition="inside", insidetextanchor="start",
                                   textfont=dict(color="#0B1220"),
                                   customdata=np.stack([lk.a, lk.b], axis=1),
                                   hovertemplate="%{y}: %{customdata[0]:.0f} → %{customdata[1]:.0f}<extra></extra>"))
            chart(style(fig, "COVID lockdown: 25 Mar–31 May 2020 vs same dates 2019", "% change in avg AQI", None, 420))
            note("how much cleaner the air was during lockdown.",
                 "weather differences between 2019 and 2020 — a natural experiment, not a controlled one.")
    if not dw.empty:
        fig = px.bar(dw, x="Year", y="diff", color="City", barmode="group", color_discrete_map=city_color)
        chart(style(fig, "Diwali effect by year (Diwali week minus week before)", "Year", "Δ AQI", 340))
        note("year-by-year size of the jump.", "the 2020+ effect of cracker bans separately.")

# =========================================================================== 6 pollutants
with t_pol:
    if src != "kaggle":
        st.info("Pollutant-level detail (PM2.5, PM10, NO2, SO2, CO, O3) is only in the Kaggle dataset. "
                "Switch the data source in the sidebar.")
    else:
        pol = ["PM2_5", "PM10", "NO2", "SO2", "CO", "O3"]
        pm = df.groupby("City")[pol].mean().round(1)
        l, r = st.columns([1.2, 1])
        with l:
            p = df.groupby("City").agg(pm25=("PM2_5", "mean"),
                                       cpcb=("PM2_5", lambda s: 100 * (s > 60).sum() / s.notna().sum()),
                                       who=("PM2_5", lambda s: 100 * (s > 15).sum() / s.notna().sum())) \
                .reset_index().sort_values("who")
            fig = go.Figure()
            fig.add_trace(go.Bar(y=p.City, x=p.who, orientation="h", name="Above WHO 2021 (15 µg/m³)",
                                 marker_color="#A78BFA"))
            fig.add_trace(go.Bar(y=p.City, x=p.cpcb, orientation="h", name="Above Indian NAAQS (60 µg/m³)",
                                 marker_color="#F29C33"))
            fig.update_layout(barmode="overlay", legend=dict(orientation="h", y=1.1, x=0))
            fig.update_traces(opacity=0.9)
            chart(style(fig, "% of days PM2.5 exceeds the 24-h limit: WHO vs India", "% of days", None, 420))
            note("how often fine particles break each standard.", "health outcomes directly.")
        with r:
            z = (pm - pm.mean()) / pm.std()
            fig = go.Figure(go.Heatmap(z=z.values, x=["PM2.5", "PM10", "NO₂", "SO₂", "CO", "O₃"], y=z.index,
                                       text=pm.values, texttemplate="%{text}", colorscale="RdYlGn_r",
                                       zmid=0, colorbar=dict(title="z-score", thickness=10)))
            chart(style(fig, "Pollutant fingerprint (avg concentration, coloured vs other cities)", None, None, 420))
            note("which pollutant is unusually high in each city (CO in mg/m³, rest µg/m³).",
                 "sources of each pollutant.")
        mm = df.groupby("Month")[["PM2_5", "PM10", "NO2", "O3"]].mean().reindex(range(1, 13)).reset_index()
        mm["Month"] = MONTHS
        fig = px.line(mm, x="Month", y=["PM2_5", "PM10", "NO2", "O3"], markers=True,
                      color_discrete_sequence=["#F87171", "#FBBF24", "#60A5FA", "#34D399"])
        chart(style(fig, "Seasonal cycle of key pollutants (selected cities)", "Month", "Concentration (µg/m³)", 340))
        note("PM peaks in winter; ozone peaks in summer sunlight.", "city-level differences (use the city filter).")

# =========================================================================== 7 data quality
with t_dq:
    st.markdown("<div class='section'>Why this matters</div>", unsafe_allow_html=True)
    st.caption("Monitoring coverage is uneven: some cities have one station, some months are missing. "
               "Every average on this dashboard uses only valid days; nothing is invented.")
    comp = df_all[df_all.City.isin(cities)].copy()
    if src == "kaggle":
        cv = comp.groupby(["City", "Year"]).agg(pct=("AQI", lambda s: 100 * s.notna().mean())).reset_index()
    else:
        cv = comp.groupby(["City", "Year"]).size().rename("n").reset_index()
        cv["pct"] = 100 * cv.n / cv.Year.map(lambda y: 366 if y % 4 == 0 else 365)
        cv.loc[cv.Year == 2015, "pct"] = 100 * cv.n / 245  # bulletins start 1 May 2015
    pv = cv.pivot(index="City", columns="Year", values="pct")
    fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns.astype(str), y=pv.index, zmin=0, zmax=100,
                               colorscale=[[0, HERO3], [.5, "#E8D63A"], [1, "#55A84F"]],
                               text=np.round(pv.values), texttemplate="%{text:.0f}%",
                               colorbar=dict(title="% days", thickness=10)))
    l, r = st.columns([1.2, 1])
    with l:
        chart(style(fig, "Data completeness: % of days with a valid AQI", "Year", None, 420))
        note("where the evidence is thin.", "station count or station location changes.")
    with r:
        cs = pd.read_csv(QR / "q22_cross_source_check.csv")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=cs.City, x=cs.kaggle_avg, orientation="h", name="Kaggle", marker_color="#60A5FA"))
        fig.add_trace(go.Bar(y=cs.City, x=cs.cpcb_avg, orientation="h", name="CPCB bulletin", marker_color="#F29C33"))
        fig.update_layout(barmode="group", legend=dict(orientation="h", y=1.1, x=0))
        chart(style(fig, "Cross-check: two sources, same days", "Average AQI on overlapping days", None, 420))
        note("Kaggle and official CPCB agree within ~10–40 points except Ahmedabad.",
             "which source is 'true' — both derive from CPCB stations.")
    st.markdown("<div class='section'>Cleaning decisions applied</div>", unsafe_allow_html=True)
    st.markdown("""
| # | Decision | Reason |
|---|---|---|
| C1 | Kept 10 focus cities | Major metros with ≥3 years of data |
| C2 | Standardised city names | One entry per city (e.g. Bangalore → Bengaluru) |
| C5 | AQI > 500 capped at 500 (504 rows) | CPCB AQI scale ends at 500 |
| C6 | Missing AQI left blank | Averages use valid days only; no invented data |
| F1 | Months with < 15 valid days excluded from trends/forecast | Avoid unrepresentative monthly averages |
| Q1 | Ahmedabad (Kaggle) flagged | CO readings ~10× other cities inflate AQI |
""")

# =========================================================================== About / methodology
with t_about:
    st.markdown("<div class='section'>How this dashboard was built</div>", unsafe_allow_html=True)
    steps = [("Collect", "Kaggle city_day (2015–2020, pollutants) + CPCB daily AQI bulletins (2015–2023)."),
             ("Load", "Raw CSVs loaded unchanged into SQLite (city_day_raw, cpcb_bulletin_raw)."),
             ("Clean", "City names standardised, AQI capped at 500, missing days kept blank, every decision logged."),
             ("Model", "Star schema: fact tables + date, city and AQI-category dimensions; 22 SQL queries."),
             ("Verify", "Excel formulas re-compute key totals; 8 automated data-quality tests."),
             ("Forecast", "MA3, seasonal naive, Holt-Winters, SARIMA compared on a 6-month hold-out."),
             ("Present", "This responsive dashboard and a one-page City Air Report Card.")]
    st.markdown("<div class='steps'>" + "".join(
        f"<div class='step'><div class='n'>{i}</div><b>{t}</b>{d}</div>" for i, (t, d) in enumerate(steps, 1))
        + "</div>", unsafe_allow_html=True)
    l, r = st.columns(2)
    with l:
        st.markdown("<div class='section'>CPCB AQI scale</div>", unsafe_allow_html=True)
        st.markdown("| Category | AQI | Health impact |\n|---|---|---|\n"
                    "| 🟢 Good | 0–50 | Minimal impact |\n"
                    "| 🟢 Satisfactory | 51–100 | Minor breathing discomfort to sensitive people |\n"
                    "| 🟡 Moderate | 101–200 | Discomfort for people with lung/heart disease, children, older adults |\n"
                    "| 🟠 Poor | 201–300 | Breathing discomfort to most people on prolonged exposure |\n"
                    "| 🔴 Very Poor | 301–400 | Respiratory illness on prolonged exposure |\n"
                    "| 🟤 Severe | 401–500 | Affects healthy people; serious impact on those with disease |")
        st.caption("In this project, “poor or worse” means AQI > 200.")
    with r:
        st.markdown("<div class='section'>Limitations</div>", unsafe_allow_html=True)
        st.markdown("- Monitoring stations are uneven across cities and changed over time.\n"
                    "- Missing days are excluded, not filled. Check the Data Quality page.\n"
                    "- A city average is not the same as personal exposure.\n"
                    "- Kaggle Ahmedabad AQI is inflated by faulty CO readings (flagged).\n"
                    "- Patterns are **associations, not causes**: weather, festivals and policy overlap.\n"
                    "- Forecasts assume past seasonal patterns continue.")

st.markdown(f"<div style='color:{MUTED};font-size:.75rem;margin-top:24px'>Data: Kaggle “Air Quality Data in "
            "India” (CPCB stations, 2015–2020) · CPCB National AQI bulletins 2015–2023 via urbanemissions.info. "
            "Built with SQLite, pandas, statsmodels, Plotly and Streamlit.</div>", unsafe_allow_html=True)
