from __future__ import annotations

from datetime import date
import requests
import pandas as pd
from .utils import yyyymmdd


def fetch_dart_disclosures(api_key: str, start_date: date, end_date: date, corp_code: str | None = None, page_count: int = 100) -> pd.DataFrame:
    if not api_key:
        return pd.DataFrame(columns=["corp_code", "corp_name", "stock_code", "report_nm", "rcept_dt", "rcept_no", "url"])
    url = "https://opendart.fss.or.kr/api/list.json"
    params = {
        "crtfc_key": api_key,
        "bgn_de": yyyymmdd(start_date),
        "end_de": yyyymmdd(end_date),
        "page_count": page_count,
        "page_no": 1,
    }
    if corp_code:
        params["corp_code"] = corp_code
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        rows = data.get("list", []) or []
        df = pd.DataFrame(rows)
        if df.empty:
            return pd.DataFrame(columns=["corp_code", "corp_name", "stock_code", "report_nm", "rcept_dt", "rcept_no", "url"])
        df["url"] = "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + df.get("rcept_no", "").astype(str)
        keep = [c for c in ["corp_code", "corp_name", "stock_code", "report_nm", "rcept_dt", "rcept_no", "url"] if c in df.columns]
        return df[keep]
    except Exception:
        return pd.DataFrame(columns=["corp_code", "corp_name", "stock_code", "report_nm", "rcept_dt", "rcept_no", "url"])


def disclosure_score(report_name: str) -> tuple[float, str]:
    name = report_name or ""
    strong = ["단일판매", "공급계약", "수주", "영업실적", "잠정실적", "자기주식취득", "주식소각", "합병", "신규시설투자"]
    risk = ["불성실", "횡령", "배임", "관리종목", "감사의견", "소송", "전환사채", "유상증자", "감자"]
    if any(k in name for k in strong):
        return 18.0, "긍정/모멘텀 공시"
    if any(k in name for k in risk):
        return -18.0, "리스크 공시"
    if name:
        return 5.0, "일반 공시"
    return 0.0, "공시 없음"
