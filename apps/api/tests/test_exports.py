"""Excel / CSV export tests.

The XLSX is verified three independent ways:
1. Raw ZIP/OOXML package structure (stdlib ``zipfile`` + XML parsing).
2. ``python-calamine`` — a separate Rust spreadsheet reader unrelated to openpyxl.
3. ``openpyxl`` for formatting details (hyperlinks, frozen panes, filters, cell types).
"""

from __future__ import annotations

import csv
import io
import zipfile
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from python_calamine import CalamineWorkbook

from app.core.config import AppMode, Settings
from app.core.errors import ValidationAppError
from app.main import create_app
from app.schemas.api import ExportFilters, ExportRequest
from app.services.exporter import COLUMN_SPECS, XLSX_MIME
from app.services.workspace_store import WorkspaceStore

COLUMNS = [
    "name",
    "city",
    "phone_e164",
    "phone_national",
    "website_url",
    "google_maps_url",
    "rating",
    "reviews_count",
    "tags",
    "discovered_at",
    "primary_email",
]


def _lead(idx: int, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": f"lead-{idx}",
        "external_id": f"ext-{idx}",
        "provider": "demo",
        "project_ids": ["proj-a"],
        "name": f"Clinic {idx}",
        "name_normalized": f"clinic {idx}",
        "primary_category": "dentist",
        "address_full": "",
        "city": "Cairo",
        "status": "new",
        "phone_e164": None,
        "phone_national": None,
        "website_url": None,
        "primary_email": None,
        "social_links": {},
        "rating": None,
        "reviews_count": None,
        "completeness_score": 50,
        "tags": [],
        "discovered_at": "2026-11-20T09:30:00+00:00",
    }
    base.update(overrides)
    return base


@pytest.fixture()
def store() -> WorkspaceStore:
    s = WorkspaceStore()
    s.leads = {
        "lead-1": _lead(
            1,
            name="عيادة الأسنان الحديثة",
            city="القاهرة",
            phone_e164="+201001234567",
            phone_national="0100 123 4567",
            website_url="https://smile-clinic.example",
            google_maps_url="https://maps.google.com/?cid=123",
            rating=4.7,
            reviews_count=212,
            tags=["dentist", "top-rated"],
        ),
        "lead-2": _lead(2, name="Nile Dermatology Center", project_ids=["proj-b"]),
        "lead-3": _lead(3, name='=HYPERLINK("http://evil")', phone_e164="+20225550000"),
    }
    return s


def _xlsx(store: WorkspaceStore, **kw: object) -> tuple[bytes, dict[str, object]]:
    res = store.build_export_file(ExportRequest(format="xlsx", columns=COLUMNS, **kw))
    return res["content"], res


def test_xlsx_is_genuine_ooxml_package(store: WorkspaceStore) -> None:
    content, res = _xlsx(store)
    assert content[:2] == b"PK", "XLSX must be a ZIP container, not CSV text"
    assert res["mime_type"] == XLSX_MIME
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        for part in (
            "[Content_Types].xml",
            "_rels/.rels",
            "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels",
            "xl/worksheets/sheet1.xml",
            "xl/styles.xml",
        ):
            assert part in names, part
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        wb_xml = ET.fromstring(zf.read("xl/workbook.xml"))  # noqa: S314 - our own output
        assert [s.get("name") for s in wb_xml.find("m:sheets", ns)] == ["Leads"]


def test_xlsx_independent_reader_content(store: WorkspaceStore) -> None:
    content, _ = _xlsx(store)
    wb = CalamineWorkbook.from_filelike(io.BytesIO(content))
    assert wb.sheet_names == ["Leads"]
    rows = wb.get_sheet_by_name("Leads").to_python()
    assert len(rows) == 4  # header + 3 leads
    assert all(len(r) == len(COLUMNS) for r in rows)
    assert rows[0] == [COLUMN_SPECS[c].label for c in COLUMNS]

    arabic = rows[1]
    assert arabic[0] == "عيادة الأسنان الحديثة"
    assert arabic[1] == "القاهرة"
    assert arabic[2] == "+201001234567"  # phone kept as text with "+"
    assert arabic[3] == "0100 123 4567"
    assert arabic[6] == pytest.approx(4.7)
    assert rows[2][0] == "Nile Dermatology Center"
    # Empty values are genuinely empty, never "None"/"nan".
    assert rows[2][2] in ("", None)
    assert "None" not in [str(v) for r in rows for v in r]


def test_xlsx_formatting_links_and_types(store: WorkspaceStore) -> None:
    content, _ = _xlsx(store)
    ws = load_workbook(io.BytesIO(content)).active
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == f"A1:K{ws.max_row}"
    assert ws["A1"].font.bold
    web, maps = ws.cell(2, 5), ws.cell(2, 6)
    assert web.hyperlink.target == "https://smile-clinic.example"
    assert maps.hyperlink.target == "https://maps.google.com/?cid=123"
    assert ws.cell(2, 3).data_type == "s"
    assert ws.cell(2, 10).is_date
    # Formula-looking business names are stored as plain text, never executed.
    assert ws.cell(4, 1).data_type == "s"
    assert ws.cell(4, 1).value.startswith("=HYPERLINK")


def test_csv_is_real_csv_with_bom_and_unicode(store: WorkspaceStore) -> None:
    res = store.build_export_file(ExportRequest(format="csv", columns=COLUMNS))
    raw: bytes = res["content"]
    assert raw.startswith(b"\xef\xbb\xbf") and raw[3:5] != b"PK"
    assert res["filename"].endswith(".csv")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert len(rows) == 4
    assert rows[1][0] == "عيادة الأسنان الحديثة"
    assert rows[1][2] == "+201001234567"
    assert rows[3][0].startswith("'=")  # CSV injection neutralised


def test_export_presets(store: WorkspaceStore) -> None:
    sel = store.build_export_file(
        ExportRequest(format="csv", preset="selected", lead_ids=["lead-2"], columns=["name"])
    )
    assert sel["row_count"] == 1
    proj = store.build_export_file(
        ExportRequest(format="csv", preset="project", project_id="proj-b", columns=["name"])
    )
    assert proj["row_count"] == 1
    flt = store.build_export_file(
        ExportRequest(
            format="csv", preset="filtered", filters=ExportFilters(has_phone=True), columns=["name"]
        )
    )
    assert flt["row_count"] == 2
    with pytest.raises(ValidationAppError):
        store.build_export_file(ExportRequest(format="csv", preset="selected", columns=["name"]))
    with pytest.raises(ValidationAppError):
        store.build_export_file(ExportRequest(format="csv", columns=["not_a_column"]))


def test_download_endpoint_returns_binary_xlsx() -> None:
    app = create_app(Settings(app_mode=AppMode.DEMO))
    with TestClient(app) as client:
        resp = client.post("/api/v1/exports/download", json={"format": "xlsx", "preset": "all"})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == XLSX_MIME
        cd = resp.headers["content-disposition"]
        assert cd.startswith("attachment;") and ".xlsx" in cd
        assert int(resp.headers["x-export-row-count"]) > 0
        assert resp.content[:2] == b"PK"
        wb = CalamineWorkbook.from_filelike(io.BytesIO(resp.content))
        rows = wb.get_sheet_by_name("Leads").to_python()
        assert len(rows) == int(resp.headers["x-export-row-count"]) + 1

        csv_resp = client.post("/api/v1/exports/download", json={"format": "csv"})
        assert csv_resp.headers["content-type"].startswith("text/csv")
        assert csv_resp.content.startswith(b"\xef\xbb\xbf")

        bad = client.post("/api/v1/exports/generate", json={"format": "xlsx"})
        assert bad.status_code in (400, 422)


def test_legacy_flag_cannot_include_provider_restricted_columns(store: WorkspaceStore) -> None:
    store.leads["lead-1"]["provider"] = "google_places"
    result = store.build_export_file(
        ExportRequest(format="csv", columns=["external_id", "name"], include_policy_restricted=True)
    )

    assert result["included_columns"] == ["external_id"]
    assert result["excluded_policy_columns"] == ["name"]
