from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

import pandas as pd
import requests

BASE_URLS = [
    "https://www.taifex.com.tw/cht/3/futDailyMarketReport",
    "https://www.bq888.taifex.com.tw/cht/3/futDailyMarketReport",
    "https://www.taifex.com.tw/enl/eng3/futDailyMarketReport",
    "https://www.bq888.taifex.com.tw/enl/eng3/futDailyMarketReport",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}


def _norm_date(d: date) -> str:
    return d.strftime("%Y/%m/%d")


def _parse_report_date(text: str) -> Optional[date]:
    patterns = [
        r"Date[:：]\s*(\d{4})/(\d{2})/(\d{2})",
        r"日期[:：]\s*(\d{4})/(\d{2})/(\d{2})",
        r"Date[:：]\s*(\d{4})-(\d{2})-(\d{2})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            y, mth, dd = map(int, m.groups())
            return date(y, mth, dd)
    return None


def _candidate_urls(target_date: date, contract: str) -> list[tuple[str, str, dict]]:
    dt = _norm_date(target_date)
    dshort = target_date.strftime("%Y%m%d")
    candidates = []
    for base in BASE_URLS:
        candidates.extend(
            [
                (base, "GET", {"queryDate": dt, "commodity_id": contract}),
                (base, "GET", {"date": dt, "commodity_id": contract}),
                (base, "GET", {"queryDate": dshort, "commodity_id": contract}),
                (base, "GET", {"date": dshort, "commodity_id": contract}),
                (base, "GET", {"queryType": "2", "commodity_id": contract, "queryDate": dt}),
                (base, "POST", {"queryDate": dt, "commodity_id": contract, "queryType": "2"}),
                (base, "POST", {"date": dt, "commodity_id": contract, "queryType": "2"}),
            ]
        )
    return candidates


def _pick_trade_row(table: pd.DataFrame, contract: str):
    if table.empty:
        return None

    for _, row in table.iterrows():
        vals = [str(x).strip() for x in row.tolist() if pd.notna(x)]
        if any(v == contract or v.startswith(contract) for v in vals):
            return row

    for _, row in table.iterrows():
        nums = sum(pd.to_numeric(pd.Series(row.tolist()), errors="coerce").notna())
        if nums >= 4:
            return row
    return None


def _extract_ohlc_from_tables(tables: list[pd.DataFrame], contract: str) -> Optional[dict]:
    for tbl in tables:
        if tbl.empty:
            continue

        tbl = tbl.copy()
        tbl.columns = [str(c).strip() for c in tbl.columns]
        row = _pick_trade_row(tbl, contract)
        if row is None:
            continue

        col_map = {}
        for c in tbl.columns:
            n = c.replace(" ", "")
            if any(k in n for k in ["開盤", "Open"]):
                col_map["Open"] = c
            elif any(k in n for k in ["最高", "High"]):
                col_map["High"] = c
            elif any(k in n for k in ["最低", "Low"]):
                col_map["Low"] = c
            elif any(k in n for k in ["最後成交價", "最後", "Last", "Settlement"]):
                col_map["Close"] = c
            elif any(k in n for k in ["到期", "Month", "月份"]):
                col_map["Month"] = c

        try:
            row_dict = row.to_dict()
        except Exception:
            continue

        def get_val(name: str):
            col = col_map.get(name)
            if col is None:
                return None
            return row_dict.get(col)

        month = get_val("Month")
        if month is None:
            for x in row.tolist():
                s = str(x).strip()
                if re.fullmatch(r"\d{6}", s):
                    month = s
                    break
        if month is None:
            continue

        vals = pd.to_numeric(pd.Series([get_val("Open"), get_val("High"), get_val("Low"), get_val("Close")]), errors="coerce").tolist()
        if any(pd.isna(v) for v in vals):
            continue

        return {
            "Month": str(month).strip(),
            "Open": float(vals[0]),
            "High": float(vals[1]),
            "Low": float(vals[2]),
            "Close": float(vals[3]),
        }

    return None


def fetch_report(target_date: date, contract: str = "TX") -> Optional[dict]:
    session = requests.Session()
    for url, method, params in _candidate_urls(target_date, contract):
        try:
            if method == "GET":
                resp = session.get(url, params=params, headers=HEADERS, timeout=20)
            else:
                resp = session.post(url, data=params, headers=HEADERS, timeout=20)
            resp.raise_for_status()

            report_date = _parse_report_date(resp.text)
            if report_date is not None and report_date != target_date:
                continue

            tables = pd.read_html(resp.text)
            parsed = _extract_ohlc_from_tables(tables, contract)
            if parsed is None:
                continue

            parsed["Date"] = pd.to_datetime(target_date)
            parsed["Source"] = url
            return parsed
        except Exception:
            continue

    return None


def fetch_latest(contract: str = "TX") -> Optional[dict]:
    today = date.today()
    for offset in range(0, 7):
        d = today - timedelta(days=offset)
        got = fetch_report(d, contract=contract)
        if got is not None:
            return got
    return None


def fetch_history(start_day: date, end_day: date, contract: str = "TX", max_rows: int = 30) -> pd.DataFrame:
    rows = []
    d = start_day
    while d <= end_day:
        got = fetch_report(d, contract=contract)
        if got is not None:
            rows.append(got)
            if len(rows) >= max_rows:
                break
        d += timedelta(days=1)

    if not rows:
        return pd.DataFrame(columns=["Date", "Month", "Open", "High", "Low", "Close", "Source"])

    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    for c in ["Open", "High", "Low", "Close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["Date", "Open", "High", "Low", "Close"]).sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)
