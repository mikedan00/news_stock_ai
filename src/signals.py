from __future__ import annotations

import numpy as np
import pandas as pd
from .utils import clamp


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    ma_up = up.rolling(period).mean()
    ma_down = down.rolling(period).mean().replace(0, np.nan)
    rs = ma_up / ma_down
    return 100 - (100 / (1 + rs))


def analyze_price(df: pd.DataFrame) -> dict:
    if df is None or df.empty or "close" not in df:
        return {
            "short_score": 0.0,
            "long_score": 0.0,
            "rsi": None,
            "momentum_20d": None,
            "volume_ratio": None,
            "signal_text": "가격 데이터 없음",
        }
    data = df.copy()
    close = data["close"].astype(float)
    vol = data["volume"].astype(float) if "volume" in data else pd.Series(index=data.index, data=np.nan)
    ma5 = close.rolling(5).mean()
    ma20 = close.rolling(20).mean()
    ma60 = close.rolling(60).mean()
    ma120 = close.rolling(120).mean()
    r = rsi(close).iloc[-1] if len(close) >= 15 else np.nan
    mom20 = (close.iloc[-1] / close.iloc[-21] - 1) * 100 if len(close) >= 21 and close.iloc[-21] else np.nan
    vol_ratio = vol.iloc[-1] / vol.rolling(20).mean().iloc[-1] if len(vol) >= 20 and vol.rolling(20).mean().iloc[-1] else np.nan

    short = 0.0
    reasons = []
    if len(close) >= 20 and ma5.iloc[-1] > ma20.iloc[-1]:
        short += 15; reasons.append("5일선>20일선")
    if not np.isnan(mom20):
        if 0 < mom20 < 25:
            short += 12; reasons.append(f"20일 모멘텀 {mom20:.1f}%")
        elif mom20 >= 25:
            short += 4; reasons.append("단기 급등 부담")
        elif mom20 < -10:
            short -= 8; reasons.append("20일 약세")
    if not np.isnan(vol_ratio) and vol_ratio >= 1.8:
        short += 12; reasons.append(f"거래량 {vol_ratio:.1f}배")
    if not np.isnan(r):
        if 35 <= r <= 65:
            short += 8; reasons.append(f"RSI 중립 {r:.1f}")
        elif r < 30:
            short += 5; reasons.append(f"RSI 과매도 {r:.1f}")
        elif r > 75:
            short -= 8; reasons.append(f"RSI 과열 {r:.1f}")

    long = 0.0
    if len(close) >= 120 and ma60.iloc[-1] > ma120.iloc[-1]:
        long += 22; reasons.append("60일선>120일선")
    if len(close) >= 60 and close.iloc[-1] > ma60.iloc[-1]:
        long += 12; reasons.append("종가>60일선")
    if not np.isnan(mom20) and -5 <= mom20 <= 20:
        long += 6

    return {
        "short_score": clamp(short, -30, 60),
        "long_score": clamp(long, -30, 60),
        "rsi": None if np.isnan(r) else round(float(r), 2),
        "momentum_20d": None if np.isnan(mom20) else round(float(mom20), 2),
        "volume_ratio": None if np.isnan(vol_ratio) else round(float(vol_ratio), 2),
        "signal_text": ", ".join(reasons) if reasons else "중립",
    }
