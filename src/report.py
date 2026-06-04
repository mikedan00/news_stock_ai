from __future__ import annotations

from datetime import date
import pandas as pd
import markdown as md


def make_markdown_report(target_date: date, trading_date: date, news_text: str, ranked: pd.DataFrame, llm_text: str, top_n: int) -> str:
    lines = []
    lines.append(f"# 뉴스 기반 주식 분석 보고서")
    lines.append("")
    lines.append(f"- 입력 기준일: **{target_date}**")
    lines.append(f"- 분석 적용 거래일: **{trading_date}**")
    if target_date != trading_date:
        lines.append(f"- 주식장 휴장/비거래일 가능성으로 **직전 거래일 {trading_date}** 기준 분석")
    lines.append(f"- 최종 추천 종목 수: **{top_n}개**")
    lines.append("")
    lines.append("## 1. 최종 후보 랭킹")
    if ranked is not None and not ranked.empty:
        cols = ["name", "code", "market", "total_score", "view", "match_reason", "disclosures", "signal_text"]
        show = ranked.head(top_n)[[c for c in cols if c in ranked.columns]].copy()
        lines.append(show.to_markdown(index=False))
    else:
        lines.append("후보가 없습니다.")
    lines.append("")
    lines.append("## 2. LLM 정성 분석")
    lines.append(llm_text or "LLM 분석 없음")
    lines.append("")
    lines.append("## 3. OCR 뉴스 텍스트")
    lines.append("```text")
    lines.append((news_text or "")[:8000])
    lines.append("```")
    lines.append("")
    lines.append("## 4. 면책")
    lines.append("본 보고서는 자동 분석 결과이며 금융투자 자문이 아닙니다. 실제 매매 전 공시 원문, 재무제표, 수급, 시장 위험을 별도로 확인하세요.")
    return "\n".join(lines)


def markdown_to_html(markdown_text: str) -> str:
    body = md.markdown(markdown_text, extensions=["tables", "fenced_code"])
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>뉴스 기반 주식 분석 보고서</title>
<style>body{{font-family:Arial,'Noto Sans KR',sans-serif;max-width:1100px;margin:40px auto;line-height:1.55}} table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #ddd;padding:8px}} th{{background:#f5f5f5}} code,pre{{background:#f7f7f7}}</style>
</head><body>{body}</body></html>"""
