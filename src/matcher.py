from __future__ import annotations

import pandas as pd
from difflib import SequenceMatcher
from .utils import normalize_name, tokenize_korean_keywords, clamp
from .disclosure import disclosure_score

SECTOR_KEYWORDS = {
    "반도체": ["삼성전자", "SK하이닉스", "한미반도체", "리노공업", "DB하이텍", "ISC"],
    "HBM": ["SK하이닉스", "삼성전자", "한미반도체", "이오테크닉스"],
    "AI": ["NAVER", "카카오", "삼성전자", "SK하이닉스", "솔트룩스"],
    "배터리": ["LG에너지솔루션", "삼성SDI", "에코프로비엠", "에코프로", "포스코퓨처엠"],
    "전기차": ["현대차", "기아", "LG에너지솔루션", "삼성SDI"],
    "로봇": ["두산로보틱스", "레인보우로보틱스", "로보티즈"],
    "방산": ["한화에어로스페이스", "LIG넥스원", "현대로템", "한국항공우주"],
    "조선": ["HD현대중공업", "한화오션", "삼성중공업"],
    "원전": ["두산에너빌리티", "한전기술", "우리기술"],
    "바이오": ["삼성바이오로직스", "셀트리온", "HLB", "알테오젠"],
}


def extract_related_stocks(news_text: str, stock_master: pd.DataFrame, top30_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    text_norm = normalize_name(news_text)
    keywords = tokenize_korean_keywords(news_text)
    top_codes = set(top30_df.get("code", pd.Series(dtype=str)).dropna().astype(str)) if top30_df is not None else set()
    top_names = set(top30_df.get("name", pd.Series(dtype=str)).map(normalize_name)) if top30_df is not None and not top30_df.empty else set()

    for _, s in stock_master.iterrows():
        name, code, market = str(s.get("name", "")), str(s.get("code", "")), str(s.get("market", ""))
        n = normalize_name(name)
        score = 0.0
        reasons = []
        if n and n in text_norm:
            score += 45; reasons.append("뉴스 직접 언급")
        else:
            # fuzzy for OCR errors
            for kw in keywords:
                sim = SequenceMatcher(None, normalize_name(kw), n).ratio()
                if sim >= 0.82:
                    score += 25; reasons.append(f"OCR 유사매칭:{kw}"); break
        if code in top_codes or n in top_names:
            score += 25; reasons.append("Top30 포함")
        for key, names in SECTOR_KEYWORDS.items():
            if key.upper() in text_norm and any(normalize_name(x) == n for x in names):
                score += 18; reasons.append(f"섹터키워드:{key}")
        if score > 0:
            rows.append({"code": code, "name": name, "market": market, "news_match_score": clamp(score), "match_reason": ", ".join(reasons)})
    return pd.DataFrame(rows).sort_values("news_match_score", ascending=False).reset_index(drop=True) if rows else pd.DataFrame(columns=["code", "name", "market", "news_match_score", "match_reason"])


def merge_all_scores(candidates: pd.DataFrame, top30_df: pd.DataFrame, disclosures: pd.DataFrame, price_scores: dict[str, dict]) -> pd.DataFrame:
    if candidates.empty:
        return candidates
    df = candidates.copy()
    top30 = top30_df.copy() if top30_df is not None else pd.DataFrame()
    if not top30.empty and "code" in top30.columns:
        top30 = top30[[c for c in ["code", "rank", "change_pct", "raw"] if c in top30.columns]].drop_duplicates("code")
        df = df.merge(top30, on="code", how="left")
    else:
        df["rank"] = None; df["change_pct"] = None; df["raw"] = None

    disc_rows = []
    if disclosures is not None and not disclosures.empty and "stock_code" in disclosures.columns:
        for code, g in disclosures.groupby("stock_code"):
            total, labels, names = 0.0, [], []
            for _, r in g.iterrows():
                sc, label = disclosure_score(str(r.get("report_nm", "")))
                total += sc
                labels.append(label); names.append(str(r.get("report_nm", "")))
            disc_rows.append({"code": str(code).zfill(6), "disclosure_score": total, "disclosure_label": "; ".join(sorted(set(labels))), "disclosures": " / ".join(names[:3])})
    disc_df = pd.DataFrame(disc_rows)
    if not disc_df.empty:
        df = df.merge(disc_df, on="code", how="left")
    else:
        df["disclosure_score"] = 0; df["disclosure_label"] = ""; df["disclosures"] = ""

    ps = pd.DataFrame([{"code": k, **v} for k, v in price_scores.items()]) if price_scores else pd.DataFrame()
    if not ps.empty:
        df = df.merge(ps, on="code", how="left")
    else:
        for c in ["short_score", "long_score", "rsi", "momentum_20d", "volume_ratio", "signal_text"]:
            df[c] = None

    df["top30_score"] = df["rank"].apply(lambda r: max(0, 31 - float(r)) if pd.notna(r) else 0)
    df["change_score"] = df["change_pct"].fillna(0).clip(-10, 15) * 1.2
    df["disclosure_score"] = df["disclosure_score"].fillna(0)
    df["short_score"] = df["short_score"].fillna(0)
    df["long_score"] = df["long_score"].fillna(0)
    df["total_score"] = (
        df["news_match_score"].fillna(0) * 0.34
        + df["top30_score"].fillna(0) * 0.18
        + df["change_score"].fillna(0) * 0.10
        + df["disclosure_score"].fillna(0) * 0.14
        + df["short_score"].fillna(0) * 0.13
        + df["long_score"].fillna(0) * 0.11
    ).round(2)
    df["view"] = df.apply(lambda r: "단기 접근" if r["short_score"] >= r["long_score"] + 8 else ("장기 관심" if r["long_score"] >= 18 else "관망/추적"), axis=1)
    return df.sort_values("total_score", ascending=False).reset_index(drop=True)
