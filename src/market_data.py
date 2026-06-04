from __future__ import annotations

from datetime import date, timedelta
import pandas as pd
from .utils import yyyymmdd


def get_stock_master(target_date: date | None = None) -> pd.DataFrame:
    """Fetch KOSPI/KOSDAQ stock master using pykrx. Returns empty fallback on failure."""
    rows = []
    try:
        from pykrx import stock  # type: ignore
        dt = yyyymmdd(target_date or date.today())
        for market in ["KOSPI", "KOSDAQ"]:
            tickers = stock.get_market_ticker_list(dt, market=market)
            for code in tickers:
                rows.append({"code": code, "name": stock.get_market_ticker_name(code), "market": market})
    except Exception:
        # Minimal fallback allows demo without network.
        rows = [
            {"code": "005930", "name": "삼성전자", "market": "KOSPI"},
            {"code": "000660", "name": "SK하이닉스", "market": "KOSPI"},
            {"code": "042700", "name": "한미반도체", "market": "KOSPI"},
            {"code": "373220", "name": "LG에너지솔루션", "market": "KOSPI"},
            {"code": "006400", "name": "삼성SDI", "market": "KOSPI"},
            {"code": "035420", "name": "NAVER", "market": "KOSPI"},
            {"code": "035720", "name": "카카오", "market": "KOSPI"},
            {"code": "086520", "name": "에코프로", "market": "KOSDAQ"},
            {"code": "247540", "name": "에코프로비엠", "market": "KOSDAQ"},
        ]
    return pd.DataFrame(rows).drop_duplicates("code")


def previous_trading_day(input_date: date) -> date:
    """Return previous Korean trading day by probing pykrx OHLCV. Weekend fallback if offline."""
    try:
        from pykrx import stock  # type: ignore
        d = input_date
        for _ in range(14):
            df = stock.get_market_ohlcv_by_ticker(yyyymmdd(d), market="KOSPI")
            if df is not None and len(df) > 0:
                return d
            d -= timedelta(days=1)
    except Exception:
        d = input_date
        while d.weekday() >= 5:
            d -= timedelta(days=1)
        return d
    return input_date


def get_ohlcv(code: str, end_date: date, days: int = 180) -> pd.DataFrame:
    start = end_date - timedelta(days=int(days * 1.8))
    try:
        from pykrx import stock  # type: ignore
        df = stock.get_market_ohlcv(yyyymmdd(start), yyyymmdd(end_date), code)
        if df is None or df.empty:
            raise RuntimeError("empty pykrx data")
        df = df.rename(columns={"시가": "open", "고가": "high", "저가": "low", "종가": "close", "거래량": "volume", "거래대금": "value"})
        df.index = pd.to_datetime(df.index)
        return df[[c for c in ["open", "high", "low", "close", "volume", "value"] if c in df.columns]].tail(days)
    except Exception:
        try:
            import FinanceDataReader as fdr  # type: ignore
            df = fdr.DataReader(code, start.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
            if df is None or df.empty:
                raise RuntimeError("empty fdr data")
            df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
            return df[[c for c in ["open", "high", "low", "close", "volume"] if c in df.columns]].tail(days)
        except Exception:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
