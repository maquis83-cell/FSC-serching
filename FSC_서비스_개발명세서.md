# FSC 코드 조회 서비스 — 코드 에이전트 개발 명세서

> **작성 기준**: 기능 목록 v1.0 + 플로우차트 v1.0  
> **서비스 목적**: FSC 인증 번호를 입력하거나 사진으로 인식시켜 FSC 공개 DB(info.fsc.org)의 업체 인증 정보를 조회·표시  
> **사용 대상**: 내부 업무용  
> **기술 구성**: 룰베이스 + AI 에이전트 + OCR(선택)

---

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [기술 스택 및 아키텍처](#2-기술-스택-및-아키텍처)
3. [플로우차트 기반 처리 흐름](#3-플로우차트-기반-처리-흐름)
4. [기능별 상세 구현 명세](#4-기능별-상세-구현-명세)
5. [데이터 모델](#5-데이터-모델)
6. [API 및 모듈 구조](#6-api-및-모듈-구조)
7. [오류 처리 명세](#7-오류-처리-명세)
8. [비기능 요건](#8-비기능-요건)
9. [구현 우선순위 및 단계](#9-구현-우선순위-및-단계)
10. [체크리스트](#10-체크리스트)

---

## 1. 프로젝트 개요

### 1.1 서비스 설명

종이 패키지에 인쇄된 FSC 인증 마크의 고유 번호(`FSC-C000000` 형식)를 입력하거나 사진으로 업로드하면, FSC 국제 본부 공개 DB에서 해당 인증 업체의 정보를 조회해 화면에 표시하는 내부 업무용 도구.

### 1.2 핵심 사용 시나리오

```
사용자가 FSC 번호를 입력 또는 사진 업로드
  → 번호 형식 검증
  → 캐시 확인 (히트 시 즉시 반환)
  → FSC 공개 DB 조회 (AI 에이전트)
  → 결과 파싱 및 화면 표시
  → 내보내기(엑셀/클립보드) 또는 추가 조회
```

### 1.3 기능 목록 요약

| 카테고리 | 기능명 | 우선순위 | 담당 모듈 |
|---|---|---|---|
| 입력 | FSC 번호 직접 입력 | 필수 | 룰베이스 |
| 입력 | 이미지 업로드 및 OCR 인식 | 권장 | 딥러닝 OCR |
| 입력 | 입력 이력 관리 | 선택 | 룰베이스 |
| 검증 | FSC 번호 형식 검증 | 필수 | 룰베이스 |
| 조회 | FSC 공개 DB 조회 | 필수 | AI 에이전트 |
| 조회 | 조회 결과 데이터 파싱 | 필수 | AI 에이전트 |
| 결과 | 조회 결과 화면 표시 | 필수 | 룰베이스 |
| 결과 | 결과 데이터 내보내기 | 권장 | 룰베이스 |
| 성능 | 응답 속도 최적화 (캐시) | 권장 | 룰베이스 |
| 오류 | 오류 처리 및 안내 | 필수 | 룰베이스 |
| 보안 | 접근 제어 및 로그 | 필수 | 룰베이스 |
| 관리 | 서비스 운영 관리 | 선택 | AI 에이전트 |

---

## 2. 기술 스택 및 아키텍처

### 2.1 권장 기술 스택

| 영역 | 기술 | 비고 |
|---|---|---|
| 백엔드 | Python 3.11+ / FastAPI | 비동기 HTTP 요청 처리 |
| 프론트엔드 | React 또는 단순 HTML+JS | 내부 도구이므로 경량 구성 가능 |
| OCR | Google Cloud Vision API 또는 Tesseract | 이미지 → FSC 번호 추출 |
| 웹 스크래핑 | httpx + BeautifulSoup4 | FSC DB 조회 및 파싱 |
| AI 파싱 | Claude API (claude-sonnet-4-20250514) | HTML 파싱 및 데이터 구조화 |
| 캐시 | Redis 또는 로컬 파일 캐시 | TTL 24시간 |
| 로그 | Python logging + JSON 파일 | 조회 이력 및 오류 로그 |
| 인증 | 간단한 API Key 또는 사내 SSO | 내부 사용자 접근 제어 |
| 내보내기 | openpyxl | 엑셀 파일 생성 |

### 2.2 모듈 구조

```
fsc-lookup/
├── main.py                  # FastAPI 앱 진입점
├── config.py                # 환경변수 및 설정값 관리
├── routers/
│   ├── lookup.py            # 조회 API 엔드포인트
│   └── export.py            # 내보내기 API 엔드포인트
├── services/
│   ├── validator.py         # FSC 번호 형식 검증 (룰베이스)
│   ├── ocr.py               # 이미지 → 번호 추출 (OCR)
│   ├── scraper.py           # FSC DB HTTP 요청 및 HTML 파싱
│   ├── ai_parser.py         # Claude API 기반 데이터 구조화
│   ├── cache.py             # 캐시 읽기/쓰기
│   └── exporter.py          # 엑셀·클립보드 내보내기
├── models/
│   └── schemas.py           # Pydantic 데이터 모델
├── utils/
│   ├── logger.py            # 로그 설정
│   └── exceptions.py        # 커스텀 예외 클래스
├── tests/
│   ├── test_validator.py
│   ├── test_scraper.py
│   └── test_ocr.py
└── requirements.txt
```

---

## 3. 플로우차트 기반 처리 흐름

> 아래 흐름은 플로우차트의 모든 분기를 코드로 구현할 때의 기준입니다.

### 3.1 전체 처리 흐름 (의사 코드)

```
START
│
├─ [입력] 입력 방식 선택
│     ├─ 사진 업로드?
│     │     Yes → OCR 엔진으로 이미지에서 FSC 번호 추출
│     │           → 인식 결과 사용자 확인/수정 UI 제공
│     │     No  → FSC 번호 직접 입력 필드
│     └─ 공통 → 입력값 대문자 변환 + 공백·특수문자 제거
│
├─ [검증] FSC 번호 형식 검증 (정규표현식: ^FSC-C\d{6}$)
│     ├─ 유효? No  → 오류 메시지 표시 → 재입력 유도 → 검증으로 돌아감
│     └─ 유효? Yes → 캐시 확인으로 진행
│
├─ [캐시] 동일 번호 24시간 이내 캐시 존재?
│     ├─ 히트 → 캐시 데이터 즉시 반환 → 결과 표시로 점프
│     └─ 미스 → FSC DB 조회로 진행
│
├─ [조회] FSC 공개 DB 조회 (info.fsc.org — AI 에이전트)
│     ├─ 응답 성공? No  → 재시도 (최대 3회, 간격 1초)
│     │                    ├─ 횟수 초과? Yes → 서비스 오류 안내 + 오류 로그 → END
│     │                    └─ 횟수 초과? No  → DB 조회 재시도
│     └─ 응답 성공? Yes → HTML 파싱 (업체명·인증범위·유효기간·CB 추출)
│
├─ [파싱] 인증 정보 존재?
│     ├─ No  → 미등록 번호 안내 메시지 → END
│     └─ Yes → 결과 캐시 저장 (TTL 24시간) → 결과 화면 표시
│
├─ [표시] 인증 상태에 따른 배지 분기
│     ├─ Active     → 초록 배지
│     ├─ Suspended  → 주황 배지
│     └─ Expired    → 빨강 배지
│
├─ [내보내기] 내보내기 선택?
│     ├─ 엑셀    → 엑셀 파일 생성 후 다운로드
│     ├─ 복사    → 클립보드에 텍스트 복사 + 완료 알림
│     └─ 없음   → 조회 이력 저장 (사용자·시간·번호·결과)
│
└─ [반복] 추가 조회?
      ├─ Yes → 입력 화면으로 복귀
      └─ No  → END
```

### 3.2 분기별 처리 규칙 요약

| 분기 포인트 | 조건 | 처리 |
|---|---|---|
| 입력 방식 | 사진 업로드 여부 | OCR 경로 vs 직접 입력 경로 |
| 형식 검증 | 정규표현식 일치 여부 | 실패 시 재입력 루프 |
| 캐시 히트 | TTL 24h 이내 동일 번호 | 즉시 반환, DB 조회 스킵 |
| DB 응답 | HTTP 상태코드 200 여부 | 최대 3회 재시도 후 오류 처리 |
| 인증 정보 | 파싱 결과 데이터 존재 여부 | 없으면 미등록 안내 |
| 인증 상태 | Active / Suspended / Expired | 색상 배지 분기 |
| 내보내기 | 사용자 선택 | 엑셀 / 클립보드 / 없음 |
| 추가 조회 | 사용자 선택 | 입력 화면 복귀 or 종료 |

---

## 4. 기능별 상세 구현 명세

---

### 4.1 FSC 번호 직접 입력 `[필수 / 룰베이스]`

**목적**: 사용자가 FSC 번호를 텍스트로 입력받는 인터페이스 제공

**구현 요건**

- FSC-C000000 형식의 텍스트 입력 필드를 화면에 제공한다
- 입력값은 실시간으로 형식 유효성을 검사한다 (타이핑 중 즉시 피드백)
- 잘못된 형식 입력 시 입력 필드 하단에 즉시 오류 메시지를 표시한다
- 입력값은 자동으로 대문자로 변환한다 (`fsc-c123456` → `FSC-C123456`)
- 공백 및 하이픈 자동 정규화를 지원한다 (`FSCC123456` → `FSC-C123456`)

**구현 예시 (Python — 전처리 함수)**

```python
import re

def normalize_fsc_code(raw: str) -> str:
    """입력값을 표준 FSC-C000000 형식으로 정규화"""
    s = raw.strip().upper()
    # 공백·특수문자 제거 후 숫자만 추출
    digits = re.sub(r'[^A-Z0-9]', '', s)
    # FSC + C + 6자리 패턴 조합
    match = re.search(r'FSCC(\d{6})', digits)
    if match:
        return f"FSC-C{match.group(1)}"
    return s  # 정규화 불가 시 원본 반환 (검증 단계에서 오류 처리)
```

---

### 4.2 이미지 업로드 및 OCR 인식 `[권장 / 딥러닝 OCR]`

**목적**: 패키지 사진에서 FSC 번호를 자동으로 추출

**구현 요건**

- JPG, PNG, PDF, WEBP 등 주요 이미지 포맷을 지원한다
- OCR 엔진(Google Vision API 또는 Tesseract)으로 이미지 내 FSC 번호를 추출한다
- 추출된 번호는 사용자가 확인하고 수정할 수 있는 UI를 제공한다
- 저화질 이미지(해상도 부족, 기울어짐 등)로 인식 실패 시 수동 입력을 안내한다

**구현 예시 (Python — OCR 서비스)**

```python
import re
from google.cloud import vision  # 또는 pytesseract

def extract_fsc_from_image(image_bytes: bytes) -> str | None:
    """
    이미지에서 FSC 번호 추출
    Returns: 'FSC-C123456' 형태의 문자열 또는 None
    """
    client = vision.ImageAnnotatorClient()
    image = vision.Image(content=image_bytes)
    response = client.text_detection(image=image)
    full_text = response.text_annotations[0].description if response.text_annotations else ""

    # FSC 번호 패턴 탐색
    pattern = r'FSC[-\s]?C[-\s]?(\d{6})'
    match = re.search(pattern, full_text.upper().replace(" ", ""))
    if match:
        return f"FSC-C{match.group(1)}"
    return None  # 인식 실패 → 수동 입력 안내
```

---

### 4.3 입력 이력 관리 `[선택 / 룰베이스]`

**목적**: 반복 조회 편의를 위한 이력 기능

**구현 요건**

- 최근 조회한 FSC 번호 목록을 최대 50건 저장한다
- 이력 목록에서 번호 선택 시 즉시 재조회한다
- 이력 삭제 기능(개별 / 전체)을 제공한다
- 세션 종료 후에도 이력을 유지한다 (localStorage 또는 서버 DB)

**데이터 구조**

```json
{
  "history": [
    {
      "fsc_code": "FSC-C123456",
      "queried_at": "2026-05-15T10:30:00Z",
      "company_name": "Example Co., Ltd."
    }
  ]
}
```

---

### 4.4 FSC 번호 형식 검증 `[필수 / 룰베이스]`

**목적**: 유효하지 않은 번호가 DB 조회로 넘어가지 않도록 사전 차단

**구현 요건**

- `FSC-C` + 정확히 6자리 숫자 패턴을 정규표현식으로 검사한다
- 공백·특수문자 포함 시 자동 제거 후 재검사한다
- 범위 외 번호(000000, 999999 초과 등 존재 불가 패턴)를 사전 차단한다
- 검증 실패 사유를 사용자에게 명확히 안내한다

**구현 예시**

```python
import re
from dataclasses import dataclass

@dataclass
class ValidationResult:
    is_valid: bool
    normalized_code: str
    error_message: str = ""

FSC_PATTERN = re.compile(r'^FSC-C\d{6}$')

def validate_fsc_code(code: str) -> ValidationResult:
    normalized = normalize_fsc_code(code)  # 4.1 참조

    if not FSC_PATTERN.match(normalized):
        return ValidationResult(
            is_valid=False,
            normalized_code=normalized,
            error_message="FSC 번호 형식이 올바르지 않습니다. 형식: FSC-C000000"
        )

    digits = normalized.replace("FSC-C", "")
    if digits == "000000":
        return ValidationResult(
            is_valid=False,
            normalized_code=normalized,
            error_message="존재하지 않는 번호입니다."
        )

    return ValidationResult(is_valid=True, normalized_code=normalized)
```

---

### 4.5 FSC 공개 DB 조회 `[필수 / AI 에이전트]`

**목적**: info.fsc.org에서 인증 업체 정보를 가져오는 핵심 기능

**구현 요건**

- `https://info.fsc.org/certificate.php?licenceCode={FSC_CODE}&lang=en` 에 HTTP GET 요청을 전송한다
- 조회 실패(네트워크 오류·타임아웃) 시 1초 간격으로 최대 3회 재시도한다
- 타임아웃은 5초로 설정한다
- 응답이 없거나 데이터가 없을 경우 `'인증 정보 없음'` 메시지를 표시한다

**구현 예시**

```python
import httpx
import asyncio

FSC_DB_URL = "https://info.fsc.org/certificate.php"
MAX_RETRIES = 3
TIMEOUT = 5.0
RETRY_INTERVAL = 1.0

async def fetch_fsc_page(fsc_code: str) -> str | None:
    """
    FSC DB 페이지 HTML 반환
    실패 시 None 반환
    """
    params = {"licenceCode": fsc_code, "lang": "en"}
    
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.get(FSC_DB_URL, params=params)
                response.raise_for_status()
                return response.text
        except (httpx.TimeoutException, httpx.HTTPError) as e:
            if attempt == MAX_RETRIES:
                # 오류 로그 기록
                log_error(fsc_code, str(e))
                return None
            await asyncio.sleep(RETRY_INTERVAL)
    return None
```

---

### 4.6 조회 결과 데이터 파싱 `[필수 / AI 에이전트]`

**목적**: HTML 응답에서 구조화된 업체 정보를 추출

**추출 대상 필드**

| 필드 | 설명 | 예시 |
|---|---|---|
| `company_name_local` | 현지어 업체명 | 홍길동 포장재 주식회사 |
| `company_name_en` | 영문 업체명 | Hong Kildong Packaging Co., Ltd. |
| `country` | 국가 | South Korea |
| `certificate_scope` | 인증 범위(제품 카테고리) | Paper and Paperboard |
| `valid_from` | 인증 시작일 | 2024-01-01 |
| `valid_until` | 인증 만료일 | 2026-12-31 |
| `status` | 인증 상태 | Active / Suspended / Terminated |
| `certifying_body` | 인증기관(CB) | Bureau Veritas |
| `fsc_url` | 원본 페이지 URL | https://info.fsc.org/... |

**구현 예시 (Claude API 활용 파싱)**

```python
import anthropic
import json

async def parse_fsc_html(html: str, fsc_code: str) -> dict | None:
    """
    Claude API로 HTML에서 FSC 업체 정보 추출
    """
    client = anthropic.Anthropic()
    
    prompt = f"""
다음 HTML은 FSC 인증 DB 조회 결과입니다.
아래 필드를 JSON 형식으로 추출해주세요. 값이 없으면 null로 표기.
필드: company_name_local, company_name_en, country, certificate_scope,
      valid_from, valid_until, status, certifying_body

HTML:
{html[:8000]}

JSON만 출력하고 다른 텍스트는 포함하지 마세요.
"""
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    try:
        return json.loads(response.content[0].text)
    except (json.JSONDecodeError, IndexError):
        return None
```

---

### 4.7 조회 결과 화면 표시 `[필수 / 룰베이스]`

**목적**: 파싱된 업체 정보를 사용자에게 명확히 표시

**구현 요건**

- 업체명·국가·인증범위·유효기간을 카드 형태로 표시한다
- 인증 상태를 색상 배지로 구분한다

| 상태 | 배지 색상 | 표시 텍스트 |
|---|---|---|
| Active | 초록 `#1F6E67` | 유효 |
| Suspended | 주황 `#7B4F00` | 정지 |
| Expired / Terminated | 빨강 `#b85450` | 만료 |

- FSC 공식 사이트 원본 페이지 링크를 제공한다
- 모바일 환경에서도 가독성 있는 반응형 레이아웃을 지원한다

---

### 4.8 결과 데이터 내보내기 `[권장 / 룰베이스]`

**목적**: 조회 결과를 외부 파일로 저장하거나 공유

**구현 요건**

- 단건 조회 결과를 엑셀(.xlsx) 파일로 다운로드한다
- 여러 건의 조회 이력을 일괄 엑셀 저장한다
- 복사 버튼으로 클립보드에 텍스트를 복사한다
- 인쇄 최적화 레이아웃(CSS `@media print`)을 지원한다

**엑셀 출력 컬럼**

```
No. | FSC 번호 | 업체명(현지어) | 업체명(영문) | 국가 | 인증범위 | 유효기간 | 상태 | 인증기관 | 조회일시
```

---

### 4.9 응답 속도 최적화 `[권장 / 룰베이스]`

**목적**: 반복 조회 시 빠른 응답 및 FSC 서버 부하 최소화

**구현 요건**

- 동일 번호 재조회 시 캐시 결과를 즉시 반환한다
- 캐시 유효기간은 24시간으로 설정한다 (FSC 인증 갱신 주기 고려)
- 조회 중 로딩 인디케이터(스피너)를 표시한다
- 타임아웃 5초 초과 시 사용자에게 알림을 표시한다

**캐시 키 설계**

```
캐시 키: fsc_lookup:{FSC_CODE}
예:      fsc_lookup:FSC-C123456
TTL:     86400초 (24시간)
```

---

### 4.10 오류 처리 및 안내 `[필수 / 룰베이스]`

**목적**: 모든 예외 상황에서 사용자에게 명확한 안내 제공

**오류 유형별 처리**

| 오류 유형 | 사용자 메시지 | 로그 기록 |
|---|---|---|
| 잘못된 형식 | "FSC 번호 형식이 올바르지 않습니다. 예: FSC-C123456" | 불필요 |
| 네트워크 오류 | "네트워크 연결을 확인해주세요." | 필수 |
| FSC 서버 오류 | "FSC 데이터베이스에 일시적으로 접근할 수 없습니다." | 필수 |
| 타임아웃 | "응답 시간이 초과되었습니다. 잠시 후 다시 시도해주세요." | 필수 |
| 미등록 번호 | "해당 번호는 FSC 데이터베이스에 등록되지 않은 번호입니다." | 선택 |
| 재시도 횟수 초과 | "서비스에 일시적인 문제가 발생했습니다. 관리자에게 문의해주세요." | 필수 |

**오류 로그 형식**

```json
{
  "timestamp": "2026-05-15T10:30:00Z",
  "fsc_code": "FSC-C123456",
  "error_code": "TIMEOUT",
  "error_message": "httpx.TimeoutException after 5.0s",
  "retry_count": 3,
  "user_id": "user_001"
}
```

---

### 4.11 접근 제어 및 로그 `[필수 / 룰베이스]`

**목적**: 내부 사용자만 서비스에 접근하도록 제한하고 이력 보관

**구현 요건**

- 내부 사용자 인증 후 서비스에 접근을 허용한다 (API Key 또는 사내 SSO)
- 비인가 접근 시 차단하고 로그를 기록한다
- 조회 이력 로그를 보관한다 (사용자·시간·번호)
- 개인정보 미수집 원칙을 준수한다 (조회 번호와 내부 사용자 ID만 기록)

**조회 이력 로그 형식**

```json
{
  "timestamp": "2026-05-15T10:30:00Z",
  "user_id": "user_001",
  "fsc_code": "FSC-C123456",
  "result_status": "success",
  "cache_hit": false,
  "response_time_ms": 1240
}
```

---

### 4.12 서비스 운영 관리 `[선택 / AI 에이전트]`

**목적**: 서비스 설정 변경 및 운영 모니터링

**구현 요건**

- FSC DB URL·파싱 패턴을 설정 파일(config.yaml 또는 .env)로 관리한다
- 캐시 수동 초기화 기능을 관리자 페이지에서 제공한다
- 조회 통계 대시보드를 제공한다 (일별·번호별 조회 수)
- FSC 사이트 구조 변경 시 파싱 규칙을 코드 수정 없이 업데이트할 수 있는 구조로 설계한다

**설정 파일 예시 (config.yaml)**

```yaml
fsc_db:
  base_url: "https://info.fsc.org/certificate.php"
  timeout: 5
  max_retries: 3
  retry_interval: 1

cache:
  ttl_hours: 24
  max_entries: 10000

ocr:
  enabled: true
  provider: "google_vision"  # google_vision | tesseract

logging:
  level: "INFO"
  log_dir: "./logs"
```

---

## 5. 데이터 모델

```python
from pydantic import BaseModel
from datetime import datetime
from enum import Enum

class CertificateStatus(str, Enum):
    ACTIVE = "Active"
    SUSPENDED = "Suspended"
    TERMINATED = "Terminated"
    UNKNOWN = "Unknown"

class FSCCertificate(BaseModel):
    fsc_code: str                          # FSC-C123456
    company_name_local: str | None         # 현지어 업체명
    company_name_en: str | None            # 영문 업체명
    country: str | None                    # 국가
    certificate_scope: str | None          # 인증 범위
    valid_from: str | None                 # 인증 시작일 (YYYY-MM-DD)
    valid_until: str | None                # 인증 만료일 (YYYY-MM-DD)
    status: CertificateStatus              # 인증 상태
    certifying_body: str | None            # 인증기관(CB)
    fsc_url: str | None                    # 원본 페이지 URL
    cached: bool = False                   # 캐시 데이터 여부
    queried_at: datetime                   # 조회 시각

class LookupRequest(BaseModel):
    fsc_code: str                          # 검증 전 입력값

class LookupResponse(BaseModel):
    success: bool
    data: FSCCertificate | None
    error_message: str | None
    response_time_ms: int
```

---

## 6. API 및 모듈 구조

### 6.1 REST API 엔드포인트

| Method | Endpoint | 설명 |
|---|---|---|
| `POST` | `/api/lookup` | FSC 번호 조회 (메인) |
| `GET` | `/api/history` | 조회 이력 목록 |
| `DELETE` | `/api/history/{id}` | 이력 개별 삭제 |
| `DELETE` | `/api/history` | 이력 전체 삭제 |
| `POST` | `/api/export/excel` | 엑셀 내보내기 |
| `DELETE` | `/api/admin/cache` | 캐시 초기화 (관리자) |
| `GET` | `/api/admin/stats` | 조회 통계 (관리자) |

### 6.2 POST /api/lookup 상세

**Request**
```json
{
  "fsc_code": "FSC-C123456"
}
```

**Response (성공)**
```json
{
  "success": true,
  "data": {
    "fsc_code": "FSC-C123456",
    "company_name_local": "홍길동 포장재 주식회사",
    "company_name_en": "Hong Kildong Packaging Co., Ltd.",
    "country": "South Korea",
    "certificate_scope": "Paper and Paperboard",
    "valid_from": "2024-01-01",
    "valid_until": "2026-12-31",
    "status": "Active",
    "certifying_body": "Bureau Veritas",
    "fsc_url": "https://info.fsc.org/certificate.php?licenceCode=FSC-C123456",
    "cached": false,
    "queried_at": "2026-05-15T10:30:00Z"
  },
  "error_message": null,
  "response_time_ms": 1240
}
```

**Response (오류)**
```json
{
  "success": false,
  "data": null,
  "error_message": "해당 번호는 FSC 데이터베이스에 등록되지 않은 번호입니다.",
  "response_time_ms": 980
}
```

---

## 7. 오류 처리 명세

### 7.1 커스텀 예외 클래스

```python
class FSCValidationError(Exception):
    """번호 형식 오류"""

class FSCNetworkError(Exception):
    """네트워크/타임아웃 오류"""

class FSCParseError(Exception):
    """HTML 파싱 오류"""

class FSCNotFoundError(Exception):
    """미등록 번호"""

class FSCServiceUnavailableError(Exception):
    """재시도 횟수 초과"""
```

### 7.2 재시도 로직

```python
async def fetch_with_retry(fsc_code: str) -> str:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return await fetch_fsc_page(fsc_code)
        except (httpx.TimeoutException, httpx.NetworkError):
            if attempt == MAX_RETRIES:
                raise FSCServiceUnavailableError(f"재시도 {MAX_RETRIES}회 초과")
            await asyncio.sleep(RETRY_INTERVAL * attempt)  # 지수 백오프
```

---

## 8. 비기능 요건

| 항목 | 요건 |
|---|---|
| 응답시간 | 캐시 히트: 200ms 이내 / DB 조회: 5초 이내 |
| 재시도 | 최대 3회, 1초 간격 |
| 캐시 TTL | 24시간 |
| 이력 보관 | 최근 50건 (사용자별) |
| 로그 보관 | 90일 |
| 지원 이미지 포맷 | JPG, PNG, PDF, WEBP |
| 반응형 지원 | 모바일 및 데스크탑 |
| 인증 | 내부 사용자 인증 필수 |
| 개인정보 | 사용자 ID + 조회 번호만 기록 |

---

## 9. 구현 우선순위 및 단계

### Phase 1 — 필수 기능 (MVP)

- [ ] FSC 번호 직접 입력 및 정규화
- [ ] FSC 번호 형식 검증 (룰베이스)
- [ ] FSC 공개 DB HTTP 조회 (재시도 포함)
- [ ] HTML 파싱 및 데이터 구조화 (Claude API)
- [ ] 결과 화면 표시 (상태 배지 포함)
- [ ] 기본 오류 처리 및 메시지
- [ ] 접근 제어 (API Key)

### Phase 2 — 권장 기능

- [ ] 캐시 구현 (Redis 또는 파일 캐시, TTL 24h)
- [ ] 이미지 업로드 및 OCR 인식
- [ ] 엑셀 내보내기 및 클립보드 복사
- [ ] 조회 이력 저장 및 표시
- [ ] 로딩 인디케이터 및 타임아웃 알림

### Phase 3 — 선택 기능

- [ ] 이력 관리 UI (삭제, 재조회)
- [ ] 관리자 대시보드 (통계, 캐시 초기화)
- [ ] 설정 파일 기반 운영 관리
- [ ] 인쇄 최적화 레이아웃

---

## 10. 체크리스트

### 개발 완료 기준

- [ ] `^FSC-C\d{6}$` 정규표현식 검증 통과
- [ ] 재시도 3회 후 오류 처리 확인
- [ ] 캐시 TTL 24시간 동작 확인
- [ ] Active / Suspended / Expired 상태 배지 분기 확인
- [ ] 미등록 번호 조회 시 안내 메시지 표시 확인
- [ ] 오류 로그 JSON 파일 기록 확인
- [ ] 엑셀 다운로드 파일 열림 확인
- [ ] 인증되지 않은 접근 차단 확인
- [ ] 모바일 레이아웃 깨짐 없음 확인
- [ ] OCR 인식 실패 시 수동 입력 안내 표시 확인

---

*본 명세서는 기능 목록 v1.0 및 플로우차트 v1.0을 기준으로 작성되었습니다.*  
*FSC DB 구조 변경 시 `services/scraper.py` 및 `services/ai_parser.py`의 파싱 로직을 업데이트해야 합니다.*
