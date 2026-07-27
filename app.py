import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path

st.set_page_config(page_title='台指期 ATR Dashboard', page_icon='📈', layout='wide')

DATA_FILE = Path('20日均震幅.xlsx')

st.title('📈 台指期 ATR Dashboard')
st.caption('簡單可視化模板：預設直接讀取你的 Excel；也可上傳新檔替換。')

with st.sidebar:
    st.header('資料來源')
    uploaded = st.file_uploader('上傳 Excel（可選）', type=['xlsx'])
    st.divider()
    sheet_name = st.selectbox('預設分頁', ['日震幅統計', '日波動率', '週震幅統計', '週波動率', '工作表3'])
    st.caption('若檔案內沒有指定分頁，會自動退回第一個可讀分頁。')

@st.cache_data(show_spinner=False)
def read_workbook(file_obj_or_path):
    xl = pd.ExcelFile(file_obj_or_path)
    out = {}
    for name in xl.sheet_names:
        try:
            df = pd.read_excel(file_obj_or_path, sheet_name=name, header=None)
            out[name] = df
        except Exception:
            pass
    return out

source = uploaded if uploaded is not None else DATA_FILE
if uploaded is None and not DATA_FILE.exists():
    st.error('找不到 20日均震幅.xlsx，請把檔案放在 app.py 同一層，或改用上傳。')
    st.stop()

book = read_workbook(source)
if not book:
    st.error('這個 Excel 目前無法讀取。')
    st.stop()

available = list(book.keys())
if sheet_name not in available:
    sheet_name = available[0]

# KPI section based on selected sheet
raw = book[sheet_name].copy()
# Use first non-empty row as header if possible
header_row_idx = None
for i in range(min(len(raw), 10)):
    vals = raw.iloc[i].tolist()
    if sum(pd.notna(v) for v in vals) >= 5:
        header_row_idx = i
        break

if header_row_idx is not None:
    header = raw.iloc[header_row_idx].tolist()
    df = raw.iloc[header_row_idx + 1 :].copy()
    df.columns = [str(x).strip() if pd.notna(x) else f'col_{j+1}' for j, x in enumerate(header)]
else:
    df = raw.copy()
    df.columns = [f'col_{i+1}' for i in range(df.shape[1])]

# Clean repeated index-like rows and all-empty rows
if df.shape[0] > 0:
    df = df.dropna(how='all').reset_index(drop=True)

# Try to identify date / numeric columns for charts
for c in df.columns:
    if str(c).strip() in ['日期', 'Date', 'date', '交易日']:
        df[c] = pd.to_datetime(df[c], errors='coerce')

numeric_df = df.select_dtypes(include='number').copy()

# Try to compute a few metrics from likely columns
possible_num_cols = [c for c in df.columns if c in ['振幅', '20日ATR', '5日ATR', '最高價', '最低價', '收盤價', '開盤價', '開盤', '高', '低', '收']]
latest_date = None
if '日期' in df.columns and df['日期'].notna().any():
    latest_date = df['日期'].dropna().max()
elif 'Date' in df.columns and df['Date'].notna().any():
    latest_date = df['Date'].dropna().max()

k1, k2, k3, k4 = st.columns(4)
k1.metric('工作表', sheet_name)
k2.metric('資料列數', f'{len(df):,}')
k3.metric('數值欄位', f'{numeric_df.shape[1]:,}')
k4.metric('最新日期', latest_date.date().isoformat() if latest_date is not None else 'N/A')

st.divider()

left, right = st.columns([1.35, 1])
with left:
    st.subheader('圖表')
    if not numeric_df.empty:
        # Prefer a few key columns if present
        chart_cols = [c for c in ['振幅', '20日ATR', '5日ATR'] if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        if not chart_cols:
            chart_cols = numeric_df.columns.tolist()[:3]
        chart_data = df[chart_cols].tail(120).copy()
        chart_data.index = range(len(chart_data))
        st.line_chart(chart_data)
    else:
        st.info('這個分頁目前沒有可視化的數值欄位。')

with right:
    st.subheader('最近 10 筆')
    view_cols = [c for c in df.columns if c not in [None, '']][:10]
    st.dataframe(df[view_cols].tail(10), use_container_width=True, height=350)

st.subheader('完整資料')
st.dataframe(df, use_container_width=True, height=420)

st.download_button(
    '下載目前分頁 CSV',
    data=df.to_csv(index=False).encode('utf-8-sig'),
    file_name=f'{sheet_name}.csv',
    mime='text/csv',
)

st.caption('下一步可把這個模板升級成：TAIFEX 自動抓資料 + ATR/TR 計算 + 每日更新。')
