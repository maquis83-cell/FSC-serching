import json
import time
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components

from services.cache import clear_all_cache, get_cache, set_cache
from services.exporter import export_to_excel
from services.history import (
    add_to_history,
    clear_history,
    delete_history_entry,
    load_history,
)
from services.ocr import extract_fsc_from_image, is_ocr_available
from services.scraper import FSCNetworkError, FSCServiceUnavailableError, fetch_fsc_data
from services.validator import validate_fsc_code
from utils.logger import log_error, log_lookup

# ─── 페이지 설정 ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="FSC 코드 조회",
    page_icon="🌲",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ─────────────────────────────────────────────────────────────────────
st.markdown(
    """
<style>
    /* 헤더 */
    .fsc-header {
        background: linear-gradient(135deg, #1F6E67 0%, #2d8b82 100%);
        color: white;
        padding: 22px 30px;
        border-radius: 14px;
        margin-bottom: 24px;
        box-shadow: 0 2px 8px rgba(31,110,103,0.18);
    }
    .fsc-header h1 { margin: 0; font-size: 26px; font-weight: 700; }
    .fsc-header p  { margin: 6px 0 0; opacity: 0.88; font-size: 14px; }

    /* 상태 배지 */
    .badge {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.3px;
    }
    .badge-active    { background: #1F6E67; color: #fff; }
    .badge-suspended { background: #7B4F00; color: #fff; }
    .badge-expired   { background: #b85450; color: #fff; }
    .badge-unknown   { background: #666;    color: #fff; }
    .badge-cache     { background: #e0f2f1; color: #1F6E67;
                       border: 1px solid #1F6E67; font-size: 12px; }

    /* 결과 카드 */
    .info-card {
        background: #f8fafb;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .info-label {
        color: #64748b;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        margin-bottom: 5px;
    }
    .info-value {
        color: #1e293b;
        font-size: 15px;
        font-weight: 500;
        word-break: break-word;
    }
    .info-value.empty { color: #94a3b8; font-style: italic; }

    /* 사이드바 */
    [data-testid="stSidebar"] { background-color: #f8fafc; }
    .hist-time { color: #94a3b8; font-size: 11px; margin-top: 2px; }

    /* 기타 */
    .resp-time { color: #94a3b8; font-size: 12px; }
    .divider-sm { margin: 10px 0; border: none; border-top: 1px solid #e2e8f0; }
</style>
""",
    unsafe_allow_html=True,
)

# ─── 세션 상태 초기화 ─────────────────────────────────────────────────────────
_defaults = {
    "lookup_result": None,
    "lookup_fsc_code": "",
    "error_message": "",
    "is_cached": False,
    "response_time_ms": 0,
    "lookup_trigger": None,
    "ocr_result": "",
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ─── 조회 핵심 함수 ───────────────────────────────────────────────────────────
def do_lookup(fsc_code: str) -> None:
    st.session_state.error_message = ""
    st.session_state.lookup_result = None

    validation = validate_fsc_code(fsc_code)
    if not validation.is_valid:
        st.session_state.error_message = validation.error_message
        return

    normalized = validation.normalized_code
    st.session_state.lookup_fsc_code = normalized
    start = time.time()

    # 캐시 확인
    cached = get_cache(normalized)
    if cached:
        elapsed = int((time.time() - start) * 1000)
        st.session_state.lookup_result = cached
        st.session_state.is_cached = True
        st.session_state.response_time_ms = elapsed
        log_lookup(normalized, "success", True, elapsed)
        return

    # FSC DB 조회 (search.fsc.org REST API)
    try:
        parsed = fetch_fsc_data(normalized)
    except FSCServiceUnavailableError as e:
        st.session_state.error_message = (
            "서비스에 일시적인 문제가 발생했습니다. 잠시 후 다시 시도해주세요."
        )
        log_error(normalized, "SERVICE_UNAVAILABLE", str(e), retry_count=3)
        return
    except FSCNetworkError as e:
        st.session_state.error_message = (
            "FSC 데이터베이스에 일시적으로 접근할 수 없습니다. (HTTP 오류)"
        )
        log_error(normalized, "HTTP_ERROR", str(e))
        return
    except Exception as e:
        msg = str(e).lower()
        if "timeout" in msg:
            st.session_state.error_message = (
                "응답 시간이 초과되었습니다. 잠시 후 다시 시도해주세요."
            )
            log_error(normalized, "TIMEOUT", str(e))
        else:
            st.session_state.error_message = "네트워크 연결을 확인해주세요."
            log_error(normalized, "NETWORK_ERROR", str(e))
        return

    if not parsed:
        elapsed = int((time.time() - start) * 1000)
        st.session_state.error_message = (
            "해당 번호는 FSC 데이터베이스에 등록되지 않은 번호입니다."
        )
        log_lookup(normalized, "not_found", False, elapsed)
        return

    parsed["fsc_code"] = normalized
    parsed["fsc_url"] = (
        f"https://search.fsc.org/en/search/?q={normalized}"
    )
    parsed["queried_at"] = datetime.utcnow().isoformat() + "Z"

    set_cache(normalized, parsed)
    add_to_history(
        normalized,
        parsed.get("company_name_en") or parsed.get("company_name_local"),
    )

    elapsed = int((time.time() - start) * 1000)
    st.session_state.lookup_result = parsed
    st.session_state.is_cached = False
    st.session_state.response_time_ms = elapsed
    log_lookup(normalized, "success", False, elapsed)


def _status_badge(status: str | None) -> tuple[str, str, str]:
    """(badge_class, badge_text_ko, icon) 반환"""
    s = (status or "").lower()
    if "active" in s:
        return "badge-active", "유효", "✅"
    if "suspend" in s:
        return "badge-suspended", "정지", "⚠️"
    if s in ("terminated", "expired", "cancelled"):
        return "badge-expired", "만료", "❌"
    return "badge-unknown", status or "Unknown", "❓"


def _card(label: str, value: str | None) -> None:
    val_class = "info-value" if value else "info-value empty"
    display = value or "—"
    st.markdown(
        f'<div class="info-card">'
        f'<div class="info-label">{label}</div>'
        f'<div class="{val_class}">{display}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _clipboard_button(text: str) -> None:
    escaped = json.dumps(text)
    html = f"""
    <button id="cb-btn"
      onclick="(function(){{
        var t={escaped};
        if(navigator.clipboard){{
          navigator.clipboard.writeText(t).then(function(){{
            document.getElementById('cb-btn').textContent='✓ 복사됨!';
            setTimeout(function(){{document.getElementById('cb-btn').textContent='📋 클립보드 복사';}},2000);
          }});
        }}else{{
          var ta=document.createElement('textarea');
          ta.value=t;document.body.appendChild(ta);
          ta.select();document.execCommand('copy');
          document.body.removeChild(ta);
          document.getElementById('cb-btn').textContent='✓ 복사됨!';
          setTimeout(function(){{document.getElementById('cb-btn').textContent='📋 클립보드 복사';}},2000);
        }}
      }})()"
      style="width:100%;padding:8px 0;background:#1F6E67;color:#fff;border:none;
             border-radius:6px;cursor:pointer;font-size:14px;font-weight:600;">
      📋 클립보드 복사
    </button>"""
    components.html(html, height=46)


# ─── 사이드바 ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🌲 FSC 조회 서비스")
    st.divider()

    st.caption("✅ search.fsc.org API 연동 (API Key 불필요)")

    # 조회 이력
    st.markdown("#### 📋 조회 이력")
    history = load_history()

    if not history:
        st.caption("조회 이력이 없습니다.")
    else:
        if st.button("전체 삭제", use_container_width=True, type="secondary"):
            clear_history()
            st.rerun()

        for i, item in enumerate(history[:20]):
            company = item.get("company_name", "")
            queried = item.get("queried_at", "")[:10]
            c1, c2 = st.columns([5, 1])
            with c1:
                label = f"**{item['fsc_code']}**"
                if company:
                    label += f"\n{company[:22]}"
                if st.button(label, key=f"h_{i}", use_container_width=True):
                    st.session_state.lookup_trigger = item["fsc_code"]
                    st.rerun()
            with c2:
                if st.button("✕", key=f"d_{i}", help="이력 삭제"):
                    delete_history_entry(item["fsc_code"])
                    st.rerun()

    st.divider()

    # 관리
    st.markdown("#### 🔧 관리")
    if st.button("캐시 초기화", use_container_width=True):
        n = clear_all_cache()
        st.success(f"{n}개 캐시 삭제됨")

    # 이력 전체 엑셀 내보내기
    if history:
        records = [
            {
                "fsc_code": h["fsc_code"],
                "company_name_en": h.get("company_name", ""),
                "queried_at": h.get("queried_at", ""),
            }
            for h in history
        ]
        xlsx = export_to_excel(records)
        st.download_button(
            "📥 이력 전체 엑셀",
            data=xlsx,
            file_name=f"FSC_이력_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )


# ─── 히스토리 트리거 처리 ─────────────────────────────────────────────────────
if st.session_state.lookup_trigger:
    trigger_code = st.session_state.lookup_trigger
    st.session_state.lookup_trigger = None
    with st.spinner(f"{trigger_code} 조회 중..."):
        do_lookup(trigger_code)


# ─── 헤더 ─────────────────────────────────────────────────────────────────────
st.markdown(
    """
<div class="fsc-header">
    <h1>🌲 FSC 코드 조회 서비스</h1>
    <p>FSC 인증 번호로 업체 인증 정보를 조회합니다 — info.fsc.org 공개 DB 연동</p>
</div>
""",
    unsafe_allow_html=True,
)


# ─── 입력 영역 ────────────────────────────────────────────────────────────────
tab_text, tab_image = st.tabs(["📝 번호 직접 입력", "📷 이미지 업로드 (OCR)"])

with tab_text:
    with st.form("lookup_form", clear_on_submit=False):
        col_input, col_btn = st.columns([5, 1])
        with col_input:
            fsc_input = st.text_input(
                "FSC 번호",
                placeholder="예: FSC-C123456 / C123456 / 123456",
                label_visibility="collapsed",
            )
        with col_btn:
            submitted = st.form_submit_button(
                "조회", type="primary", use_container_width=True
            )

    if submitted:
        if fsc_input.strip():
            with st.spinner("조회 중..."):
                do_lookup(fsc_input.strip())
        else:
            st.warning("FSC 번호를 입력해주세요.")

with tab_image:
    ocr_ok = is_ocr_available()
    if not ocr_ok:
        st.info(
            "OCR 기능을 사용하려면 `pytesseract`와 `Pillow`를 설치하고 "
            "[Tesseract OCR](https://github.com/tesseract-ocr/tesseract)을 시스템에 설치해야 합니다.",
            icon="ℹ️",
        )

    uploaded = st.file_uploader(
        "FSC 마크가 보이는 이미지 업로드",
        type=["jpg", "jpeg", "png", "webp"],
        help="JPG, PNG, WEBP 형식 지원",
    )

    if uploaded:
        col_img, col_ocr = st.columns([1, 1])
        with col_img:
            st.image(uploaded, caption="업로드된 이미지", use_container_width=True)

        with col_ocr:
            if ocr_ok:
                if st.button("🔍 FSC 번호 자동 인식", type="primary"):
                    image_bytes = uploaded.getvalue()
                    with st.spinner("이미지 분석 중..."):
                        extracted = extract_fsc_from_image(image_bytes)
                    if extracted:
                        st.session_state.ocr_result = extracted
                        st.success(f"인식됨: **{extracted}**")
                    else:
                        st.session_state.ocr_result = ""
                        st.warning("번호를 인식하지 못했습니다. 직접 입력해주세요.")

            ocr_code = st.text_input(
                "인식된 번호 (확인/수정 후 조회)",
                value=st.session_state.ocr_result,
                placeholder="FSC-C123456",
            )
            if st.button("이 번호로 조회", type="primary", use_container_width=True):
                if ocr_code.strip():
                    with st.spinner("조회 중..."):
                        do_lookup(ocr_code.strip())
                else:
                    st.warning("번호를 입력해주세요.")


# ─── 오류 메시지 ──────────────────────────────────────────────────────────────
if st.session_state.error_message:
    st.error(st.session_state.error_message, icon="🚨")


# ─── 조회 결과 ────────────────────────────────────────────────────────────────
if st.session_state.lookup_result:
    result = st.session_state.lookup_result
    status = result.get("status") or "Unknown"
    badge_cls, badge_ko, badge_icon = _status_badge(status)
    cached_html = (
        '<span class="badge badge-cache">⚡ 캐시</span>'
        if st.session_state.is_cached
        else ""
    )

    st.markdown(
        f"""
<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:12px 0 18px;">
    <span style="font-size:22px;font-weight:700;color:#1e293b;">
        {result.get('fsc_code','')}
    </span>
    <span class="badge {badge_cls}">{badge_icon} {badge_ko} ({status})</span>
    {cached_html}
    <span class="resp-time">응답: {st.session_state.response_time_ms} ms</span>
</div>
""",
        unsafe_allow_html=True,
    )

    # 정보 카드 2열
    col_l, col_r = st.columns(2)
    with col_l:
        _card("업체명 (현지어)", result.get("company_name_local"))
        _card("국가", result.get("country"))
        _card("인증 시작일", result.get("valid_from"))
    with col_r:
        _card("업체명 (영문)", result.get("company_name_en"))
        _card("인증 범위", result.get("certificate_scope"))
        _card("인증 만료일", result.get("valid_until"))

    _card("인증기관 (CB)", result.get("certifying_body"))

    fsc_url = result.get("fsc_url", "")
    if fsc_url:
        st.markdown(f"🔗 [FSC 공식 사이트 원본 보기]({fsc_url})")

    st.divider()

    # ─── 내보내기 ───────────────────────────────────────────────────────────
    st.markdown("#### 📤 내보내기")
    col_xl, col_cp, col_new = st.columns([1, 1, 1])

    with col_xl:
        xlsx_bytes = export_to_excel([result])
        fname = f"FSC_{result.get('fsc_code','result')}_{datetime.now().strftime('%Y%m%d')}.xlsx"
        st.download_button(
            "📊 엑셀 다운로드",
            data=xlsx_bytes,
            file_name=fname,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    with col_cp:
        copy_text = "\n".join(
            [
                f"FSC 코드: {result.get('fsc_code','')}",
                f"업체명(영문): {result.get('company_name_en') or ''}",
                f"업체명(현지어): {result.get('company_name_local') or ''}",
                f"국가: {result.get('country') or ''}",
                f"인증범위: {result.get('certificate_scope') or ''}",
                f"유효기간: {result.get('valid_from') or ''} ~ {result.get('valid_until') or ''}",
                f"상태: {result.get('status') or ''}",
                f"인증기관: {result.get('certifying_body') or ''}",
                f"조회일시: {result.get('queried_at','')[:19].replace('T',' ')}",
            ]
        )
        _clipboard_button(copy_text)

    with col_new:
        if st.button("🔄 새로운 조회", use_container_width=True, type="secondary"):
            st.session_state.lookup_result = None
            st.session_state.error_message = ""
            st.session_state.lookup_fsc_code = ""
            st.rerun()

    # 텍스트 미리보기 (숨김 가능)
    with st.expander("복사할 텍스트 미리보기"):
        st.code(copy_text, language=None)
