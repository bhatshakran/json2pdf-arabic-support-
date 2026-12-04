# JSON to PDF — Web v2

The existing responsive FastAPI + HTML/CSS/JavaScript web application, updated with spreadsheet-style tables, a faster Chromium PDF engine, mobile-compatible preview, and separate Input / Design / Preview steps. No Android project is included.

## Run with Docker (recommended)

Extract the ZIP, open a terminal in the extracted folder and run:

```bash
docker compose up --build -d
```

Open http://localhost:8080. API documentation: http://localhost:8080/docs.

To use the web app on a phone connected to the same trusted Wi-Fi network, open `http://YOUR_PC_LAN_IP:8080` (allow the port in the PC firewall if necessary). `localhost` on your phone refers to the phone, not your computer. The app is not intended to be exposed directly to the public internet.

Stop it with `docker compose down`. The new image installs Chromium and Arabic-capable Noto/Amiri fonts. There is no WeasyPrint or MSYS2 dependency.

## Run without Docker

Python 3.12 recommended. Install Noto Sans, Noto Sans Arabic and Noto Naskh Arabic fonts on the host for reliable Arabic export (Docker installs them automatically).

```bash
python -m venv .venv
```

Windows PowerShell: `.venv\Scripts\Activate.ps1`  
Linux/macOS: `source .venv/bin/activate`

```bash
pip install -r requirements.txt
python -m playwright install chromium
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000. On Linux install any necessary Chromium OS libraries (e.g. `python -m playwright install --with-deps chromium`). The renderer uses `CHROMIUM_EXECUTABLE` if set, otherwise the system `chromium` executable when available, otherwise Playwright's installed browser. Chromium 131+ is recommended for CSS page margin boxes.

## Conversion workflow

1. Input: paste/open JSON, or load the built-in Arabic or KPI table sample. The fixed-height editor uses virtual line numbers, debounced validation, and internal scrolling.
2. Design: choose one of six layouts. Table automatically selects Landscape initially; paper size/orientation can still be changed. Appearance and document details are collapsible. Settings persist between steps.
3. Preview: the **Quick view** appears automatically. It is a responsive HTML rendering of a bounded sample of the data (up to 40 spreadsheet records total, or a bounded sample for other layouts). Swipe horizontally to see more columns. It is not paginated and does not show every record. **PDF pages** generates the exact document, rasterizes only the requested PDF page as PNG, and supports Previous/Next and Zoom. It does not require a native PDF plugin. Export downloads the complete searchable PDF, not the preview image. If an exact preview is already available for the same JSON and settings, the browser reuses its PDF blob rather than generating the document again. Changes to JSON or PDF settings cause a new generation. Changing the filename alone reuses the PDF bytes.

## Spreadsheet layout

- Root array of objects: one row per object; all field names become columns in first-seen order, including keys introduced by later rows.
- Nested objects in each record: dotted field paths become columns. Literal dots and backslashes in keys are escaped to distinguish them from nested paths.
- Arrays inside records: compact JSON in a single cell, rather than splitting the record.
- Missing keys: blank cell; explicit null: `null`.
- Root object containing one or more record arrays: named tables for each collection, plus a separate document-fields table for surrounding metadata.
- Root array containing mixed types: one `Value` cell per item. Single objects become a one-row table.
- Excel-like borders, gray headers, optional alternating row backgrounds, repeated headers on subsequent PDF pages, wrapped text, and no arbitrary nine-column cap. Long documents paginate vertically. Extremely tall individual records may have to continue onto another page.
- A3 is available. For very wide tables, the renderer expands the selected page width if necessary to preserve columns and readability; the page can therefore be wider than standard A4/A3. A 4,900 mm page-width safety limit and a two-million-cell guard reject extreme tables instead of silently dropping data.

The `samples/` folder contains `kpi-table-sample.json` (illustrative, based on the visible portion of the reference screenshot), `arabic-table-sample.json`, and the original Arabic example.

## Performance and architecture

- FastAPI handles JSON parsing and renders escaped HTML.
- A single dedicated worker owns a persistent Chromium/Playwright browser, warmed at startup. Each PDF gets an isolated browser context, with external networking and scripts disabled. Requests queue through one PDF worker to limit resource use; complex or concurrent requests take longer.
- Browser/Pango/HarfBuzz-backed font shaping and Chromium PDF text embedding preserve readable Arabic. PDF text extraction order can vary by reader for bidirectional text.
- The quick preview is HTML only; it does not create a PDF.
- Exact preview uses PDFium to render the selected page as PNG. PDFium operations are serialized for thread safety. The browser keeps one generated PDF and up to five page images in memory. It sends the PDF back to the server to render a page; no second PDF conversion is performed. Exact preview is limited to PDFs up to 32 MiB; the PDF can still be downloaded if larger. Very wide pages may appear small at fit-to-page zoom.
- No generated document files or server-side document cache. The optional saved-document library stores JSON/settings in browser localStorage. Clear your browser data to remove those copies.
- The original API `POST /api/pdf/export` retains its JSON request and PDF response contract. New `POST /api/pdf/preview` returns HTML; new `POST /api/pdf/page?index=0` receives PDF bytes (`Content-Type: application/pdf`) and returns PNG + `X-PDF-Page-Count`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

Tests cover all six layouts, Arabic PDF bytes, input errors, Unicode filenames, wide tables, nested data, late columns, repeated headers, pagination, quick preview sampling, and real PDF page rendering. Optional browser smoke test (start the app first):

```bash
python tests/browser_smoke.py
```

Set `APP_URL` (default `http://localhost:8080`) and optionally `CHROMIUM_EXECUTABLE` to point at your local browser. The smoke test exercises the desktop and mobile viewport flows, checks PDF download reuse and invalidation after a settings change.

## Deployment notes

Designed for personal/local Docker use. Before internet-facing deployment, add authentication, HTTPS, rate limits, a reverse-proxy body-size limit, worker timeouts, and container isolation. The PDF page endpoint accepts PDF bytes and should not be opened to untrusted public traffic without extra sandboxing. Docker has not been built in the development sandbox; the Python application, real Chromium renderer, HTTP health endpoint, tests and desktop/mobile browser emulation have been exercised there.
