"""Convert JSON records to spreadsheet rows without dropping late or nested fields."""
from __future__ import annotations

import json
from dataclasses import dataclass
from html import escape
from typing import Any

from .models import PdfSettings

PAGE_MM = {"A3": (297, 420), "A4": (210, 297), "A5": (148, 210), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6)}


def display_value(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def key_label(key: tuple[str, ...]) -> str:
    # Escape literal dots/backslashes so a literal key cannot collide with a nested path.
    return ".".join(part.replace("\\", "\\\\").replace(".", "\\.") or '""' for part in key)


def flatten_record(value: Any, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], Any]:
    if isinstance(value, dict) and value:
        result = {}
        for key, child in value.items():
            result.update(flatten_record(child, (*path, key)))
        return result
    return {path or ("Value",): value}


@dataclass
class Sheet:
    title: str
    rows: list[dict[tuple[str, ...], Any]]

    @property
    def columns(self) -> list[tuple[str, ...]]:
        return list(dict.fromkeys(key for row in self.rows for key in row))


def spreadsheet_sections(value: Any) -> list[Sheet]:
    """Root array: one item per row. Wrapped record arrays: named tables + metadata.

    Nested objects in records become dotted columns; nested arrays stay in one cell.
    Missing keys stay blank, explicit null remains null. Mixed arrays use Value cells.
    """
    if isinstance(value, list):
        if not value:
            return [Sheet("", [])]
        if all(isinstance(item, dict) for item in value):
            return [Sheet("", [flatten_record(item) for item in value])]
        return [Sheet("", [{("Value",): item} for item in value])]
    if not isinstance(value, dict):
        return [Sheet("", [flatten_record(value)])]
    collections: list[Sheet] = []
    metadata: dict[tuple[str, ...], Any] = {}

    def visit(item: Any, path: tuple[str, ...]) -> None:
        if isinstance(item, list) and item and all(isinstance(row, dict) for row in item):
            collections.append(Sheet(key_label(path), [flatten_record(row) for row in item]))
        elif isinstance(item, dict) and item:
            for key, child in item.items():
                visit(child, (*path, key))
        else:
            metadata.update(flatten_record(item, path))

    visit(value, ())
    return ([Sheet("Document fields" if collections else "", [metadata])] if metadata else []) + collections


def column_widths(sheet: Sheet, font_size: int) -> list[float]:
    """Millimetre weights using headers and representative values, not a fixed column cap."""
    widths = []
    for key in sheet.columns:
        header_length = len(key_label(key))
        length = 0
        for row in sheet.rows[:160]:
            if key in row:
                length = max(length, min(48, len(display_value(row[key]))))
        # Short status columns stay compact; long fields get more room and wrap.
        widths.append(max(14.0, min(62.0, 5.0 + max(header_length * font_size * 0.22, length * font_size * 0.21))))
    return widths


def table_geometry(sheets: list[Sheet], settings: PdfSettings) -> tuple[float, float]:
    width, height = PAGE_MM[settings.page_size]
    if settings.orientation == "landscape":
        width, height = height, width
    if sum(len(sheet.rows) * len(sheet.columns) for sheet in sheets) > 2_000_000:
        raise ValueError("This table exceeds 2 million cells. Split the JSON into smaller documents.")
    required = max((sum(column_widths(sheet, settings.font_size)) for sheet in sheets), default=0)
    width = max(width, required + 2 * settings.margin_mm + 1)
    if width > 4900:
        raise ValueError("The table is too wide for a single PDF page. Reduce the font size or split the JSON into smaller tables.")
    return round(width, 2), height


def render_spreadsheet(sheets: list[Sheet], settings: PdfSettings, preview: bool = False) -> str:
    sections = []
    remaining = 40 if preview else None
    for sheet in sheets:
        if remaining is not None and remaining <= 0:
            break
        cols = sheet.columns
        heading = f'<h2 class="sheet-heading" dir="auto">{escape(sheet.title)}</h2>' if sheet.title else ""
        if not sheet.rows:
            sections.append(heading + '<p class="empty-state">No records.</p>')
            continue
        widths = column_widths(sheet, settings.font_size)
        colgroup = "".join(f'<col style="width:{width / sum(widths) * 100:.5f}%">' for width in widths)
        header = "".join(f'<th scope="col"><bdi dir="auto">{escape(key_label(key))}</bdi></th>' for key in cols)
        rows = sheet.rows if remaining is None else sheet.rows[:remaining]
        body = []
        for row in rows:
            cells = []
            for key in cols:
                if key not in row:
                    cells.append('<td class="missing"></td>')
                    continue
                value = row[key]
                text = display_value(value)
                if preview and len(text) > 600:
                    text = text[:600] + "…"
                cls = ' class="number"' if isinstance(value, (int, float)) and not isinstance(value, bool) else ""
                cells.append(f'<td{cls}><bdi dir="auto">{escape(text)}</bdi></td>')
            body.append(f'<tr>{"".join(cells)}</tr>')
        zebra = " zebra" if settings.zebra_rows else ""
        note = f'<p class="sheet-count">Showing {len(rows):,} of {len(sheet.rows):,} records · swipe horizontally for more columns</p>' if preview else ""
        sections.append(f'{heading}{note}<div class="spreadsheet-wrap"><table class="spreadsheet{zebra}" '
                        f'style="--table-min-width:{sum(widths):.1f}mm"><colgroup>{colgroup}</colgroup>'
                        f'<thead><tr>{header}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')
        if remaining is not None:
            remaining -= len(rows)
    return "".join(sections)
