# Architecture

```mermaid
flowchart LR
A[뉴스 이미지] --> B[OCR]
B --> C[뉴스 텍스트/키워드]
D[Top30 DOCX] --> E[Top30 Parser]
F[KRX/pykrx 종목마스터] --> G[정규화]
H[DART 공시] --> I[공시 이벤트 점수]
C --> J[뉴스-종목 매칭]
E --> J
G --> J
J --> K[가격/거래량/기술지표]
I --> L[종합 스코어]
K --> L
L --> M[Top 5~30 추천]
M --> N[Gemma LLM 정성분석]
N --> O[Markdown/HTML 보고서]
```
