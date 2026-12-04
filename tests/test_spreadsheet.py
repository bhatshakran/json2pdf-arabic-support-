from __future__ import annotations

import json

import pypdfium2 as pdfium
from fastapi.testclient import TestClient

from app.main import app, PDFIUM_LOCK
from app.models import PdfSettings
from app.pdf_service import build_document_html
from app.spreadsheet import spreadsheet_sections, table_geometry

client = TestClient(app)


def payload(data, **settings):
    return {"json_text": json.dumps(data, ensure_ascii=False), "file_name": "sample.pdf",
            "settings": {"layout": "table", "title": "Spreadsheet", "orientation": "landscape",
                         "include_timestamp": False, "font_size": 9, **settings}}


def pdf_text(pdf_bytes):
    with PDFIUM_LOCK:
        with pdfium.PdfDocument(pdf_bytes) as doc:
            result = []
            for page in doc:
                textpage = page.get_textpage()
                try:
                    result.append(textpage.get_text_range())
                finally:
                    textpage.close()
                    page.close()
            return result


def test_wide_rows_no_field_lost():
    rows = [{"KPI": "First", **{f"Column {i}": "Yes" for i in range(14)}},
            {"KPI": "Second", "late_field": "LATE-VALUE"}]
    sheets = spreadsheet_sections(rows)
    assert len(sheets[0].rows) == 2
    assert len(sheets[0].columns) == 16
    assert ("late_field",) not in sheets[0].rows[0]
    assert sheets[0].rows[1][("late_field",)] == "LATE-VALUE"
    response = client.post("/api/pdf/export", json=payload(rows, direction="ltr"))
    assert response.status_code == 200
    text = " ".join(pdf_text(response.content))
    assert "First" in text and "Second" in text and "LATE-VALUE" in text
    assert "Column 13" in text


def test_nested_fields_wrapped_records_and_null():
    sheets = spreadsheet_sections({"meta": {"source": "Arabic"}, "records": [
        {"id": 1, "user": {"name": "ليان"}, "user.name": "literal", "tags": ["a", "b"], "nullable": None},
        {"id": 2, "user": {"name": "عمر"}}]})
    assert len(sheets) == 2
    assert sheets[0].rows[0][("meta", "source")] == "Arabic"
    row = sheets[1].rows[0]
    assert row[("user", "name")] == "ليان"
    assert row[("user.name",)] == "literal"
    assert row[("tags",)] == ["a", "b"]
    assert row[("nullable",)] is None


def test_quick_preview_limits_records_but_preserves_columns():
    rows = [{"ID": f"row-{i:04}", "Name": "مرحبا"} for i in range(100)]
    rows[-1]["Later column"] = "Last value"
    response = client.post("/api/pdf/preview", json=payload(rows, direction="ltr"))
    assert response.status_code == 200
    assert "Showing 40 of 100 records" in response.text
    assert "Later column" in response.text
    assert "row-0039" in response.text and "row-0040" not in response.text
    assert "row-0099" not in response.text


def test_multi_page_pdf_and_page_preview():
    rows = [{"ID": f"row-{i:04}", "Name": "ليان أحمد", "Amount": i} for i in range(120)]
    response = client.post("/api/pdf/export", json=payload(rows, direction="ltr"))
    assert response.status_code == 200
    pages = pdf_text(response.content)
    assert len(pages) > 1
    compact = ["".join(page.split()) for page in pages]
    assert "row-0000" in compact[0] and "row-0119" in compact[-1]
    assert all("Amount" in page for page in compact)
    image = client.post("/api/pdf/page?index=1", content=response.content,
                        headers={"Content-Type": "application/pdf"})
    assert image.status_code == 200
    assert image.content.startswith(b"\x89PNG")
    assert int(image.headers["X-PDF-Page-Count"]) == len(pages)
    assert client.post("/api/pdf/page?index=999", content=response.content,
                       headers={"Content-Type": "application/pdf"}).status_code == 416


def test_wide_geometry_expands_instead_of_dropping_columns():
    rows = [{f"Field {i}": "yes" for i in range(25)}]
    settings = PdfSettings(layout="table", page_size="A4", orientation="landscape")
    width, height = table_geometry(spreadsheet_sections(rows), settings)
    assert width > 297 and height == 210


def test_preview_escapes_markup_and_css_header():
    value = [{"<script>": "<img src=x onerror=alert(1)>"}]
    settings = PdfSettings(layout="table", header_text='</style><script>alert(1)</script>')
    html = build_document_html(value, json.dumps(value), settings, preview=True)
    assert "<script>" not in html and "<img src=x" not in html
    assert "&lt;script&gt;" in html


def test_bad_pdf_preview_returns_error():
    assert client.post("/api/pdf/page", content=b"not-pdf",
                       headers={"Content-Type": "application/pdf"}).status_code == 422
