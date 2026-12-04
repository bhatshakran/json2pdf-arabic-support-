from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from io import BytesIO
import json
import logging
import re
import threading
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
import pypdfium2 as pdfium

from .models import PdfExportRequest
from .pdf_service import build_document_html, generate_pdf
from .chromium_renderer import warm_up, close_renderer

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
LOG = logging.getLogger(__name__)
PDFIUM_LOCK = threading.Lock()
MAX_PREVIEW_BYTES = 32 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(warm_up)
    try:
        yield
    finally:
        await asyncio.to_thread(close_renderer)


app = FastAPI(title="Arabic JSON to PDF", version="2.0.0",
              description="Spreadsheet-style and styled PDF export with Arabic support.", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


def reject_constant(value: str):
    raise ValueError(f"{value} is not valid JSON")


def parse_json(text: str):
    try:
        return json.loads(text, parse_constant=reject_constant)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail={"message": "The JSON is not valid.",
                            "reason": exc.msg, "line": exc.lineno, "column": exc.colno,
                            "position": exc.pos}) from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(status_code=422, detail={"message": "The JSON is not valid.",
                            "reason": str(exc)}) from exc


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "arabic-json-pdf"}


@app.post("/api/pdf/preview", response_class=HTMLResponse)
def quick_preview(payload: PdfExportRequest) -> HTMLResponse:
    parsed = parse_json(payload.json_text)
    try:
        html = build_document_html(parsed, payload.json_text, payload.settings, preview=True)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "Content-Security-Policy":
                       "default-src 'none'; style-src 'unsafe-inline'; sandbox", "X-Content-Type-Options": "nosniff"})


@app.post("/api/pdf/export")
def export_pdf(payload: PdfExportRequest) -> Response:
    parsed = parse_json(payload.json_text)
    try:
        pdf_bytes = generate_pdf(parsed, payload.json_text, payload.settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        LOG.exception("PDF generation failed")
        raise HTTPException(status_code=500, detail={"message": "The PDF could not be generated.",
                            "reason": "Check that Chromium and the required fonts are installed. See server logs."}) from exc
    file_stem = payload.file_name[:-4] if payload.file_name.lower().endswith(".pdf") else payload.file_name
    ascii_stem = re.sub(r"[^A-Za-z0-9_-]+", "-", file_stem).strip("-_") or "json-document"
    encoded = quote(payload.file_name, safe="")
    return Response(content=pdf_bytes, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{ascii_stem}.pdf"; filename*=UTF-8\'\'{encoded}',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


def raster_page(pdf: bytes, index: int) -> tuple[bytes, int]:
    # PDFium is not thread-safe. Lock all its operations, including object cleanup.
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(pdf)
        try:
            count = len(doc)
            if index >= count:
                raise HTTPException(status_code=416, detail="That PDF page does not exist.")
            page = doc[index]
            try:
                w, h = page.get_size()
                scale = min(2.0, 1800 / max(w, h))
                bitmap = page.render(scale=scale)
                try:
                    out = BytesIO()
                    bitmap.to_pil().save(out, format="PNG", compress_level=3)
                    return out.getvalue(), count
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            doc.close()


@app.post("/api/pdf/page")
async def pdf_page(request: Request, index: int = Query(0, ge=0, le=100_000)) -> Response:
    # The browser already owns the generated PDF. Render only the requested page;
    # no server-side document cache or second full PDF generation is needed.
    if request.headers.get("content-type", "").split(";")[0] != "application/pdf":
        raise HTTPException(status_code=415, detail="Expected application/pdf.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_PREVIEW_BYTES:
            raise HTTPException(status_code=413, detail="PDF is too large for exact preview. You can still download it.")
        data.extend(chunk)
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="Invalid PDF.")
    try:
        png, count = await run_in_threadpool(raster_page, bytes(data), index)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="This PDF page could not be displayed.") from exc
    return Response(png, media_type="image/png", headers={"X-PDF-Page-Count": str(count),
                    "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})
