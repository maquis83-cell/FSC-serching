import time
import urllib.parse

import httpx

from config import MAX_RETRIES, RETRY_INTERVAL, TIMEOUT

SEARCH_BASE = "https://search.fsc.org"
_SESSION_URL = f"{SEARCH_BASE}/en/search/"

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://search.fsc.org/",
}

# FSC API 반환 상태 → 우리 표준 상태
_STATUS_MAP = {
    "valid": "Active",
    "active": "Active",
    "suspended": "Suspended",
    "suspended and blocked": "Suspended",
    "terminated": "Terminated",
    "cancelled": "Terminated",
    "withdrawn": "Terminated",
    "expired": "Terminated",
}


class FSCNetworkError(Exception):
    pass


class FSCServiceUnavailableError(Exception):
    pass


def _extract_cb(certificate_code: str) -> str:
    """'SGSHK-COC-010233' → 'SGSHK' (인증기관 코드)"""
    if certificate_code and "-" in certificate_code:
        return certificate_code.split("-")[0]
    return ""


def _normalize_date(dt_str: str | None) -> str | None:
    """'2011-08-08T00:00:00' → '2011-08-08'"""
    if not dt_str:
        return None
    return dt_str[:10] if len(dt_str) >= 10 else dt_str


def fetch_fsc_data(fsc_code: str) -> dict | None:
    """
    search.fsc.org REST API로 FSC 인증 정보 조회.
    정상 조회 시 dict, 미등록 시 None, 오류 시 예외 발생.
    """
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:

                # 1) 세션 획득 (XSRF 토큰 쿠키)
                client.get(_SESSION_URL, headers=_HEADERS)
                xsrf = urllib.parse.unquote(client.cookies.get("XSRF-TOKEN", ""))

                api_h = {
                    **_HEADERS,
                    "Accept": "application/json",
                    "X-XSRF-TOKEN": xsrf,
                }

                # 2) 검색 (CertificateId + 기본 정보)
                r_search = client.get(
                    f"{SEARCH_BASE}/api/v1/Certification/Search",
                    params={"SearchText": fsc_code, "PageNumber": 1, "PageSize": 1},
                    headers=api_h,
                )
                if r_search.status_code == 404:
                    return None
                r_search.raise_for_status()

                search_body = r_search.json()
                rows = search_body.get("Rows") or []
                if not rows:
                    return None

                row = rows[0]
                cert_id = row["Id"]
                cert_code = row.get("CertificateCode", "")

                # 3) Header (날짜·상태)
                r_hdr = client.get(
                    f"{SEARCH_BASE}/api/v1/Certification/Details/{cert_id}/Header",
                    headers=api_h,
                )
                hdr = r_hdr.json() if r_hdr.status_code == 200 else {}

                # 4) Address (업체명·국가·인증 범위)
                r_addr = client.get(
                    f"{SEARCH_BASE}/api/v1/Certification/Details/{cert_id}/Address",
                    headers=api_h,
                )
                addr = r_addr.json() if r_addr.status_code == 200 else {}

                # 5) 상태 정규화
                raw_status = (
                    row.get("CertifiedStatus") or hdr.get("Status") or ""
                ).lower().strip()
                status = _STATUS_MAP.get(raw_status, row.get("CertifiedStatus") or "Unknown")

                return {
                    "company_name_en": addr.get("OrganizationName") or row.get("Organization"),
                    "company_name_local": addr.get("LocalName") or None,
                    "country": addr.get("Country") or row.get("Country"),
                    "certificate_scope": addr.get("Standards"),
                    "valid_from": _normalize_date(
                        hdr.get("FirstIssueDate") or addr.get("FirstIssueDate")
                    ),
                    "valid_until": _normalize_date(
                        hdr.get("ExpiryDate") or addr.get("ExpiryDate")
                    ),
                    "status": status,
                    "certifying_body": _extract_cb(cert_code) or None,
                    "certificate_code": cert_code,
                }

        except (httpx.TimeoutException, httpx.NetworkError) as e:
            last_error = e
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_INTERVAL * attempt)
        except httpx.HTTPStatusError as e:
            raise FSCNetworkError(f"HTTP {e.response.status_code}") from e

    raise FSCServiceUnavailableError(
        f"재시도 {MAX_RETRIES}회 초과: {last_error}"
    )
