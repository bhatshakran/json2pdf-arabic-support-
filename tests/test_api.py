from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)

ARABIC_JSON = """{
  "\u0627\u0644\u0639\u0646\u0648\u0627\u0646": "\u062a\u0642\u0631\u064a\u0631 \u0627\u0644\u0645\u0628\u064a\u0639\u0627\u062a",
  "\u0627\u0644\u0639\u0645\u0644\u0627\u0621": [
    {"\u0627\u0644\u0627\u0633\u0645": "\u0644\u064a\u0627\u0646 \u0623\u062d\u0645\u062f", "amount": 1250.75},
    {"\u0627\u0644\u0627\u0633\u0645": "\u0639\u0645\u0631 \u062e\u0627\u0644\u062f", "amount": 980.5}
  ],
  "\u0645\u0644\u0627\u062d\u0638\u0627\u062a": "\u0646\u0635 \u0639\u0631\u0628\u064a \u0645\u062a\u0635\u0644 \u0648\u0648\u0627\u0636\u062d"
}"""


def make_payload(layout: str = "report") -> dict:
    return {
        "json_text": ARABIC_JSON,
        "file_name": "arabic-test.pdf",
        "settings": {
            "title": "Arabic JSON Report",
            "layout": layout,
            "direction": "auto",
            "page_size": "A4",
            "orientation": "portrait",
            "font_size": 11,
            "margin_mm": 16,
            "accent_color": "#6757f5",
            "include_page_numbers": True,
            "include_timestamp": False,
            "zebra_rows": True,
        },
    }


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_is_served() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "JSON to PDF" in response.text


@pytest.mark.parametrize("layout", ["report", "outline", "table", "cards", "source", "ledger"])
def test_arabic_pdf_is_generated_for_each_layout(layout: str) -> None:
    response = client.post("/api/pdf/export", json=make_payload(layout))
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert len(response.content) > 8_000


def test_invalid_json_returns_location() -> None:
    payload = make_payload()
    payload["json_text"] = '{"name": "value",}'
    response = client.post("/api/pdf/export", json=payload)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["message"] == "The JSON is not valid."
    assert detail["line"] == 1
    assert detail["column"] > 1


def test_invalid_accent_is_rejected() -> None:
    payload = make_payload()
    payload["settings"]["accent_color"] = "purple"
    response = client.post("/api/pdf/export", json=payload)
    assert response.status_code == 422


def test_arabic_file_name_uses_utf8_content_disposition() -> None:
    payload = make_payload()
    payload["file_name"] = "\u062a\u0642\u0631\u064a\u0631 \u0627\u0644\u0645\u0628\u064a\u0639\u0627\u062a.pdf"
    response = client.post("/api/pdf/export", json=payload)
    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert 'filename="json-document.pdf"' in disposition
    assert "filename*=UTF-8''" in disposition
    assert "%D8%AA%D9%82%D8%B1%D9%8A%D8%B1" in disposition
