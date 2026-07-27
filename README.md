# 台指期 ATR Dashboard

這是一個 Streamlit 範本，直接讀取 `20日均震幅.xlsx` 的 `工作表3` 原始 OHLC 資料，然後重算：

- TR（True Range）
- ATR5
- ATR20
- P = (昨日高 + 昨日低 + 昨日收) / 3
- H0.5 / H1.0 / H1.5 / H2.0
- L0.5 / L1.0 / L1.5 / L2.0

## 本機啟動

```bash
pip install -r requirements.txt
streamlit run app.py
```

## GitHub / Streamlit Cloud

1. 把整個資料夾上傳到 GitHub。
2. 在 Streamlit Cloud 連接該 repository。
3. 啟動檔案選 `app.py`。
4. 若你之後更新 `20日均震幅.xlsx`，網站會自動吃到最新資料。

## 資料格式

預設讀取 Excel 的 `工作表3`，需要有這幾欄：

- 日期
- 開盤
- 高
- 低
- 收

如果上傳 CSV，也支援欄位名稱：
- `Date/Open/High/Low/Close`
- 或 `日期/開盤/高/低/收`
