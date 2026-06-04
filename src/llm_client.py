from __future__ import annotations

import json
from openai import OpenAI


def build_prompt(news_text: str, ranked_df, top_n: int) -> str:
    rows = ranked_df.head(top_n).to_dict(orient="records") if ranked_df is not None and not ranked_df.empty else []
    return f"""
너는 한국 주식 뉴스-공시-수급 기반 분석 보조 엔진이다.
다음 데이터를 근거로 최종 추천 후보를 평가하라.

주의:
- 확정적 수익 보장 표현 금지
- 단기 접근/장기 관심/관망을 구분
- 리스크와 확인해야 할 공시를 함께 제시
- 한국어로 간결한 보고서 형태 작성

[오늘 뉴스 OCR 텍스트]
{news_text[:6000]}

[정량 랭킹 후보 JSON]
{json.dumps(rows, ensure_ascii=False, default=str)[:12000]}

출력 형식:
1. 핵심 뉴스 테마
2. 최종 추천 {top_n}개 표: 종목명/코드/구분/근거/리스크
3. 단기 접근 후보와 장기 관심 후보 분리
4. 오늘 추가 확인할 공시/가격 조건
"""


def call_hf_gemma(prompt: str, hf_token: str, router_url: str, model_id: str, temperature: float = 0.2) -> str:
    if not hf_token:
        return "HF_TOKEN이 없어 LLM 분석을 건너뛰었습니다. 사이드바 또는 Streamlit Secrets에 HF_TOKEN을 설정하세요."
    try:
        client = OpenAI(base_url=router_url, api_key=hf_token)
        completion = client.chat.completions.create(
            model=model_id,
            messages=[
                {"role": "system", "content": "당신은 한국 주식시장 뉴스/공시 분석 보조 AI입니다. 투자위험을 명확히 표시합니다."},
                {"role": "user", "content": prompt},
            ],
            temperature=temperature,
            max_tokens=1600,
        )
        return completion.choices[0].message.content or ""
    except Exception as e:
        return f"LLM 호출 실패: {e}\n\n정량 랭킹 결과를 우선 참고하세요."
