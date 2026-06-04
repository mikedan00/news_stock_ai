# 뉴스 이미지 기반 주식 Top30·공시 매칭 분석 시스템 v3 Streamlit Cloud Safe

이 버전은 Streamlit Community Cloud에서 `Error installing requirements`가 나지 않도록 의존성을 경량화한 배포용 버전입니다.

## 핵심 기능

- 뉴스 이미지 업로드 및 OCR 시도
- OCR 실패 시 뉴스 텍스트 직접 입력 가능
- Top30 종목 Word 파일(.docx) 파싱
- 뉴스 ↔ Top30 ↔ 종목 마스터 ↔ DART 공시 매칭
- DART_API_KEY가 없으면 DART 공개 공시화면 fallback 크롤링 시도
- 공시 수집 실패 시에도 앱 중단 없이 공시 점수 0점 처리
- 분석 기준일이 휴장일이면 직전 거래일 기준으로 분석
- 최종 추천 종목 기본 5개, 최대 30개 선택
- Hugging Face Router로 Gemma 31B/26B 선택 호출
- Markdown/HTML/CSV 보고서 다운로드

## Streamlit Cloud 배포용 requirements.txt

`requirements.txt`는 일부러 가볍게 구성했습니다.

```txt
streamlit
pandas
numpy
requests
beautifulsoup4
python-dotenv
python-docx
Pillow
openai
markdown
```

다음 패키지는 Streamlit Cloud에서 설치 실패 또는 런타임 오류 가능성이 있어 기본 requirements.txt에서 제외했습니다.

- `FinanceDataReader` → pip 패키지명은 보통 `finance-datareader`이며, Cloud에서 실패하는 경우가 있음
- `paddleocr`, `paddlepaddle` → 설치가 무겁고 빌드 실패 가능성이 큼
- `pytesseract` → 파이썬 패키지만 설치해도 시스템 tesseract 바이너리가 없으면 OCR 런타임 실패 가능
- `pykrx` → 로컬/서버에서는 유용하지만 Cloud 배포 문제 시 선택 설치 권장
- `lxml` → 빌드 실패 방지를 위해 DART 공개화면 파서는 `html.parser` 사용

로컬 고급 기능을 쓰고 싶으면 다음 명령을 추가로 실행하세요.

```bash
pip install -r requirements-local-full.txt
```

## 로컬 실행

```bash
cd news_stock_ai_v3_streamlit_cloud
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

`.env` 예시:

```env
HF_TOKEN=hf_본인토큰
DART_API_KEY=
HF_MODEL_31B=google/gemma-4-31B-it:deepinfra
HF_MODEL_26B=google/gemma-4-26B-A4B-it:deepinfra
HF_ROUTER_URL=https://router.huggingface.co/v1
```

## Streamlit Cloud 배포 순서

1. GitHub에 이 폴더 전체를 업로드합니다.
2. Streamlit Cloud에서 새 앱을 생성합니다.
3. Main file path는 `app.py`로 지정합니다.
4. App settings → Secrets에 아래를 입력합니다.

```toml
HF_TOKEN = "hf_본인토큰"
DART_API_KEY = ""
HF_MODEL_31B = "google/gemma-4-31B-it:deepinfra"
HF_MODEL_26B = "google/gemma-4-26B-A4B-it:deepinfra"
HF_ROUTER_URL = "https://router.huggingface.co/v1"
```

5. Deploy를 누릅니다.

## 설치 오류가 계속 날 때

Streamlit Cloud의 Manage app → Logs에서 어떤 패키지에서 실패했는지 확인하세요.
이 v3 버전에서는 무거운 OCR/금융 패키지를 기본 설치에서 제거했기 때문에 대부분의 설치 오류가 줄어듭니다.

## DART_API_KEY 없이 쓰는 방식

- 키가 있으면 OpenDART 공식 API 우선 사용
- 키가 없으면 `https://dart.fss.or.kr` 공개 공시목록 화면을 크롤링합니다.
- 공개화면 구조 변경, 접속 차단, 네트워크 오류가 발생해도 앱은 중단되지 않습니다.
- 공시 수집 실패 시 공시 점수는 0점으로 처리하고 뉴스·Top30·가격/룰 기반 분석을 계속합니다.

## 주의

이 앱은 투자 보조 분석 도구입니다. 매수·매도 결정은 공시 원문, 거래정지 여부, 관리종목 여부, 재무 안정성, 유동성, 백테스트를 별도로 확인한 뒤 판단해야 합니다.
