"""Spreadsheet serialisation for lead exports.

Produces *genuine* file formats:

* XLSX — Office Open XML workbook written by ``openpyxl`` (ZIP package with workbook,
  worksheet, styles and relationship parts). Never CSV with an ``.xlsx`` extension.
* CSV  — RFC 4180 text, UTF-8 with BOM so Excel renders Arabic/Unicode correctly.

Both writers return raw ``bytes`` so the HTTP layer can stream them untouched.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ColumnKind = Literal["text", "number", "integer", "url", "phone", "datetime", "percent"]

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV_MIME = "text/csv; charset=utf-8"
JSON_MIME = "application/json"


@dataclass(frozen=True, slots=True)
class ColumnSpec:
    key: str
    label: str
    kind: ColumnKind = "text"
    width: int = 18


COLUMN_SPECS: dict[str, ColumnSpec] = {
    spec.key: spec
    for spec in [
        ColumnSpec("external_id", "Place / Business ID", "text", 30),
        ColumnSpec("name", "Business Name", "text", 36),
        ColumnSpec("primary_category", "Category", "text", 20),
        ColumnSpec("description", "Description", "text", 40),
        ColumnSpec("address_full", "Full Address", "text", 44),
        ColumnSpec("city", "City", "text", 16),
        ColumnSpec("state", "Governorate / State", "text", 18),
        ColumnSpec("country_code", "Country", "text", 10),
        ColumnSpec("postal_code", "Postal Code", "text", 12),
        ColumnSpec("latitude", "Latitude", "number", 12),
        ColumnSpec("longitude", "Longitude", "number", 12),
        ColumnSpec("phone_e164", "Phone (International)", "phone", 18),
        ColumnSpec("phone_national", "Phone (National)", "phone", 16),
        ColumnSpec("website_url", "Website", "url", 32),
        ColumnSpec("primary_email", "Email", "text", 28),
        ColumnSpec("social_links", "Social Links", "text", 36),
        ColumnSpec("rating", "Rating", "number", 9),
        ColumnSpec("reviews_count", "Reviews", "integer", 10),
        ColumnSpec("price_level", "Price Level", "text", 12),
        ColumnSpec("current_open_status", "Open Now", "text", 11),
        ColumnSpec("business_status", "Business Status", "text", 16),
        ColumnSpec("google_maps_url", "Google Maps Link", "url", 22),
        ColumnSpec("completeness_score", "Completeness %", "integer", 14),
        ColumnSpec("verification_status", "Verification", "text", 14),
        ColumnSpec("status", "Lead Status", "text", 14),
        ColumnSpec("priority", "Priority", "text", 10),
        ColumnSpec("tags", "Tags", "text", 28),
        ColumnSpec("assignee_name", "Assigned To", "text", 20),
        ColumnSpec("follow_up_at", "Follow-up Date", "datetime", 18),
        ColumnSpec("last_contacted_at", "Last Contacted", "datetime", 18),
        ColumnSpec("discovered_at", "Collected At (UTC)", "datetime", 18),
        ColumnSpec("updated_at", "Last Updated (UTC)", "datetime", 18),
        ColumnSpec("provider", "Data Source", "text", 14),
    ]
}

# Characters that make spreadsheet apps evaluate a cell as a formula (CSV/formula injection).
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_PHONE_RE = re.compile(r"^\+?[\d\s\-()]{5,}$")
_ILLEGAL_XML_CHARS = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")


def validate_columns(columns: list[str]) -> list[str]:
    unknown = [c for c in columns if c not in COLUMN_SPECS]
    if unknown:
        raise ValueError(f"Unknown export column(s): {', '.join(unknown)}")
    # De-duplicate while keeping order.
    return list(dict.fromkeys(columns))


def _flatten(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, list | tuple | set):
        items = [str(v) for v in value if v not in (None, "")]
        return ", ".join(items) or None
    if isinstance(value, dict):
        if not value:
            return None
        return "; ".join(f"{k}: {v}" for k, v in value.items() if v not in (None, ""))
    if isinstance(value, str):
        return value.strip() or None
    return value


def _parse_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    # Excel has no timezone support: normalise to naive UTC.
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def _neutralise_formula(text: str, kind: ColumnKind) -> str:
    if kind == "phone" and _PHONE_RE.match(text):
        return text
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def _safe_url(value: Any) -> str | None:
    if isinstance(value, str) and value.lower().startswith(("http://", "https://")):
        return value
    return None


def build_xlsx(records: list[dict[str, Any]], columns: list[str], *, sheet_title: str = "Leads") -> bytes:
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = sheet_title[:31]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", start_color="1E293B")
    link_font = Font(color="2563EB", underline="single")

    specs = [COLUMN_SPECS[c] for c in columns]
    for idx, spec in enumerate(specs, start=1):
        header_cell = ws.cell(row=1, column=idx, value=spec.label)
        header_cell.font = header_font
        header_cell.fill = header_fill
        header_cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(idx)].width = spec.width

    for r_idx, rec in enumerate(records, start=2):
        for c_idx, spec in enumerate(specs, start=1):
            raw = rec.get(spec.key)
            cell = ws.cell(row=r_idx, column=c_idx)
            if spec.kind == "datetime":
                dt = _parse_datetime(raw)
                if dt is not None:
                    cell.value = dt
                    cell.number_format = "yyyy-mm-dd hh:mm"
                continue
            if spec.kind in ("number", "integer", "percent"):
                if isinstance(raw, int | float) and not isinstance(raw, bool):
                    cell.value = raw
                    cell.number_format = "0" if spec.kind == "integer" else "0.0#####"
                continue
            value = _flatten(raw)
            if value is None:
                continue
            text = _ILLEGAL_XML_CHARS.sub("", str(value))
            if spec.kind == "url":
                url = _safe_url(text)
                cell.value = "Open in Google Maps" if (url and spec.key == "google_maps_url") else text
                if url:
                    cell.hyperlink = url
                    cell.font = link_font
                cell.data_type = "s"
                continue
            # Text & phone: always stored as string so Excel never strips "+" or leading zeros
            # and never evaluates the content as a formula.
            cell.value = text
            cell.data_type = "s"
            if spec.kind == "phone":
                cell.number_format = "@"

    ws.freeze_panes = "A2"
    if specs:
        last = get_column_letter(len(specs))
        ws.auto_filter.ref = f"A1:{last}{max(1, len(records) + 1)}"
    ws.sheet_view.zoomScale = 100

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_csv(records: list[dict[str, Any]], columns: list[str]) -> bytes:
    specs = [COLUMN_SPECS[c] for c in columns]
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    writer.writerow([s.label for s in specs])
    for rec in records:
        row: list[str] = []
        for spec in specs:
            raw = rec.get(spec.key)
            if spec.kind == "datetime":
                dt = _parse_datetime(raw)
                row.append(dt.strftime("%Y-%m-%d %H:%M") if dt else "")
                continue
            value = _flatten(raw)
            if value is None:
                row.append("")
                continue
            text = str(value)
            row.append(
                text
                if spec.kind in ("number", "integer", "percent")
                else _neutralise_formula(text, spec.kind)
            )
        writer.writerow(row)
    # BOM lets Excel detect UTF-8 (required for Arabic text to render correctly).
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def build_json(records: list[dict[str, Any]], columns: list[str], notices: list[str]) -> bytes:
    items = [{c: _flatten(rec.get(c)) for c in columns} for rec in records]
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "row_count": len(items),
        "policy_notices": notices,
        "items": items,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
