from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Iterable


def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = str(name).strip().upper()
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"\(.*?\)", "", s)
    s = s.replace("㈜", "").replace("주식회사", "")
    return s


def extract_stock_code(text: str) -> str | None:
    m = re.search(r"(?<!\d)(\d{6})(?!\d)", text or "")
    return m.group(1) if m else None


def extract_percent(text: str) -> float | None:
    if not text:
        return None
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", text.replace(",", ""))
    return float(m.group(1)) if m else None


def tokenize_korean_keywords(text: str) -> list[str]:
    text = text or ""
    candidates = re.findall(r"[가-힣A-Za-z0-9][가-힣A-Za-z0-9\-]{1,}", text)
    stop = {"오늘", "뉴스", "기자", "관련", "상승", "하락", "시장", "증시", "억원", "전망", "발표", "정부", "한국", "미국"}
    return [c for c in candidates if c not in stop and len(c) >= 2]


def safe_float(v, default=0.0) -> float:
    try:
        if v is None:
            return default
        return float(str(v).replace(",", ""))
    except Exception:
        return default


def yyyymmdd(dt) -> str:
    if isinstance(dt, str):
        return dt.replace("-", "")[:8]
    return dt.strftime("%Y%m%d")


def to_date(s: str):
    return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))
