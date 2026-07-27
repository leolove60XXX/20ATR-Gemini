# 台指期 ATR Dashboard（No Excel）

這版不再讀 Excel，預設直接抓 TAIFEX 官方期貨每日交易行情，然後重算：

- TR（True Range）
- ATR5
- ATR20
- P = (昨日高 + 昨日低 + 昨日收) / 3
- H0.5 / H1.0 / H1.5 / H2.0
- L0.5 / L1.0 / L1.5 / L2.0

## 啟動

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 特色

- 預設不使用 Excel
- 使用 TAIFEX 官方資料做日線 ATR
- 只保留你要的日線版本
- 有本地快取，重新開啟時會先讀快取再嘗試更新
- 若官方資料抓不到，會直接顯示錯誤，不會回到 Excel 模板

## 注意

TAIFEX 官方歷史日資料下載頁的說明標示，日歷史下載回溯上限為 30 天；而且盤後交易的日期歸屬會算到其交易日。  
本版因此使用 30 日回溯快取來維持 ATR20 所需的歷史資料。
