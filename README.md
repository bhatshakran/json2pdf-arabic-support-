# Arabic JSON to PDF

A responsive web application for converting JSON into polished PDF documents, with first-class support for Arabic and mixed right-to-left/left-to-right content.

The interface follows the compact purple-accent interaction model of the referenced Android converter: a focused JSON editor, inline validation, pill-style output controls, PDF preview, export, and a mobile bottom navigation. No proprietary branding or assets from the reference application are included.

## What is included

- Arabic shaping and bidirectional text support
- Searchable and selectable PDF text (not a screenshot of the page)
- JSON paste, drag-and-drop, and file import
- Inline JSON validation with line and column feedback
- Format and minify actions
- Six PDF layouts:
  - Report
  - Outline
  - Table
  - Cards
  - Source code
  - Ledger/path view
- A4, A5, Letter, and Legal page sizes
- Portrait and landscape orientation
- Auto, RTL, and LTR direction controls
- Font size, margins, accent color, header, footer, watermark, and page-number controls
- Server-generated PDF preview, so the preview and downloaded PDF use the same rendering engine
- Dark mode
- Browser-local saved document library
- Docker setup for a predictable font and PDF environment

## Why Arabic exports correctly

The PDF is generated on the server with WeasyPrint. Its text pipeline uses Pango and HarfBuzz for complex-script shaping and bidirectional layout. The Docker image installs Noto Arabic and Amiri font families through the operating system, and WeasyPrint embeds the required font subsets into the PDF.

The renderer also uses UTF-8, document-level direction detection, and isolated bidirectional spans for individual JSON keys and values. This prevents the disconnected letters, reversed punctuation, and square replacement glyphs commonly produced by browser-only PDF libraries without Arabic font shaping.

## Quick start with Docker

Requirements: Docker Desktop or Docker Engine with Docker Compose.

```bash
docker compose up --build
```

Open:

```text
http://localhost:8080
```

Stop the application:

```bash
docker compose down
```

## Run locally without Docker

Python 3.12 is recommended.

```bash
python -m venv .venv
```

Activate the environment.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install packages and run:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://localhost:8000`.

For non-Docker use, the operating system must have Pango/HarfBuzz and an Arabic-capable font such as Noto Naskh Arabic, Noto Sans Arabic, or Amiri. Docker is the easiest and most reproducible option, particularly on Windows.

## API

### Health check

```http
GET /api/health
```

### Export PDF

```http
POST /api/pdf/export
Content-Type: application/json
```

Example body:

```json
{
  "json_text": "{\"message\": \"Arabic text here\"}",
  "file_name": "document.pdf",
  "settings": {
    "title": "JSON Report",
    "subtitle": "",
    "layout": "report",
    "page_size": "A4",
    "orientation": "portrait",
    "direction": "auto",
    "font_size": 11,
    "margin_mm": 16,
    "accent_color": "#6757f5",
    "include_page_numbers": true,
    "include_timestamp": true,
    "zebra_rows": true,
    "header_text": "",
    "footer_text": "",
    "watermark": ""
  }
}
```

The response content type is `application/pdf`.

Interactive API documentation is available at `http://localhost:8000/docs`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The test suite checks the health endpoint, web interface, invalid JSON reporting, settings validation, and PDF generation for all six layouts using Arabic input.

## Project structure

```text
arabic-json-pdf/
|-- app/
|   |-- main.py
|   |-- models.py
|   |-- pdf_service.py
|   `-- static/
|       |-- index.html
|       |-- app.css
|       |-- app.js
|       `-- favicon.svg
|-- samples/
|   `-- arabic-sample.json
|-- tests/
|   `-- test_api.py
|-- Dockerfile
|-- docker-compose.yml
|-- requirements.txt
`-- README.md
```

## Privacy and security notes

- The server does not persist uploaded JSON or generated PDFs.
- The optional library is stored only in the current browser's `localStorage`.
- HTML output is escaped before PDF rendering to prevent user JSON from becoming executable markup.
- Request size is limited to 5 MB by application validation.
- Colors, layout modes, page sizes, and orientations are validated instead of being inserted as arbitrary CSS.

For an internet-facing deployment, add authentication, reverse-proxy request limits, rate limiting, HTTPS, and a stricter origin policy.
