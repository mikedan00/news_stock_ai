# 뉴스 이미지 기반 주식 Top30/공시 매칭 분석 시스템

매일 업로드하는 **뉴스 이미지**와 **Top30 종목 Word 파일(.docx)** 을 입력받아 관련 상장사를 추출하고, KOSPI/KOSDAQ 공시·가격·거래량·Top30 패턴을 결합해 최종 추천 후보를 기본 5개, 최대 30개까지 산출하는 Streamlit 앱입니다.

> 투자 판단 보조 도구입니다. 최종 매수·매도 결정은 사용자 책임이며, 본 앱은 금융투자 자문이 아닙니다.

## 핵심 기능

- 뉴스 이미지 OCR: PaddleOCR 우선, 미설치 시 pytesseract/수동 입력 fallback
- Top30 Word 파싱: python-docx로 종목명, 코드, 상승률, 거래대금, 등락률 텍스트 추출
- KOSPI/KOSDAQ 종목 정규화: pykrx 기반 종목명/코드 매핑
- DART 공시 수집: OpenDART API KEY가 있으면 공식 API 사용, 없으면 DART 공개 공시화면 fallback 크롤링
- 주식 휴장일 처리: 입력 날짜가 휴장일이면 직전 영업일 기준으로 분석
- 매칭/랭킹: 뉴스 키워드, Top30 포함 여부, 공시 이벤트, 가격 모멘텀, 거래량 급증, 기술지표 점수 결합
- 장기/단기 판단: 단기 트레이딩 후보와 장기 관심 후보 분리
- LLM 분석: Hugging Face Router(OpenAI 호환 API)로 Gemma 31B/26B 선택 호출
- 최종 보고서: Markdown/HTML 다운로드 지원

## 폴더 구조

```text
news_stock_ai/
  app.py
  requirements.txt
  .env.example
  .streamlit/secrets.toml.example
  src/
    config.py
    ocr.py
    top30_parser.py
    market_data.py
    disclosure.py
    matcher.py
    signals.py
    llm_client.py
    report.py
    utils.py
  samples/
    top30_sample.docx
    sample_news.txt
```

## VS Code 로컬 실행

```bash
cd news_stock_ai
python -m venv .venv
.venv\Scripts\activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

`.env`에 필요한 값을 입력합니다.

```env
HF_TOKEN=hf_xxx
DART_API_KEY=xxxxxxxx  # 선택사항: 없으면 공개화면 fallback 사용
HF_MODEL_31B=google/gemma-4-31B-it:deepinfra
HF_MODEL_26B=google/gemma-4-26B-A4B-it:deepinfra
```

실행:

```bash
streamlit run app.py
```

## Streamlit Cloud 배포

1. GitHub 저장소에 이 폴더를 업로드합니다.
2. Streamlit Cloud에서 `app.py`를 메인 파일로 지정합니다.
3. `Settings > Secrets`에 다음 형식으로 입력합니다.

```toml
HF_TOKEN="hf_xxx"
DART_API_KEY="xxxxxxxx"
HF_MODEL_31B="google/gemma-4-31B-it:deepinfra"
HF_MODEL_26B="google/gemma-4-26B-A4B-it:deepinfra"
```

## 입력 파일 형식

### 뉴스 이미지
- jpg, jpeg, png 지원
- OCR이 실패하면 화면의 “OCR 보정 텍스트”에 직접 붙여넣기 가능

### Top30 Word 파일
다음처럼 자유 형식도 최대한 파싱합니다.

```text
1. 삼성전자 005930 +3.12% 거래대금 1,234억
2. SK하이닉스 000660 +4.21%
3. 한미반도체 +7.8%
```

코드가 없으면 pykrx 종목명 매핑으로 보완합니다.

## 점수 체계

기본 종합점수는 다음 항목을 가중합합니다.

- 뉴스 직접 언급/키워드 관련성
- Top30 포함 및 상승률/거래대금 패턴
- DART 공시 이벤트 강도
- 단기 모멘텀: 5/20일선, 20일 수익률, 거래량 급증, RSI
- 장기 품질: 60/120일 추세, 변동성, 중기 추세 안정성
- LLM 정성 분석 보정

## 주의사항

- OpenDART API KEY가 없으면 DART 공개 공시화면 fallback 크롤링을 시도합니다. DART 화면 구조 변경/차단/네트워크 오류가 있으면 공시 점수는 0점으로 처리하고 앱은 계속 실행됩니다.
- pykrx/FinanceDataReader는 네트워크가 필요한 경우가 많습니다.
- Hugging Face 모델 ID는 실제 사용 가능한 Provider에 따라 달라질 수 있으므로 앱 사이드바에서 수정 가능합니다.
