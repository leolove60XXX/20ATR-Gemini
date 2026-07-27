import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path

from indicators import add_indicators, band_label, fmt_int
from taifex_fetcher import fetch_history, fetch_latest

st.set_page_config(
    page_title="台指期 ATR Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
CACHE_CSV = ROOT / "data" / "taifex_cache.csv"

st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(180deg, #08111f 0%, #0f172a 100%);
            color: #e5e7eb;
        }
        h1, h2, h3, h4, h5, h6, p, div, span, label {
            color: #e5e7eb !important;
        }
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2rem;
        }
        [data-testid="stMetric"] {
            background: rgba(15, 23, 42, 0.86);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 16px;
            padding: 14px 16px;
            box-shadow: 0 10px 26px rgba(0,0,0,0.18);
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.88rem;
            color: #94a3b8 !important;
        }
        [data-testid="stMetricValue"] {
            color: #f8fafc !important;
            font-size: 1.45rem;
        }
        section[data-testid="stSidebar"] {
            background: #0b1324;
            border-right: 1px solid rgba(148, 163, 184, 0.15);
        }
        .card {
            background: rgba(15, 23, 42, 0.82);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 18px;
            padding: 16px 18px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.14);
            margin-bottom: 14px;
        }
        .muted {
            color: #94a3b8 !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False, ttl=60 * 60)
def load_market_data(backfill_days: int = 30) -> pd.DataFrame:
    if CACHE_CSV.exists():
        cached = pd.read_csv(CACHE_CSV, parse_dates=["Date"])
    else:
        cached = pd.DataFrame()

    latest_needed = fetch_latest(contract="TX")

    if latest_needed is None and not cached.empty:
        return cached.sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)

    end_day = latest_needed["Date"].date() if latest_needed is not None else pd.Timestamp.today().date()
    start_day = end_day - pd.Timedelta(days=max(backfill_days * 2, 45))

    hist = fetch_history(start_day=start_day, end_day=end_day, contract="TX", max_rows=backfill_days)

    if latest_needed is not None:
        hist = pd.concat([hist, pd.DataFrame([latest_needed])], ignore_index=True)

    if not cached.empty:
        hist = pd.concat([cached, hist], ignore_index=True)

    hist = hist.sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)
    hist.to_csv(CACHE_CSV, index=False)
    return hist


def build_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Candlestick(
            x=df["Date"],
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            name="OHLC",
            increasing_line_color="#22c55e",
            decreasing_line_color="#ef4444",
        )
    )
    fig.add_trace(go.Scatter(x=df["Date"], y=df["ATR5"], name="ATR5", yaxis="y2", line=dict(width=1.5, dash="dot")))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["ATR20"], name="ATR20", yaxis="y2", line=dict(width=2)))
    fig.update_layout(
        height=560,
        margin=dict(l=10, r=10, t=20, b=10),
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        yaxis=dict(title="Price"),
        yaxis2=dict(title="ATR", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h"),
    )
    return fig


st.sidebar.header("設定")
backfill_days = st.sidebar.slider("回溯天數", min_value=10, max_value=30, value=30, step=1)
st.sidebar.caption("TAIFEX 官方歷史下載頁的日資料回溯上限是 30 天。")
refresh = st.sidebar.button("重新抓資料")

if refresh and CACHE_CSV.exists():
    CACHE_CSV.unlink(missing_ok=True)
    st.cache_data.clear()

with st.spinner("正在抓取 TAIFEX 官方日盤資料..."):
    try:
        df = load_market_data(backfill_days=backfill_days)
    except Exception as e:
        st.error(f"資料抓取失敗：{e}")
        st.stop()

if df.empty:
    st.error("沒有抓到任何可用的台指期日盤資料。")
    st.stop()

df = add_indicators(df).sort_values("Date").reset_index(drop=True)
latest = df.iloc[-1]
prev = df.iloc[-2] if len(df) >= 2 else None

st.title("📈 台指期 ATR Dashboard")
st.caption("不用 Excel，直接抓 TAIFEX 官方日盤資料後，重算 TR、ATR5、ATR20、P 與區間線。")

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("最新日期", pd.to_datetime(latest["Date"]).date().isoformat())
m2.metric("收盤", fmt_int(latest["Close"]))
m3.metric("TR", fmt_int(latest["TR"]))
m4.metric("ATR5", fmt_int(latest["ATR5"]))
m5.metric("ATR20", fmt_int(latest["ATR20"]))

st.markdown('<div class="card">', unsafe_allow_html=True)
c1, c2 = st.columns([1.05, 1])

with c1:
    st.subheader("今日交易資訊")
    band_df = pd.DataFrame(
        [
            ("P", latest["P"]),
            ("H0.5", latest["H0.5"]),
            ("H1.0", latest["H1.0"]),
            ("H1.5", latest["H1.5"]),
            ("H2.0", latest["H2.0"]),
            ("L0.5", latest["L0.5"]),
            ("L1.0", latest["L1.0"]),
            ("L1.5", latest["L1.5"]),
            ("L2.0", latest["L2.0"]),
        ],
        columns=["項目", "數值"],
    )
    st.dataframe(
        band_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "項目": st.column_config.TextColumn("項目"),
            "數值": st.column_config.NumberColumn("數值", format="%.0f"),
        },
    )
    st.info(f"目前價格位置：{band_label(latest)}")

with c2:
    st.subheader("摘要")
    if prev is not None:
        st.metric(
            "昨日高低收樞紐 P",
            fmt_int(latest["P"]),
            f"昨日高 {fmt_int(prev['High'])} / 低 {fmt_int(prev['Low'])} / 收 {fmt_int(prev['Close'])}",
        )
    if pd.notna(latest["ATR20"]) and latest["ATR20"] != 0:
        st.metric("TR / ATR20", f"{latest['TR'] / latest['ATR20']:.2f}x")
    else:
        st.metric("TR / ATR20", "-")
    st.metric("H1 / L1", f"{fmt_int(latest['H1.0'])} / {fmt_int(latest['L1.0'])}")
    st.metric("H1.5 / L1.5", f"{fmt_int(latest['H1.5'])} / {fmt_int(latest['L1.5'])}")
    st.metric("H2 / L2", f"{fmt_int(latest['H2.0'])} / {fmt_int(latest['L2.0'])}")

st.markdown('</div>', unsafe_allow_html=True)

left, right = st.columns([1.6, 1])

with left:
    st.subheader("日線 OHLC + ATR")
    st.plotly_chart(build_chart(df.tail(120)), use_container_width=True)

with right:
    st.subheader("區間表")
    st.dataframe(
        pd.DataFrame(
            {
                "Band": ["H2.0", "H1.5", "H1.0", "H0.5", "P", "L0.5", "L1.0", "L1.5", "L2.0"],
                "Value": [latest["H2.0"], latest["H1.5"], latest["H1.0"], latest["H0.5"], latest["P"], latest["L0.5"], latest["L1.0"], latest["L1.5"], latest["L2.0"]],
            }
        ),
        use_container_width=True,
        hide_index=True,
        column_config={"Value": st.column_config.NumberColumn("Value", format="%.0f")},
    )

    st.subheader("TR 分布")
    hfig = go.Figure()
    hfig.add_trace(go.Histogram(x=df["TR"], nbinsx=20, name="TR"))
    hfig.update_layout(height=280, template="plotly_dark", margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(hfig, use_container_width=True)

st.subheader("最近 10 日明細")
recent = df.tail(10).copy()
st.dataframe(
    recent[["Date", "Open", "High", "Low", "Close", "TR", "ATR5", "ATR20", "P", "H0.5", "H1.0", "H1.5", "H2.0", "L0.5", "L1.0", "L1.5", "L2.0"]],
    use_container_width=True,
    hide_index=True,
    column_config={
        "Date": st.column_config.DateColumn("Date"),
        "Open": st.column_config.NumberColumn("Open", format="%.0f"),
        "High": st.column_config.NumberColumn("High", format="%.0f"),
        "Low": st.column_config.NumberColumn("Low", format="%.0f"),
        "Close": st.column_config.NumberColumn("Close", format="%.0f"),
        "TR": st.column_config.NumberColumn("TR", format="%.0f"),
        "ATR5": st.column_config.NumberColumn("ATR5", format="%.0f"),
        "ATR20": st.column_config.NumberColumn("ATR20", format="%.0f"),
        "P": st.column_config.NumberColumn("P", format="%.0f"),
        "H0.5": st.column_config.NumberColumn("H0.5", format="%.0f"),
        "H1.0": st.column_config.NumberColumn("H1.0", format="%.0f"),
        "H1.5": st.column_config.NumberColumn("H1.5", format="%.0f"),
        "H2.0": st.column_config.NumberColumn("H2.0", format="%.0f"),
        "L0.5": st.column_config.NumberColumn("L0.5", format="%.0f"),
        "L1.0": st.column_config.NumberColumn("L1.0", format="%.0f"),
        "L1.5": st.column_config.NumberColumn("L1.5", format="%.0f"),
        "L2.0": st.column_config.NumberColumn("L2.0", format="%.0f"),
    },
)

st.caption("資料來源：TAIFEX 官方期貨每日交易行情查詢；歷史日資料下載頁官方說明標示可回溯 30 天，且盤後交易日期以歸屬交易日計算。")
