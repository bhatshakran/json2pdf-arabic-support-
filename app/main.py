from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .models import PdfExportRequest
from .pdf_service import generate_pdf


APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"

app = FastAPI(
    title="Arabic JSON to PDF",
    version="1.0.0",
    description="Convert JSON, including Arabic and mixed RTL/LTR content, into styled PDFs.",
)

app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "arabic-json-pdf"}


@app.post("/api/pdf/export")
def export_pdf(payload: PdfExportRequest) -> Response:
    try:
        parsed_json = json.loads(payload.json_text)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "The JSON is not valid.",
                "reason": exc.msg,
                "line": exc.lineno,
                "column": exc.colno,
                "position": exc.pos,
            },
        ) from exc

    try:
        pdf_bytes = generate_pdf(parsed_json, payload.json_text, payload.settings)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "The PDF could not be generated.",
                "reason": str(exc),
            },
        ) from exc

    file_stem = payload.file_name[:-4] if payload.file_name.lower().endswith(".pdf") else payload.file_name
    ascii_stem = re.sub(r"[^A-Za-z0-9_-]+", "-", file_stem).strip("-_") or "json-document"
    ascii_fallback = f"{ascii_stem}.pdf"
    encoded_file_name = quote(payload.file_name, safe="")
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded_file_name}'
        ),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
