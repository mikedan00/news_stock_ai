from __future__ import annotations

from datetime import date
import re
from typing import Iterable

import pandas as pd
import requests
from bs4 import BeautifulSoup

from .utils import yyyymmdd, normalize_name

DISCLOSURE_COLUMNS = [
    "corp_code", "corp_name", "stock_code", "report_nm", "rcept_dt",
    "rcept_no", "url", "source", "fetch_status"
]


def _empty(status: str = "") -> pd.DataFrame:
    df = pd.DataFrame(columns=DISCLOSURE_COLUMNS)
    if status:
        df.attrs["status"] = status
    return df


def _request_get(url: str, *, params: dict | None = None, timeout: int = 15) -> requests.Response:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://dart.fss.or.kr/",
    }
    return requests.get(url, params=params, headers=headers, timeout=timeout)


def fetch_opendart_api(
    api_key: str,
    start_date: date,
    end_date: date,
    corp_code: str | None = None,
    page_count: int = 100,
) -> pd.DataFrame:
    """OpenDART 공식 API 방식. API KEY가 없거나 실패하면 빈 DataFrame을 반환한다."""
    if not api_key:
        return _empty("OpenDART API KEY 없음")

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
            return _empty(f"OpenDART API 결과 없음: {data.get('message', '')}")
        df["url"] = "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + df.get("rcept_no", "").astype(str)
        df["source"] = "OpenDART API"
        df["fetch_status"] = "ok"
        for col in DISCLOSURE_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df[DISCLOSURE_COLUMNS].drop_duplicates(subset=["rcept_no", "report_nm"], keep="first")
    except Exception as e:
        return _empty(f"OpenDART API 실패: {type(e).__name__}: {e}")


def _extract_public_rows(html: str, selected_date: date, source_name: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict] = []
    seen: set[str] = set()

    for a in soup.select('a[href*="rcpNo="]'):
        href = a.get("href", "")
        m = re.search(r"rcpNo=(\d+)", href)
        if not m:
            continue
        rcp_no = m.group(1)
        if rcp_no in seen:
            continue
        seen.add(rcp_no)

        report_nm = " ".join(a.get_text(" ", strip=True).split())
        tr = a.find_parent("tr")
        cells = [" ".join(td.get_text(" ", strip=True).split()) for td in tr.find_all("td")] if tr else []

        corp_name = ""
        if tr:
            # DART 공시목록은 보통 회사명이 별도 td 또는 회사 링크에 들어있다.
            corp_links = tr.select('a[href*="corp"], a[href*="crp"], a[href*="dsae001"]')
            corp_candidates = [" ".join(x.get_text(" ", strip=True).split()) for x in corp_links]
            corp_candidates = [x for x in corp_candidates if x and x != report_nm and not x.isdigit()]
            if corp_candidates:
                corp_name = corp_candidates[0]

        if not corp_name and cells:
            # 일반적으로 [시간, 회사명, 보고서명, 제출인] 구조가 많다. 구조 변경에 대비해 보고서명이 아닌 짧은 셀을 후보로 둔다.
            for cell in cells[:4]:
                if cell and cell != report_nm and not re.match(r"^\d{2}:\d{2}$", cell):
                    corp_name = cell
                    break

        rows.append({
            "corp_code": "",
            "corp_name": corp_name,
            "stock_code": "",
            "report_nm": report_nm,
            "rcept_dt": yyyymmdd(selected_date),
            "rcept_no": rcp_no,
            "url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcp_no}",
            "source": source_name,
            "fetch_status": "ok",
        })
    return rows


def fetch_dart_public_web(start_date: date, end_date: date | None = None, max_rows: int = 300) -> pd.DataFrame:
    """API KEY 없이 DART 공개 공시목록 화면을 읽는 fallback 수집기.

    DART 화면 구조가 바뀌면 실패할 수 있으므로, 절대 앱을 중단하지 않고 빈 결과와 status만 반환한다.
    """
    selected_date = start_date
    date_dot = selected_date.strftime("%Y.%m.%d")
    endpoints: Iterable[tuple[str, str]] = [
        ("전체공시", "https://dart.fss.or.kr/dsac001/mainAll.do"),
        ("유가증권", "https://dart.fss.or.kr/dsac001/mainK.do"),
        ("코스닥", "https://dart.fss.or.kr/dsac001/mainN.do"),
    ]
    params_variants = [
        {"selectDate": date_dot, "mdayCnt": "0", "sort": "date", "series": "desc"},
        {"selectDate": date_dot},
        {},
    ]

    all_rows: list[dict] = []
    statuses: list[str] = []
    for source_name, url in endpoints:
        for params in params_variants:
            try:
                r = _request_get(url, params=params, timeout=15)
                if r.status_code != 200:
                    statuses.append(f"{source_name} HTTP {r.status_code}")
                    continue
                rows = _extract_public_rows(r.text, selected_date, f"DART Web:{source_name}")
                if rows:
                    all_rows.extend(rows)
                    break
            except Exception as e:
                statuses.append(f"{source_name} 실패: {type(e).__name__}")
                continue

    if not all_rows:
        return _empty("DART 공개화면 수집 결과 없음 / " + " | ".join(statuses[:5]))

    df = pd.DataFrame(all_rows)
    df = df.drop_duplicates(subset=["rcept_no", "report_nm"], keep="first").head(max_rows)
    for col in DISCLOSURE_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df = df[DISCLOSURE_COLUMNS]
    df.attrs["status"] = f"DART 공개화면 수집 {len(df)}건"
    return df


def enrich_disclosure_stock_codes(disclosures: pd.DataFrame, stock_master: pd.DataFrame | None = None) -> pd.DataFrame:
    if disclosures is None or disclosures.empty:
        return disclosures if disclosures is not None else _empty()
    df = disclosures.copy()
    if "stock_code" not in df.columns:
        df["stock_code"] = ""
    df["stock_code"] = df["stock_code"].fillna("").astype(str).str.zfill(6).replace("000000", "")

    if stock_master is None or stock_master.empty or "name" not in stock_master.columns:
        return df

    master = stock_master.copy()
    master["_norm_name"] = master["name"].map(normalize_name)
    code_map = dict(zip(master["_norm_name"], master["code"].astype(str).str.zfill(6)))

    def fill_code(row: pd.Series) -> str:
        code = str(row.get("stock_code", "") or "").strip()
        if code and code != "000000":
            return code.zfill(6)
        corp = normalize_name(str(row.get("corp_name", "") or ""))
        if corp in code_map:
            return code_map[corp]
        # DART 회사명에 시장구분/괄호/공백이 섞이는 경우 부분 매칭 보정
        for n, c in code_map.items():
            if n and corp and (n in corp or corp in n):
                return c
        return ""

    df["stock_code"] = df.apply(fill_code, axis=1)
    return df


def fetch_dart_disclosures(
    api_key: str,
    start_date: date,
    end_date: date,
    corp_code: str | None = None,
    page_count: int = 100,
    stock_master: pd.DataFrame | None = None,
    allow_public_fallback: bool = True,
) -> pd.DataFrame:
    """공시 통합 수집 함수.

    1) DART_API_KEY가 있으면 OpenDART 공식 API를 우선 사용
    2) 키가 없거나 API 결과가 비어 있으면 DART 공개 웹 화면을 안전하게 fallback 크롤링
    3) 어떤 단계가 실패해도 Streamlit 앱이 죽지 않도록 빈 DataFrame을 반환
    """
    api_df = fetch_opendart_api(api_key, start_date, end_date, corp_code=corp_code, page_count=page_count)
    if api_df is not None and not api_df.empty:
        return enrich_disclosure_stock_codes(api_df, stock_master)

    if not allow_public_fallback:
        return api_df

    web_df = fetch_dart_public_web(start_date, end_date)
    web_df = enrich_disclosure_stock_codes(web_df, stock_master)
    if web_df is not None and not web_df.empty:
        prev_status = api_df.attrs.get("status", "") if api_df is not None else ""
        web_df.attrs["status"] = (prev_status + " → " if prev_status else "") + web_df.attrs.get("status", "DART 공개화면 fallback 사용")
        return web_df

    status = "공시 수집 결과 없음"
    if api_df is not None and api_df.attrs.get("status"):
        status += f" / API: {api_df.attrs.get('status')}"
    if web_df is not None and web_df.attrs.get("status"):
        status += f" / WEB: {web_df.attrs.get('status')}"
    return _empty(status)


def disclosure_score(report_name: str) -> tuple[float, str]:
    name = report_name or ""
    strong = ["단일판매", "공급계약", "수주", "영업실적", "잠정실적", "자기주식취득", "주식소각", "합병", "신규시설투자", "무상증자", "배당", "특허권"]
    risk = ["불성실", "횡령", "배임", "관리종목", "감사의견", "소송", "전환사채", "유상증자", "감자", "상장폐지", "거래정지", "회생절차"]
    if any(k in name for k in strong):
        return 18.0, "긍정/모멘텀 공시"
    if any(k in name for k in risk):
        return -18.0, "리스크 공시"
    if name:
        return 5.0, "일반 공시"
    return 0.0, "공시 없음"
