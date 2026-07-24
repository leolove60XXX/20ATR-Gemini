import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import os

# 1. 頁面基本設定
st.set_page_config(page_title="台指期日盤分析系統", page_icon="📈", layout="wide")
st.title("📈 台指期日盤分析與樞紐點觀測")

# 2. 讀取並清理資料 (終極防呆版)
@st.cache_data
def load_data():
    file_name = "20日均震幅.xlsx"
    
    if not os.path.exists(file_name):
        st.error(f"❌ 找不到檔案：{file_name}，請確認是否已上傳至 GitHub 且名稱完全相符。")
        st.stop()
        
    try:
        # 讀取 Excel
        df = pd.read_excel(file_name)
        
        # 【關鍵修正1】：將所有欄位名稱去頭去尾的空白字元
        df.columns = [str(col).strip() for col in df.columns]
        
        # 再次確認有沒有抓到日期欄位，若無則嘗試往下讀一列 (header=1)
        if '日期' not in df.columns:
            df = pd.read_excel(file_name, header=1)
            df.columns = [str(col).strip() for col in df.columns]

        # 如果還是沒有，代表檔案格式真的不符預期，直接報錯
        if '日期' not in df.columns:
            st.error(f"❌ 檔案內找不到「日期」這個欄位。目前的欄位有：{list(df.columns)}")
            st.stop()

        # 【關鍵修正2】：將日期轉換為時間格式，無法轉換的會變成 NaT (Not a Time)
        df['日期'] = pd.to_datetime(df['日期'], errors='coerce')
        
        # 【關鍵修正3】：刪除日期為 NaT 的列 (這會過濾掉檔案下方的文字備註區塊)
        df = df.dropna(subset=['日期'])
        
        # 定義需要轉換為數字的欄位清單
        numeric_cols = ['開盤價', '收盤價', '最高價', '最低價', '振幅', '20日ATR', '5日ATR', '樞紐點', 'H1', 'L1']
        
        for col in numeric_cols:
            if col in df.columns:
                # 強制轉換為數值，非數值轉為 NaN，然後再補上 0
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                
        return df
    
    except Exception as e:
        st.error(f"❌ 讀取 Excel 發生未知錯誤。詳細原因：{e}")
        st.stop()

# 3. 側邊欄設定
st.sidebar.header("⚙️ 檢視區間設定")
min_date = df['日期'].min().date()
max_date = df['日期'].max().date()

# (後續的圖表與顯示程式碼保持不變...)
start_date, end_date = st.sidebar.date_input(
    "選擇日期區間",
    [min_date, max_date],
    min_value=min_date,
    max_value=max_date
)

# 篩選資料
mask = (df['日期'].dt.date >= start_date) & (df['日期'].dt.date <= end_date)
filtered_df = df.loc[mask]

# 4. 顯示最新交易日摘要
st.subheader("💡 最新交易日摘要")
if not filtered_df.empty:
    latest = filtered_df.iloc[-1]
    col1, col2, col3, col4 = st.columns(4)
    
    col1.metric("收盤價", f"{int(latest['收盤價']):,}")
    col2.metric("日振幅", f"{int(latest['振幅']):,}")
    col3.metric("20日ATR", f"{int(latest['20日ATR']):,}" if '20日ATR' in latest else "無")
    col4.metric("盤型", str(latest['盤型']) if '盤型' in latest else "無")

# 5. Plotly 視覺化：K線與樞紐點
st.subheader("📊 走勢與支撐壓力區間")

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=filtered_df['日期'],
    open=filtered_df['開盤價'],
    high=filtered_df['最高價'],
    low=filtered_df['最低價'],
    close=filtered_df['收盤價'],
    name='K線',
    increasing_line_color='red',
    decreasing_line_color='green'
))

if '樞紐點' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['樞紐點'], mode='lines', name='樞紐點 (Pivot)', line=dict(dash='dot', color='blue')))
if 'H1' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['H1'], mode='lines', name='壓力1 (H1)', line=dict(color='orange', width=1)))
if 'L1' in filtered_df.columns:
    fig.add_trace(go.Scatter(x=filtered_df['日期'], y=filtered_df['L1'], mode='lines', name='支撐1 (L1)', line=dict(color='lightblue', width=1)))

fig.update_layout(xaxis_rangeslider_visible=False, height=500, template="plotly_white", hovermode="x unified")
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
display_df = filtered_df.copy()
display_df['日期'] = display_df['日期'].dt.strftime('%Y-%m-%d')

numeric_cols = ['開盤價', '收盤價', '最高價', '最低價', '振幅', '波動度', '20日ATR', '5日ATR', '樞紐點', 'H1', 'H0.5', 'H2', 'L1', 'L0.5', 'L2']
for col in numeric_cols:
    if col in display_df.columns:
        display_df[col] = display_df[col].apply(lambda x: f"{int(x):,}" if pd.notna(x) and str(x).replace('.','',1).isdigit() else x)

st.dataframe(display_df, use_container_width=True, hide_index=True)
