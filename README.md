# 台指期 ATR Dashboard（簡單模板）

## 使用方式

1. 把 `app.py`、`requirements.txt`、`20日均震幅.xlsx` 放在同一資料夾。
2. 安裝套件：
   ```bash
   pip install -r requirements.txt
   ```
3. 執行：
   ```bash
   streamlit run app.py
   ```

## GitHub / Streamlit Cloud

- 把這三個檔案上傳到 GitHub
- 用 Streamlit Community Cloud 連線 repo
- 若要更新資料，只要覆蓋 `20日均震幅.xlsx` 後重新部署或重新上傳
