import math
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from openpyxl import load_workbook

st.set_page_config(
    page_title="台指期 ATR Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
DEFAULT_XLSX = ROOT / "20日均震幅.xlsx"

st.markdown(
    '''
    <style>
        .stApp {
            background: linear-gradient(180deg, #0b1020 0%, #111827 100%);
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
            background: rgba(17, 24, 39, 0.82);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 16px;
            padding: 14px 16px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.18);
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.88rem;
            color: #94a3b8 !important;
        }
        [data-testid="stMetricValue"] {
            color: #f8fafc !important;
            font-size: 1.5rem;
        }
        section[data-testid="stSidebar"] {
            background: #0f172a;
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
        .small-muted {
            color: #94a3b8 !important;
            font-size: 0.9rem;
        }
    </style>
    ''',
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_workbook_source(xlsx_path: str) -> pd.DataFrame:
    path = Path(xlsx_path)
    if not path.exists():
        raise FileNotFoundError(f"找不到檔案：{path}")

    wb = load_workbook(path, data_only=True)
    sheet = wb["工作表3"] if "工作表3" in wb.sheetnames else wb[wb.sheetnames[0]]

    headers = None
    header_row = None

    for r in range(1, min(sheet.max_row, 20) + 1):
        values = [sheet.cell(r, c).value for c in range(1, min(sheet.max_column, 12) + 1)]
        normalized = [str(v).strip() if v is not None else "" for v in values]
        if {"日期", "開盤", "高", "低", "收"}.issubset(set(normalized)):
            headers = normalized
            header_row = r
            break

    if header_row is None:
        raise ValueError("找不到包含「日期 / 開盤 / 高 / 低 / 收」的表頭。")

    col_map = {}
    for idx, name in enumerate(headers, start=1):
        if name in {"日期", "開盤", "高", "低", "收"}:
            col_map[name] = idx

    rows = []
    for r in range(header_row + 1, sheet.max_row + 1):
        d = sheet.cell(r, col_map["日期"]).value
        o = sheet.cell(r, col_map["開盤"]).value
        h = sheet.cell(r, col_map["高"]).value
        l = sheet.cell(r, col_map["低"]).value
        c = sheet.cell(r, col_map["收"]).value

        if d is None and o is None and h is None and l is None and c is None:
            continue

        rows.append([d, o, h, l, c])

    df = pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close"])
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    for col in ["Open", "High", "Low", "Close"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Date", "Open", "High", "Low", "Close"]).sort_values("Date").reset_index(drop=True)
    return df


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    prev_close = out["Close"].shift(1)

    out["TR"] = pd.concat(
        [
            out["High"] - out["Low"],
            (out["High"] - prev_close).abs(),
            (out["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    out["ATR5"] = out["TR"].rolling(5).mean()
    out["ATR20"] = out["TR"].rolling(20).mean()
    out["P"] = (out["High"].shift(1) + out["Low"].shift(1) + out["Close"].shift(1)) / 3.0

    for mult, name in [(0.5, "H0.5"), (1.0, "H1.0"), (1.5, "H1.5"), (2.0, "H2.0")]:
        out[name] = out["P"] + out["ATR20"] * mult
    for mult, name in [(0.5, "L0.5"), (1.0, "L1.0"), (1.5, "L1.5"), (2.0, "L2.0")]:
        out[name] = out["P"] - out["ATR20"] * mult

    out["TR/ATR20"] = out["TR"] / out["ATR20"]
    return out


def make_weekly(df: pd.DataFrame) -> pd.DataFrame:
    wk = (
        df.set_index("Date")
        .resample("W-FRI")
        .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})
        .dropna()
        .reset_index()
    )
    return compute_indicators(wk)


def fmt_num(x, digits=0):
    if pd.isna(x):
        return "-"
    return f"{x:,.{digits}f}" if digits else f"{x:,.0f}"


def band_position(row):
    if pd.isna(row["ATR20"]) or pd.isna(row["P"]):
        return "資料不足"
    price = row["Close"]
    bands = [
        ("H2.0", row["H2.0"]),
        ("H1.5", row["H1.5"]),
        ("H1.0", row["H1.0"]),
        ("H0.5", row["H0.5"]),
        ("P", row["P"]),
        ("L0.5", row["L0.5"]),
        ("L1.0", row["L1.0"]),
        ("L1.5", row["L1.5"]),
        ("L2.0", row["L2.0"]),
    ]
    pts = [(name, val) for name, val in bands if pd.notna(val)]
    pts_sorted = sorted(pts, key=lambda x: x[1], reverse=True)
    for i in range(len(pts_sorted) - 1):
        upper_name, upper = pts_sorted[i]
        lower_name, lower = pts_sorted[i + 1]
        if upper >= price >= lower:
            return f"{lower_name} ~ {upper_name}"
    if price > pts_sorted[0][1]:
        return "高於 H2.0"
    return "低於 L2.0"


def add_candlestick(fig, df):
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


st.sidebar.header("資料")
upload = st.sidebar.file_uploader("上傳 Excel / CSV", type=["xlsx", "csv"])
st.sidebar.caption("預設會直接讀取同資料夾內的 20日均震幅.xlsx。")

with st.spinner("載入資料中..."):
    if upload is not None:
        if upload.name.lower().endswith(".csv"):
            raw = pd.read_csv(upload)
            rename_map = {c: c for c in raw.columns}
            for c in raw.columns:
                s = str(c).strip()
                if s in {"日期", "Date"}:
                    rename_map[c] = "Date"
                elif s in {"開盤", "Open"}:
                    rename_map[c] = "Open"
                elif s in {"高", "High"}:
                    rename_map[c] = "High"
                elif s in {"低", "Low"}:
                    rename_map[c] = "Low"
                elif s in {"收", "Close"}:
                    rename_map[c] = "Close"
            raw = raw.rename(columns=rename_map)
            need = {"Date", "Open", "High", "Low", "Close"}
            if not need.issubset(set(raw.columns)):
                st.error("CSV 欄位需要包含：日期/Date、開盤/Open、高/High、低/Low、收/Close")
                st.stop()
            raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce")
            for col in ["Open", "High", "Low", "Close"]:
                raw[col] = pd.to_numeric(raw[col], errors="coerce")
            raw = raw.dropna(subset=["Date", "Open", "High", "Low", "Close"]).sort_values("Date").reset_index(drop=True)
        else:
            tmp = Path("/tmp") / upload.name
            tmp.write_bytes(upload.getbuffer())
            raw = load_workbook_source(str(tmp))
    else:
        raw = load_workbook_source(str(DEFAULT_XLSX))

daily = compute_indicators(raw)
weekly = make_weekly(raw)

latest = daily.iloc[-1]
prev = daily.iloc[-2] if len(daily) >= 2 else None

st.title("📈 台指期 ATR Dashboard")
st.caption("依你的規則：TR 使用 True Range；P = (昨日高 + 昨日低 + 昨日收) / 3；區間線使用 ATR20 × 0.5 / 1 / 1.5 / 2。")

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("最新日期", latest["Date"].date().isoformat())
m2.metric("收盤", fmt_num(latest["Close"]))
m3.metric("TR", fmt_num(latest["TR"]))
m4.metric("ATR5", fmt_num(latest["ATR5"]))
m5.metric("ATR20", fmt_num(latest["ATR20"]))

st.markdown('<div class="card">', unsafe_allow_html=True)
c1, c2 = st.columns([1.05, 1])
with c1:
    st.subheader("今日交易資訊")
    band = pd.DataFrame(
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
        band,
        use_container_width=True,
        hide_index=True,
        column_config={
            "項目": st.column_config.TextColumn("項目"),
            "數值": st.column_config.NumberColumn("數值", format="%.0f"),
        },
    )
    st.info(f"目前價格位置：{band_position(latest)}")
with c2:
    st.subheader("關鍵摘要")
    if prev is not None:
        st.metric("昨日高低收樞紐 P", fmt_num(latest["P"]), f"昨日高 {fmt_num(prev['High'])} / 低 {fmt_num(prev['Low'])} / 收 {fmt_num(prev['Close'])}")
    st.metric("TR / ATR20", f"{(latest['TR'] / latest['ATR20']):.2f}x" if pd.notna(latest["TR"]) and pd.notna(latest["ATR20"]) and latest["ATR20"] else "-", "相對波動倍率")
    st.metric("H1 / L1", f"{fmt_num(latest['H1.0'])} / {fmt_num(latest['L1.0'])}")
    st.metric("H1.5 / L1.5", f"{fmt_num(latest['H1.5'])} / {fmt_num(latest['L1.5'])}")
    st.metric("H2 / L2", f"{fmt_num(latest['H2.0'])} / {fmt_num(latest['L2.0'])}")
st.markdown('</div>', unsafe_allow_html=True)

left, right = st.columns([1.6, 1])

with left:
    st.subheader("日線 OHLC + ATR20")
    fig = go.Figure()
    add_candlestick(fig, daily.tail(120))
    fig.add_trace(go.Scatter(x=daily["Date"], y=daily["ATR20"], name="ATR20", yaxis="y2", line=dict(width=2)))
    fig.add_trace(go.Scatter(x=daily["Date"], y=daily["ATR5"], name="ATR5", yaxis="y2", line=dict(width=1, dash="dot")))
    fig.update_layout(
        height=560,
        margin=dict(l=10, r=10, t=20, b=10),
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        yaxis=dict(title="Price"),
        yaxis2=dict(title="ATR", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h"),
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("ATR 區間")
    band_df = pd.DataFrame(
        {
            "Band": ["H2.0", "H1.5", "H1.0", "H0.5", "P", "L0.5", "L1.0", "L1.5", "L2.0"],
            "Value": [latest["H2.0"], latest["H1.5"], latest["H1.0"], latest["H0.5"], latest["P"], latest["L0.5"], latest["L1.0"], latest["L1.5"], latest["L2.0"]],
        }
    )
    st.dataframe(
        band_df,
        use_container_width=True,
        hide_index=True,
        column_config={"Value": st.column_config.NumberColumn("Value", format="%.0f")},
    )

    st.subheader("TR / ATR20 分布")
    hist = go.Figure()
    hist.add_trace(go.Histogram(x=daily["TR"], nbinsx=20, name="TR"))
    hist.update_layout(height=280, template="plotly_dark", margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(hist, use_container_width=True)

st.subheader("近 10 日明細")
recent = daily.tail(10).copy()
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

st.subheader("週線版")
w1, w2 = st.columns([1.4, 1])
with w1:
    wfig = go.Figure()
    add_candlestick(wfig, weekly.tail(80))
    wfig.add_trace(go.Scatter(x=weekly["Date"], y=weekly["ATR5"], name="ATR5(週)", yaxis="y2"))
    wfig.add_trace(go.Scatter(x=weekly["Date"], y=weekly["ATR20"], name="ATR20(週)", yaxis="y2"))
    wfig.update_layout(
        height=500,
        margin=dict(l=10, r=10, t=20, b=10),
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        yaxis=dict(title="Price"),
        yaxis2=dict(title="ATR", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h"),
    )
    st.plotly_chart(wfig, use_container_width=True)
with w2:
    st.dataframe(
        weekly.tail(12)[["Date", "Open", "High", "Low", "Close", "TR", "ATR5", "ATR20"]],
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
        },
    )

st.caption("這一版已經照你的規則：P = (昨日高 + 昨日低 + 昨日收) / 3，H/L 以 ATR20 的 0.5 / 1 / 1.5 / 2 倍數計算。")
