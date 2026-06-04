from __future__ import annotations

from datetime import date, timedelta
import pandas as pd
import streamlit as st

from src.config import AppConfig
from src.ocr import ocr_image
from src.top30_parser import parse_top30_docx
from src.market_data import get_stock_master, previous_trading_day, get_ohlcv
from src.disclosure import fetch_dart_disclosures
from src.matcher import extract_related_stocks, merge_all_scores
from src.signals import analyze_price
from src.llm_client import build_prompt, call_hf_gemma
from src.report import make_markdown_report, markdown_to_html

st.set_page_config(page_title="뉴스 기반 주식 분석", layout="wide")

st.title("📰 뉴스 이미지 기반 주식 Top30·공시 매칭 분석")
st.caption("뉴스 이미지 + Top30 Word + KOSPI/KOSDAQ 공시/가격 데이터를 결합해 단기/장기 후보를 랭킹합니다.")

cfg = AppConfig()

with st.sidebar:
    st.header("설정")
    target_date = st.date_input("분석 기준일", value=date.today())
    top_n = st.slider("최종 추천 종목 수", min_value=5, max_value=30, value=5, step=1)
    model_choice = st.radio("Gemma LLM 선택", ["31B", "26B"], horizontal=True)
    model_id_default = cfg.hf_model_31b if model_choice == "31B" else cfg.hf_model_26b
    model_id = st.text_input("HF Router 모델 ID", value=model_id_default)
    router_url = st.text_input("HF Router URL", value=cfg.hf_router_url)
    hf_token = st.text_input("HF_TOKEN", value=cfg.hf_token, type="password")
    dart_key = st.text_input("DART_API_KEY (선택사항)", value=cfg.dart_api_key, type="password")
    allow_public_dart = st.checkbox("DART_API_KEY 없을 때 공개 공시화면 크롤링 fallback", value=True)
    use_llm = st.checkbox("LLM 정성 분석 실행", value=True)
    price_days = st.slider("가격 데이터 조회 기간", 90, 260, 180, 10)
    st.divider()
    st.caption("DART_API_KEY는 선택사항입니다. 키가 없으면 공개 공시화면 fallback을 시도하며, 실패해도 분석은 계속됩니다.")

col1, col2 = st.columns(2)
with col1:
    news_img = st.file_uploader("1. 오늘의 뉴스 이미지 업로드", type=["png", "jpg", "jpeg"])
with col2:
    top30_file = st.file_uploader("2. Top30 종목 Word 파일 업로드", type=["docx"])

manual_text = st.text_area("OCR 보정 텍스트 / 뉴스 텍스트 직접 입력", height=140, placeholder="OCR이 부정확하면 여기에 뉴스 본문을 붙여넣으세요.")

run = st.button("분석 실행", type="primary", use_container_width=True)

if run:
    trading_date = previous_trading_day(target_date)
    if trading_date != target_date:
        st.warning(f"{target_date}는 비거래일/휴장일일 수 있어 직전 거래일 {trading_date} 기준으로 분석합니다.")

    with st.spinner("KOSPI/KOSDAQ 종목 마스터 로딩 중..."):
        stock_master = get_stock_master(trading_date)
    st.success(f"종목 마스터 {len(stock_master):,}개 로딩 완료")

    news_text = manual_text.strip()
    if news_img is not None and not news_text:
        with st.spinner("뉴스 이미지 OCR 처리 중..."):
            news_text = ocr_image(news_img)
    if not news_text:
        st.error("뉴스 이미지 또는 뉴스 텍스트를 입력하세요.")
        st.stop()

    st.subheader("OCR/뉴스 텍스트")
    st.text_area("추출/입력된 뉴스 텍스트", value=news_text, height=180)

    if top30_file is not None:
        with st.spinner("Top30 Word 파일 파싱 중..."):
            top30_df = parse_top30_docx(top30_file, stock_master)
    else:
        top30_df = pd.DataFrame(columns=["rank", "code", "name", "change_pct", "raw", "market"])
        st.info("Top30 Word 파일이 없으므로 뉴스/공시/가격 기반으로만 분석합니다.")

    if not top30_df.empty:
        st.subheader("Top30 파싱 결과")
        st.dataframe(top30_df, use_container_width=True)

    with st.spinner("뉴스 ↔ 종목 후보 매칭 중..."):
        candidates = extract_related_stocks(news_text, stock_master, top30_df)

    if candidates.empty:
        st.warning("뉴스 텍스트에서 매칭된 종목이 없습니다. OCR 텍스트를 보정하거나 키워드를 더 추가해보세요.")
        st.stop()

    with st.spinner("DART 공시 수집 중..."):
        disclosures = fetch_dart_disclosures(
            dart_key,
            trading_date,
            trading_date,
            stock_master=stock_master,
            allow_public_fallback=allow_public_dart,
        )
    disclosure_status = disclosures.attrs.get("status", "") if disclosures is not None else ""
    if disclosure_status:
        st.caption(f"공시 수집 상태: {disclosure_status}")
    if disclosures is None or disclosures.empty:
        st.info("공시 데이터가 없거나 수집에 실패했습니다. 공시 점수는 0점으로 처리하고 분석을 계속합니다.")

    with st.spinner("가격/거래량/기술지표 분석 중..."):
        price_scores = {}
        # 후보가 너무 많으면 상위 80개만 가격 조회해 속도 보호
        for code in candidates.head(80)["code"].dropna().astype(str):
            dfp = get_ohlcv(code, trading_date, price_days)
            price_scores[code] = analyze_price(dfp)

    ranked = merge_all_scores(candidates, top30_df, disclosures, price_scores)

    st.subheader(f"최종 추천 후보 Top {top_n}")
    show_cols = ["name", "code", "market", "total_score", "view", "news_match_score", "top30_score", "disclosure_score", "short_score", "long_score", "rsi", "momentum_20d", "volume_ratio", "match_reason", "disclosures", "signal_text"]
    st.dataframe(ranked.head(top_n)[[c for c in show_cols if c in ranked.columns]], use_container_width=True)

    st.subheader("전체 후보 랭킹")
    st.dataframe(ranked[[c for c in show_cols if c in ranked.columns]], use_container_width=True)

    llm_text = ""
    if use_llm:
        with st.spinner(f"Hugging Face Gemma {model_choice} 정성 분석 중..."):
            prompt = build_prompt(news_text, ranked, top_n)
            llm_text = call_hf_gemma(prompt, hf_token=hf_token, router_url=router_url, model_id=model_id)
        st.subheader("LLM 정성 분석")
        st.markdown(llm_text)
    else:
        llm_text = "LLM 분석을 실행하지 않았습니다."

    report_md = make_markdown_report(target_date, trading_date, news_text, ranked, llm_text, top_n)
    report_html = markdown_to_html(report_md)

    st.subheader("보고서 다운로드")
    st.download_button("Markdown 보고서 다운로드", report_md, file_name=f"news_stock_report_{trading_date}.md", mime="text/markdown")
    st.download_button("HTML 보고서 다운로드", report_html, file_name=f"news_stock_report_{trading_date}.html", mime="text/html")

    csv = ranked.to_csv(index=False).encode("utf-8-sig")
    st.download_button("랭킹 CSV 다운로드", csv, file_name=f"ranked_candidates_{trading_date}.csv", mime="text/csv")

else:
    st.info("뉴스 이미지와 Top30 Word 파일을 업로드한 뒤 분석 실행을 누르세요. Top30 파일 없이도 뉴스 기반 후보 분석은 가능합니다.")
