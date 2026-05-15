import json
import os
import re

from bs4 import BeautifulSoup
from openai import OpenAI

from config import GPT_MODEL


def _extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


def parse_fsc_html(html: str, fsc_code: str) -> dict | None:
    """ChatGPT API로 HTML에서 FSC 인증 정보 추출. 미등록 시 None 반환."""
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다.")

    text_content = _extract_text(html)

    if len(text_content.strip()) < 100:
        return None

    client = OpenAI(api_key=api_key)

    system_prompt = (
        "You are an HTML content parser specialized in extracting FSC certificate "
        "information from FSC database pages. Extract only what's explicitly stated. "
        "Always respond with valid JSON only, no extra text."
    )

    user_prompt = f"""다음 텍스트는 FSC 인증 DB({fsc_code}) 조회 결과 페이지에서 추출한 내용입니다.
아래 필드를 JSON 형식으로 추출해주세요. 값이 없으면 null로 표기.
인증 정보가 없거나 미등록 번호인 경우 {{"not_found": true}}를 반환하세요.

필드:
- company_name_local: 현지어 업체명
- company_name_en: 영문 업체명
- country: 국가
- certificate_scope: 인증 범위/제품 카테고리
- valid_from: 인증 시작일 (YYYY-MM-DD 형식)
- valid_until: 인증 만료일 (YYYY-MM-DD 형식)
- status: 인증 상태 (Active/Suspended/Terminated 중 하나)
- certifying_body: 인증기관(CB) 이름

텍스트:
{text_content[:5000]}

JSON만 출력하고 다른 텍스트는 포함하지 마세요."""

    response = client.chat.completions.create(
        model=GPT_MODEL,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=1024,
        temperature=0,
    )

    try:
        raw = response.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
        raw = re.sub(r"\s*```$", "", raw, flags=re.MULTILINE)
        data = json.loads(raw)

        if data.get("not_found"):
            return None

        if not data.get("company_name_en") and not data.get("company_name_local"):
            return None

        return data
    except (json.JSONDecodeError, IndexError, KeyError):
        return None
