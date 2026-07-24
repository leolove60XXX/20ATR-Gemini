import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# 1. 頁面基本設定
st.set_page_config(page_title="台指期日盤分析系統", page_icon="📈", layout="wide")
st.title("📈 台指期日盤分析與樞紐點觀測")

# 2. 讀取並清理資料
@st.cache_data
def load_data():
    df = pd.read_excel("20日均震幅.xlsx")
    
    # 轉換日期格式
    df['日期'] = pd.to_datetime(df['日期'])
    
    # 確保數值欄位為數值型態，並填補空值以利後續轉整數
    numeric_cols = ['開盤價', '收盤價', '最高價', '最低價', '振幅', '20日ATR', '5日ATR', '樞紐點', 'H1', 'L1']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
    return df

try:
    df = load_data()
except Exception as e:
    st.error(f"讀取檔案失敗，請確認 '20日均震幅.xlsx' 是否存在相同目錄下。錯誤訊息: {e}")
    st.stop()

# 3. 側邊欄設定
st.sidebar.header("⚙️ 檢視區間設定")
min_date = df['日期'].min().date()
max_date = df['日期'].max().date()

start_date, end_date = st.sidebar.date_input(
    "選擇日期區間",
    [min_date, max_date],
    min_value=min_date,
    max_value=max_date
)

# 篩選資料
mask = (df['日期'].dt.date >= start_date) & (df['日期'].dt.date <= end_date)
filtered_df = df.loc[mask]

# 4. 顯示最新交易日指標 (轉換為整數並加入千分位符號)
st.subheader("💡 最新交易日摘要")
if not filtered_df.empty:
    latest = filtered_df.iloc[-1]
    col1, col2, col3, col4 = st.columns(4)
    
    col1.metric("收盤價", f"{int(latest['收盤價']):,}")
    col2.metric("日振幅", f"{int(latest['振幅']):,}")
    col3.metric("20日ATR", f"{int(latest['20日ATR']):,}")
    col4.metric("盤型", str(latest['盤型']))

# 5. Plotly 視覺化：K線與樞紐點
st.subheader("📊 走勢與支撐壓力區間")

fig = go.Figure()

# 加入 K 線圖
fig.add_trace(go.Candlestick(
    x=filtered_df['日期'],
    open=filtered_df['開盤價'],
    high=filtered_df['最高價'],
    low=filtered_df['最低價'],
    close=filtered_df['收盤價'],
    name='K線',
    increasing_line_color='red',    # 台股習慣：紅K代表上漲
    decreasing_line_color='green'   # 綠K代表下跌
))

# 疊加樞紐點 (Pivot Point) 與第一層支撐壓力 (H1, L1)
if '樞紐點' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['樞紐點'], mode='lines', name='樞紐點 (Pivot)', line=dict(dash='dot', color='blue')))
if 'H1' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['H1'], mode='lines', name='壓力1 (H1)', line=dict(color='orange', width=1)))
if 'L1' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['L1'], mode='lines', name='支撐1 (L1)', line=dict(color='lightblue', width=1)))

fig.update_layout(
    xaxis_rangeslider_visible=False,
    height=500,
    template="plotly_white",
    hovermode="x unified"
)
st.plotly_chart(fig, use_container_width=True)

# 6. Plotly 視覺化：振幅與 ATR 比較
st.subheader("📉 振幅與 ATR 趨勢")
fig_atr = go.Figure()
fig_atr.add_trace(go.Bar(x=filtered_df['日期'], y=filtered_df['振幅'], name='日振幅', marker_color='lightgray'))
if '20日ATR' in filtered_df.columns:
    fig_atr.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['20日ATR'], mode='lines', name='20日ATR', line=dict(color='orange', width=2)))

fig_atr.update_layout(height=350, template="plotly_white", hovermode="x unified")
st.plotly_chart(fig_atr, use_container_width=True)

# 7. 資料表檢視
st.subheader("📋 詳細數據")
# 整理顯示格式：將日期格式化，針對報價與數值欄位去除小數點並加上千分位
display_df = filtered_df.copy()
display_df['日期'] = display_df['日期'].dt.strftime('%Y-%m-%d')

for col in numeric_cols:
    if col in display_df.columns:
        display_df[col] = display_df[col].apply(lambda x: f"{int(x):,}" if pd.notna(x) else "")

st.dataframe(display_df, use_container_width=True, hide_index=True)
