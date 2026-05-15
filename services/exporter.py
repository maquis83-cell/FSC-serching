import io
from datetime import datetime

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill


_HEADERS = [
    "No.",
    "FSC 번호",
    "업체명(현지어)",
    "업체명(영문)",
    "국가",
    "인증범위",
    "유효기간 시작",
    "유효기간 만료",
    "상태",
    "인증기관",
    "조회일시",
]

_FIELDS = [
    "fsc_code",
    "company_name_local",
    "company_name_en",
    "country",
    "certificate_scope",
    "valid_from",
    "valid_until",
    "status",
    "certifying_body",
    "queried_at",
]


def export_to_excel(records: list[dict]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FSC 조회 결과"

    header_fill = PatternFill(start_color="1F6E67", end_color="1F6E67", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for col_idx, header in enumerate(_HEADERS, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row_idx, record in enumerate(records, 2):
        ws.cell(row=row_idx, column=1, value=row_idx - 1)
        for col_idx, field in enumerate(_FIELDS, 2):
            ws.cell(row=row_idx, column=col_idx, value=record.get(field) or "")

    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=0)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 50)

    ws.row_dimensions[1].height = 20

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()
