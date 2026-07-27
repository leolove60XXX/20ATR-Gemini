from __future__ import annotations

import pandas as pd


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy().sort_values("Date").reset_index(drop=True)

    prev_close = out["Close"].shift(1)
    tr = pd.concat(
        [
            out["High"] - out["Low"],
            (out["High"] - prev_close).abs(),
            (out["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    out["TR"] = tr
    out["ATR5"] = out["TR"].rolling(5).mean()
    out["ATR20"] = out["TR"].rolling(20).mean()
    out["P"] = (out["High"].shift(1) + out["Low"].shift(1) + out["Close"].shift(1)) / 3.0

    for mult, name in [(0.5, "H0.5"), (1.0, "H1.0"), (1.5, "H1.5"), (2.0, "H2.0")]:
        out[name] = out["P"] + out["ATR20"] * mult
    for mult, name in [(0.5, "L0.5"), (1.0, "L1.0"), (1.5, "L1.5"), (2.0, "L2.0")]:
        out[name] = out["P"] - out["ATR20"] * mult

    return out


def band_label(row) -> str:
    if pd.isna(row.get("P")) or pd.isna(row.get("ATR20")):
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
    pts = sorted(pts, key=lambda x: x[1], reverse=True)

    for i in range(len(pts) - 1):
        _, upper = pts[i]
        lower_name, lower = pts[i + 1]
        if upper >= price >= lower:
            return f"{lower_name} ~ {pts[i][0]}"

    if price > pts[0][1]:
        return "高於 H2.0"
    return "低於 L2.0"


def fmt_int(x):
    try:
        if pd.isna(x):
            return "-"
    except Exception:
        pass
    try:
        return f"{float(x):,.0f}"
    except Exception:
        return "-"
