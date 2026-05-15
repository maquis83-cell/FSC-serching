import re
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    is_valid: bool
    normalized_code: str
    error_message: str = field(default="")


FSC_PATTERN = re.compile(r"^FSC-C\d{6}$")


def normalize_fsc_code(raw: str) -> str:
    """입력값을 표준 FSC-C000000 형식으로 정규화.

    지원 형식:
      FSC-C108816 / FSCC108816   (전체)
      C108816 / C-108816         (C + 숫자)
      108816                     (숫자만)
    """
    s = raw.strip().upper()
    clean = re.sub(r"[^A-Z0-9]", "", s)  # 특수문자·공백 제거

    # 1순위: FSC + C + 6자리
    m = re.search(r"FSCC(\d{6})", clean)
    if m:
        return f"FSC-C{m.group(1)}"

    # 2순위: C + 6자리 (FSC 없이)
    m = re.search(r"^C(\d{6})$", clean)
    if m:
        return f"FSC-C{m.group(1)}"

    # 3순위: 숫자 6자리만
    m = re.search(r"^(\d{6})$", clean)
    if m:
        return f"FSC-C{m.group(1)}"

    return s


def validate_fsc_code(code: str) -> ValidationResult:
    normalized = normalize_fsc_code(code)

    if not FSC_PATTERN.match(normalized):
        return ValidationResult(
            is_valid=False,
            normalized_code=normalized,
            error_message="FSC 번호 형식이 올바르지 않습니다. 올바른 형식: FSC-C000000",
        )

    digits = normalized.replace("FSC-C", "")
    if digits == "000000":
        return ValidationResult(
            is_valid=False,
            normalized_code=normalized,
            error_message="존재하지 않는 번호입니다.",
        )

    return ValidationResult(is_valid=True, normalized_code=normalized)
