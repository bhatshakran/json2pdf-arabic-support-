from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import escape
from typing import Any, Iterable

from .spreadsheet import render_spreadsheet, spreadsheet_sections, table_geometry

from .models import PdfSettings


ARABIC_PATTERN = re.compile(
    r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"
)
LATIN_PATTERN = re.compile(r"[A-Za-z]")
MAX_RENDER_DEPTH = 24
MAX_TABLE_COLUMNS = 9


def detect_document_direction(raw_json: str) -> str:
    arabic_count = len(ARABIC_PATTERN.findall(raw_json))
    latin_count = len(LATIN_PATTERN.findall(raw_json))
    if arabic_count == 0:
        return "ltr"
    if arabic_count >= max(8, int(latin_count * 0.35)):
        return "rtl"
    return "ltr"


def _bdi(value: Any, css_class: str = "") -> str:
    class_attr = f' class="{css_class}"' if css_class else ""
    return f'<bdi dir="auto"{class_attr}>{escape(str(value))}</bdi>'


def _value_class(value: Any) -> str:
    if value is None:
        return "value-null"
    if isinstance(value, bool):
        return "value-boolean"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "value-number"
    return "value-string"


def _display_scalar(value: Any) -> str:
    if value is None:
        text: Any = "null"
    elif isinstance(value, bool):
        text = "true" if value else "false"
    else:
        text = value
    return _bdi(text, _value_class(value))


def _is_scalar(value: Any) -> bool:
    return not isinstance(value, (dict, list))


def _tabular_array(value: Any) -> bool:
    if not isinstance(value, list) or not value or not all(isinstance(item, dict) for item in value):
        return False
    keys: list[str] = []
    for item in value[:100]:
        for key in item.keys():
            key_text = str(key)
            if key_text not in keys:
                keys.append(key_text)
    return len(keys) <= MAX_TABLE_COLUMNS and all(
        _is_scalar(cell) for item in value[:100] for cell in item.values()
    )


def _ordered_keys(rows: Iterable[dict[str, Any]]) -> list[str]:
    result: list[str] = []
    for row in rows:
        for key in row.keys():
            key_text = str(key)
            if key_text not in result:
                result.append(key_text)
    return result


def _render_table(rows: list[dict[str, Any]], zebra_rows: bool) -> str:
    keys = _ordered_keys(rows)
    zebra_class = " zebra" if zebra_rows else ""
    header = "".join(f"<th>{_bdi(key)}</th>" for key in keys)
    body_rows: list[str] = []
    for row in rows:
        cells: list[str] = []
        for key in keys:
            if key in row:
                cell_value = _display_scalar(row[key])
            else:
                cell_value = '<span class="value-null">-</span>'
            cells.append(f"<td>{cell_value}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    return (
        f'<div class="table-wrap"><table class="data-table{zebra_class}">'
        f"<thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></div>"
    )


def _render_kv_grid(items: list[tuple[str, Any]]) -> str:
    rows: list[str] = []
    for key, value in items:
        rows.append(
            '<div class="kv-row">'
            f'<div class="kv-key">{_bdi(key)}</div>'
            f'<div class="kv-value">{_display_scalar(value)}</div>'
            "</div>"
        )
    return f'<div class="kv-grid">{"".join(rows)}</div>'


def render_report(
    value: Any,
    label: str | None = None,
    depth: int = 0,
    zebra_rows: bool = True,
) -> str:
    if depth > MAX_RENDER_DEPTH:
        return '<div class="depth-limit">Maximum nesting depth reached.</div>'

    if _is_scalar(value):
        label_html = f'<span class="inline-label">{_bdi(label)}</span>' if label else ""
        return f'<div class="scalar-block">{label_html}{_display_scalar(value)}</div>'

    heading = ""
    if label is not None:
        heading_level = min(5, 2 + depth)
        heading = f'<h{heading_level} class="section-heading">{_bdi(label)}</h{heading_level}>'

    if isinstance(value, dict):
        scalar_items = [(str(key), item) for key, item in value.items() if _is_scalar(item)]
        nested_items = [(str(key), item) for key, item in value.items() if not _is_scalar(item)]
        content: list[str] = [heading]
        if scalar_items:
            content.append(_render_kv_grid(scalar_items))
        for key, item in nested_items:
            content.append(render_report(item, key, depth + 1, zebra_rows))
        empty = '<div class="empty-state">Empty object</div>' if not value else ""
        return f'<section class="report-section depth-{min(depth, 5)}">{"".join(content)}{empty}</section>'

    if isinstance(value, list):
        if not value:
            return f'<section class="report-section">{heading}<div class="empty-state">Empty array</div></section>'
        if _tabular_array(value):
            return f'<section class="report-section">{heading}{_render_table(value, zebra_rows)}</section>'
        if all(_is_scalar(item) for item in value):
            pills = "".join(f'<span class="array-pill">{_display_scalar(item)}</span>' for item in value)
            return f'<section class="report-section">{heading}<div class="array-pills">{pills}</div></section>'
        cards: list[str] = []
        for index, item in enumerate(value, start=1):
            card_title = f'<div class="item-index">{index}</div>'
            card_body = render_report(item, None, depth + 1, zebra_rows)
            cards.append(f'<article class="array-card">{card_title}<div class="array-card-body">{card_body}</div></article>')
        return f'<section class="report-section">{heading}<div class="array-cards">{"".join(cards)}</div></section>'

    return ""


def render_outline(value: Any, label: str | None = None, depth: int = 0) -> str:
    if depth > MAX_RENDER_DEPTH:
        return '<div class="depth-limit">Maximum nesting depth reached.</div>'

    if _is_scalar(value):
        key_html = f'<span class="outline-key">{_bdi(label)}</span>' if label is not None else ""
        separator = '<span class="outline-separator">:</span>' if label is not None else ""
        return f'<div class="outline-leaf">{key_html}{separator}<span>{_display_scalar(value)}</span></div>'

    node_label = ""
    if label is not None:
        kind = "object" if isinstance(value, dict) else "array"
        count = len(value)
        node_label = (
            '<div class="outline-title">'
            f'<span>{_bdi(label)}</span><span class="outline-meta">{kind} - {count}</span>'
            "</div>"
        )

    children: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            children.append(render_outline(item, str(key), depth + 1))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            children.append(render_outline(item, f"[{index}]", depth + 1))

    empty = '<div class="empty-state">No values</div>' if not children else ""
    return (
        f'<div class="outline-node depth-{min(depth, 5)}">{node_label}'
        f'<div class="outline-children">{"".join(children)}{empty}</div></div>'
    )


def render_cards(value: Any, zebra_rows: bool) -> str:
    cards: list[tuple[str, Any]] = []
    if isinstance(value, list):
        cards = [(str(index + 1), item) for index, item in enumerate(value)]
    elif isinstance(value, dict):
        cards = [(str(key), item) for key, item in value.items()]
    else:
        cards = [("Value", value)]

    rendered: list[str] = []
    for title, item in cards:
        if _is_scalar(item):
            body = f'<div class="card-scalar">{_display_scalar(item)}</div>'
        elif isinstance(item, dict) and all(_is_scalar(v) for v in item.values()):
            body = _render_kv_grid([(str(k), v) for k, v in item.items()])
        else:
            body = render_report(item, None, 1, zebra_rows)
        rendered.append(
            '<article class="data-card">'
            f'<div class="data-card-heading">{_bdi(title)}</div>'
            f'<div class="data-card-body">{body}</div>'
            "</article>"
        )
    return f'<div class="card-grid">{"".join(rendered)}</div>'


def _flatten_json(value: Any, path: str = "$") -> list[tuple[str, Any, str]]:
    rows: list[tuple[str, Any, str]] = []
    if isinstance(value, dict):
        if not value:
            rows.append((path, "{}", "object"))
        for key, item in value.items():
            escaped_key = str(key).replace('"', '\\"')
            rows.extend(_flatten_json(item, f'{path}["{escaped_key}"]'))
    elif isinstance(value, list):
        if not value:
            rows.append((path, "[]", "array"))
        for index, item in enumerate(value):
            rows.extend(_flatten_json(item, f"{path}[{index}]"))
    else:
        rows.append((path, value, type(value).__name__ if value is not None else "null"))
    return rows


def render_ledger(value: Any, zebra_rows: bool) -> str:
    rows = _flatten_json(value)
    zebra_class = " zebra" if zebra_rows else ""
    body: list[str] = []
    for path, item, value_type in rows:
        body.append(
            "<tr>"
            f'<td class="path-cell">{_bdi(path)}</td>'
            f'<td>{_display_scalar(item)}</td>'
            f'<td class="type-cell">{escape(value_type)}</td>'
            "</tr>"
        )
    return (
        f'<div class="table-wrap"><table class="data-table ledger-table{zebra_class}">'
        "<thead><tr><th>Path</th><th>Value</th><th>Type</th></tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


def _source_punctuation(value: str) -> str:
    return f'<span class="p">{escape(value)}</span>'


def _source_string(value: str, css_class: str) -> str:
    encoded = json.dumps(value, ensure_ascii=False)
    inner = encoded[1:-1]
    return (
        f'{_source_punctuation(chr(34))}'
        f'<bdi dir="auto" class="{css_class}">{escape(inner)}</bdi>'
        f'{_source_punctuation(chr(34))}'
    )


def _source_scalar(value: Any) -> str:
    if isinstance(value, str):
        return _source_string(value, "s2")
    if value is None:
        return '<span class="kc">null</span>'
    if isinstance(value, bool):
        return f'<span class="kc">{str(value).lower()}</span>'
    if isinstance(value, int) and not isinstance(value, bool):
        return f'<span class="mi">{value}</span>'
    if isinstance(value, float):
        return f'<span class="mf">{escape(json.dumps(value))}</span>'
    return _source_string(str(value), "s2")


def render_source(value: Any) -> str:
    lines: list[str] = []

    def emit(item: Any, indent: int, lead: str = "", trailing: str = "") -> None:
        spaces = " " * indent
        if isinstance(item, dict):
            if not item:
                lines.append(f'{spaces}{lead}{_source_punctuation("{}")}{trailing}')
                return
            lines.append(f'{spaces}{lead}{_source_punctuation("{")}' )
            entries = list(item.items())
            for index, (key, child) in enumerate(entries):
                comma = _source_punctuation(",") if index < len(entries) - 1 else ""
                key_lead = f'{_source_string(str(key), "nt")}{_source_punctuation(":")} '
                emit(child, indent + 2, key_lead, comma)
            lines.append(f'{spaces}{_source_punctuation("}")}{trailing}')
            return

        if isinstance(item, list):
            if not item:
                lines.append(f'{spaces}{lead}{_source_punctuation("[]")}{trailing}')
                return
            lines.append(f'{spaces}{lead}{_source_punctuation("[")}' )
            for index, child in enumerate(item):
                comma = _source_punctuation(",") if index < len(item) - 1 else ""
                emit(child, indent + 2, "", comma)
            lines.append(f'{spaces}{_source_punctuation("]")}{trailing}')
            return

        lines.append(f'{spaces}{lead}{_source_scalar(item)}{trailing}')

    emit(value, 0)
    rendered_lines: list[str] = []
    for index, line in enumerate(lines, start=1):
        rendered_lines.append(
            '<div class="source-line">'
            f'<span class="source-number">{index}</span><code>{line or "&nbsp;"}</code>'
            "</div>"
        )
    return f'<div class="source-code" dir="ltr">{"".join(rendered_lines)}</div>'


def _blend_with_white(hex_color: str, amount: float) -> str:
    color = hex_color.lstrip("#")
    red = int(color[0:2], 16)
    green = int(color[2:4], 16)
    blue = int(color[4:6], 16)
    red = round(red + (255 - red) * amount)
    green = round(green + (255 - green) * amount)
    blue = round(blue + (255 - blue) * amount)
    return f"#{red:02x}{green:02x}{blue:02x}"


def _render_body(value: Any, settings: PdfSettings) -> str:
    if settings.layout == "outline":
        return render_outline(value)
    if settings.layout == "table":
        return render_spreadsheet(spreadsheet_sections(value), settings)
    if settings.layout == "cards":
        return render_cards(value, settings.zebra_rows)
    if settings.layout == "source":
        return render_source(value)
    if settings.layout == "ledger":
        return render_ledger(value, settings.zebra_rows)
    return render_report(value, zebra_rows=settings.zebra_rows)


def _css_string(text: str) -> str:
    return '"' + text.replace('\\', '\\\\').replace('<', '\\3c ').replace('"', '\\"').replace('\r', ' ').replace('\n', '\\A ').replace('\t', ' ') + '"'


def _preview_sample(value: Any, budget: list[int]) -> Any:
    """Bound quick-preview complexity. The real PDF always uses the original input."""
    budget[0] -= 1
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if budget[0] <= 0:
                break
            result[key] = _preview_sample(item, budget)
        return result
    if isinstance(value, list):
        result = []
        for item in value[:40]:
            if budget[0] <= 0:
                break
            result.append(_preview_sample(item, budget))
        return result
    return value[:600] + "…" if isinstance(value, str) and len(value) > 600 else value


def build_document_html(value: Any, raw_json: str, settings: PdfSettings, *, preview: bool = False) -> str:
    direction = settings.direction if settings.direction != "auto" else detect_document_direction(json.dumps(value, ensure_ascii=False))
    language = "ar" if direction == "rtl" else "en"
    text_align = "right" if direction == "rtl" else "left"
    accent = settings.accent_color
    accent_soft = _blend_with_white(accent, 0.88)
    accent_border = _blend_with_white(accent, 0.66)
    timestamp = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    title = escape(settings.title or "JSON Document")
    subtitle = escape(settings.subtitle)
    header_value = settings.header_text or settings.title or "JSON Document"
    header_text = escape(header_value)
    footer_text = escape(settings.footer_text)
    watermark = escape(settings.watermark)

    title_block = [f'<h1 dir="auto">{title}</h1>']
    if subtitle:
        title_block.append(f'<p class="subtitle" dir="auto">{subtitle}</p>')
    if settings.include_timestamp:
        title_block.append(f'<p class="generated-at">Generated {timestamp}</p>')

    page_number_rule = 'content: counter(page) " / " counter(pages);' if settings.include_page_numbers else "content: none;"
    footer_rule = f'@bottom-center {{ content: {_css_string(settings.footer_text)}; font-family: "Noto Sans", "Noto Sans Arabic", sans-serif; font-size: 8pt; color: #858694; vertical-align: middle; }}' if footer_text else ""
    watermark_html = f'<div class="watermark" dir="auto">{watermark}</div>' if watermark else ""
    footer_html = f'<div class="running-footer" dir="auto">{footer_text}</div>' if footer_text else '<div class="running-footer"></div>'

    page_size = f"{settings.page_size} {settings.orientation}"
    if settings.layout == "table":
        sheets = spreadsheet_sections(value)
        width, height = table_geometry(sheets, settings)
        page_size = f"{width}mm {height}mm"
        body_html = render_spreadsheet(sheets, settings, preview=preview)
    else:
        body_html = _render_body(_preview_sample(value, [600]) if preview else value, settings)
    preview_notice = '<p class="preview-notice">Quick preview · sample of your data. Export includes the complete JSON.</p>' if preview else ''


    css = f"""
        @page {{
            size: {page_size};
            margin: {settings.margin_mm}mm;
            @top-center {{ content: {_css_string(header_value)}; font-family: "Noto Sans", "Noto Sans Arabic", sans-serif; font-size: 8pt; color: #6f7080; vertical-align: middle; }}
            {footer_rule}
            @bottom-right {{ {page_number_rule} direction: ltr; unicode-bidi: isolate; font-family: "Noto Sans", sans-serif; font-size: 8pt; color: #78798a; }}
        }}

        * {{ box-sizing: border-box; }}
        html {{
            font-family: "Noto Naskh Arabic", "Noto Sans Arabic", "Amiri", "DejaVu Sans", sans-serif;
            font-size: {settings.font_size}pt;
            color: #20212b;
            line-height: 1.58;
            font-kerning: normal;
            font-feature-settings: "rlig" 1, "calt" 1, "kern" 1;
        }}
        body {{
            margin: 0;
            direction: {direction};
            text-align: {text_align};
            background: #ffffff;
        }}
        bdi {{ unicode-bidi: isolate; }}
        .running-header {{
            display: none;
            width: 100%;
            padding-bottom: 2.2mm;
            border-bottom: 0.25mm solid #e9e9ef;
            color: #6f7080;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 8pt;
            text-align: {text_align};
        }}
        .running-footer {{
            display: none;
            width: 100%;
            padding-top: 2mm;
            color: #858694;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 7.5pt;
            text-align: center;
        }}
        .document-title {{
            border-bottom: 0.55mm solid {accent};
            padding: 0 0 5mm;
            margin: 0 0 7mm;
        }}
        h1 {{
            margin: 0;
            color: #171821;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 25pt;
            line-height: 1.2;
            letter-spacing: -0.02em;
        }}
        .subtitle {{
            margin: 2mm 0 0;
            color: #666777;
            font-size: 11pt;
        }}
        .generated-at {{
            margin: 2.2mm 0 0;
            color: #9697a4;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 7.8pt;
            direction: ltr;
            text-align: {text_align};
        }}
        .report-section {{
            margin: 0 0 5.5mm;
            break-inside: auto;
        }}
        .report-section .report-section {{
            margin-top: 4.2mm;
            padding-inline-start: 4mm;
            border-inline-start: 0.65mm solid {accent_border};
        }}
        .section-heading {{
            color: #262733;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-weight: 700;
            line-height: 1.3;
            margin: 0 0 2.8mm;
            break-after: avoid;
        }}
        h2.section-heading {{ font-size: 15pt; }}
        h3.section-heading {{ font-size: 12.5pt; color: {accent}; }}
        h4.section-heading, h5.section-heading {{ font-size: 11pt; color: #555667; }}
        .kv-grid {{
            border: 0.25mm solid #e6e6ed;
            border-radius: 2.4mm;
            overflow: hidden;
            break-inside: auto;
            background: #ffffff;
        }}
        .kv-row {{
            display: grid;
            grid-template-columns: minmax(34mm, 0.85fr) minmax(55mm, 1.65fr);
            border-bottom: 0.25mm solid #ececf1;
            break-inside: avoid;
        }}
        .kv-row:last-child {{ border-bottom: none; }}
        .kv-key, .kv-value {{
            padding: 2.6mm 3.2mm;
            overflow-wrap: anywhere;
            white-space: pre-wrap;
        }}
        .kv-key {{
            color: #606171;
            background: #f8f8fb;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-weight: 650;
        }}
        .kv-value {{ color: #242530; }}
        .value-number {{ color: #146c56; font-variant-numeric: tabular-nums; }}
        .value-boolean {{ color: {accent}; font-weight: 700; }}
        .value-null {{ color: #9a6f32; font-style: italic; }}
        .value-string {{ color: #242530; }}
        .table-layout .document-title {{ padding-bottom: 3mm; margin-bottom: 4mm; }}
        .table-layout h1 {{ font-size: 20pt; }}
        .sheet-heading {{ font-size: 13pt; margin: 4mm 0 1.5mm; break-after: avoid; }}
        .sheet-count {{ color: #6f7080; font-size: 9pt; margin: 1mm 0; }}
        .spreadsheet-wrap {{ width: 100%; margin: 0 0 5mm; }}
        .spreadsheet {{ width: 100%; table-layout: fixed; border-collapse: collapse; direction: {direction}; font-family: "Noto Sans", "Noto Sans Arabic", "DejaVu Sans", sans-serif; font-size: 1em; line-height: 1.35; }}
        .spreadsheet thead {{ display: table-header-group; }}
        .spreadsheet tr {{ break-inside: avoid; page-break-inside: avoid; }}
        .spreadsheet th, .spreadsheet td {{ border: 0.22mm solid #c8cbd1; padding: 0.9mm 1.5mm; vertical-align: middle; text-align: {text_align}; overflow-wrap: anywhere; white-space: pre-wrap; }}
        .spreadsheet th {{ padding-block: 1.2mm; background: #e9ebef; font-family: "Noto Sans", "Noto Sans Arabic", "DejaVu Sans", sans-serif; font-weight: 700; color: #22252b; border-bottom: 0.45mm solid #90949c; }}
        .spreadsheet td {{ color: #202124; background: #fff; }}
        .spreadsheet td.number {{ text-align: end; font-variant-numeric: tabular-nums; }}
        .spreadsheet.zebra tr:nth-child(even) td {{ background: #f7f8fa; }}
        .preview-notice {{ font: 11px/1.4 sans-serif; color: #61646d; padding: 8px 0; margin: 0 0 12px; }}
        @media screen {{
            html {{ background: #fff; font-size: {settings.font_size}pt; }}
            body {{ padding: 16px; min-width: 0; }}
            .document-title {{ padding-bottom: 10px; margin-bottom: 14px; }}
            h1 {{ font-size: 19pt; }}
            .running-header {{ display: block; margin-bottom: 12px; }}
            .spreadsheet-wrap {{ overflow-x: auto; }}
            .spreadsheet {{ min-width: var(--table-min-width); }}
            .watermark {{ display: none; }}
        }}
        .table-wrap {{
            width: 100%;
            border: 0.25mm solid #dedee7;
            border-radius: 2.4mm;
            overflow: hidden;
            margin: 1.5mm 0 4mm;
        }}
        .data-table {{
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            direction: {direction};
            font-size: 0.88em;
        }}
        .data-table thead {{ display: table-header-group; }}
        .data-table th {{
            background: {accent};
            color: #ffffff;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-weight: 700;
            padding: 2.5mm 2.8mm;
            text-align: {text_align};
            vertical-align: middle;
            overflow-wrap: anywhere;
        }}
        .data-table td {{
            padding: 2.4mm 2.8mm;
            border-top: 0.25mm solid #e8e8ef;
            vertical-align: middle;
            text-align: {text_align};
            overflow-wrap: anywhere;
            white-space: pre-wrap;
        }}
        .data-table.zebra tbody tr:nth-child(even) td {{ background: #f8f8fb; }}
        .array-pills {{ display: flex; flex-wrap: wrap; gap: 2mm; }}
        .array-pill {{
            display: inline-block;
            padding: 1.5mm 3mm;
            background: {accent_soft};
            color: #393944;
            border: 0.25mm solid {accent_border};
            border-radius: 99mm;
        }}
        .array-cards, .card-grid {{ display: block; }}
        .array-card, .data-card {{
            display: grid;
            grid-template-columns: 10mm 1fr;
            gap: 3mm;
            padding: 3.2mm;
            margin: 0 0 3mm;
            border: 0.25mm solid #e3e3eb;
            border-radius: 2.8mm;
            background: #ffffff;
            break-inside: avoid;
        }}
        .item-index {{
            width: 8mm;
            height: 8mm;
            border-radius: 50%;
            background: {accent};
            color: #ffffff;
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 8pt;
            font-weight: 700;
        }}
        .array-card-body .report-section {{ margin-bottom: 0; }}
        .data-card {{ display: block; padding: 0; overflow: hidden; }}
        .data-card-heading {{
            padding: 2.8mm 3.4mm;
            background: {accent_soft};
            color: #30313c;
            border-bottom: 0.25mm solid {accent_border};
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 11pt;
            font-weight: 700;
        }}
        .data-card-body {{ padding: 3.4mm; }}
        .data-card-body .kv-grid {{ border: none; }}
        .card-scalar {{ font-size: 13pt; }}
        .outline-node {{
            margin: 0 0 2.2mm;
            padding-inline-start: 3.6mm;
            border-inline-start: 0.6mm solid {accent_border};
        }}
        .outline-title {{
            display: flex;
            align-items: center;
            gap: 2.4mm;
            margin-bottom: 1.5mm;
            color: #2a2b36;
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-weight: 700;
        }}
        .outline-meta {{
            color: #8a8b98;
            font-size: 7.5pt;
            font-weight: 500;
            direction: ltr;
        }}
        .outline-leaf {{
            display: flex;
            flex-wrap: wrap;
            gap: 1.5mm;
            padding: 1.2mm 0;
            break-inside: avoid;
        }}
        .outline-key {{ color: #565765; font-weight: 650; }}
        .outline-separator {{ color: #9a9ba7; }}
        .source-code {{
            direction: ltr;
            text-align: left;
            border: 0.25mm solid #dcdce6;
            border-radius: 2.4mm;
            overflow: hidden;
            background: #171821;
            color: #e9e9f0;
            font-family: "DejaVu Sans Mono", "Noto Sans Arabic", monospace;
            font-size: 8.2pt;
            line-height: 1.55;
        }}
        .source-line {{
            display: grid;
            grid-template-columns: 11mm 1fr;
            min-height: 5.4mm;
            break-inside: avoid;
        }}
        .source-number {{
            padding: 0.7mm 2mm;
            color: #737586;
            background: #111219;
            border-right: 0.25mm solid #2c2d38;
            text-align: right;
            user-select: none;
        }}
        .source-line code {{
            display: block;
            padding: 0.7mm 2.4mm;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
            unicode-bidi: plaintext;
        }}
        .source-code .nt {{ color: #b9a9ff; }}
        .source-code .s2 {{ color: #b9e3a4; }}
        .source-code .mi, .source-code .mf {{ color: #f3c78e; }}
        .source-code .kc {{ color: #88c7ff; font-weight: 700; }}
        .source-code .p {{ color: #9b9dab; }}
        .ledger-table .path-cell {{ direction: ltr; text-align: left; font-family: "DejaVu Sans Mono", monospace; font-size: 0.85em; }}
        .ledger-table .type-cell {{ direction: ltr; text-align: center; color: #777886; width: 18mm; }}
        .scalar-block {{
            display: flex;
            gap: 2mm;
            padding: 2.6mm 3mm;
            border: 0.25mm solid #e5e5ec;
            border-radius: 2.2mm;
            background: #ffffff;
        }}
        .inline-label {{ color: #686977; font-weight: 650; }}
        .empty-state, .depth-limit, .layout-note {{
            padding: 3mm 3.4mm;
            border: 0.25mm dashed #d5d5df;
            border-radius: 2mm;
            color: #7b7c89;
            background: #fafafd;
        }}
        .layout-note {{
            margin-bottom: 4mm;
            border-style: solid;
            border-color: {accent_border};
            background: {accent_soft};
            color: #4e4f5d;
        }}
        .watermark {{
            position: fixed;
            top: 44%;
            left: 9%;
            width: 82%;
            text-align: center;
            transform: rotate(-34deg);
            color: rgba(75, 76, 91, 0.09);
            font-family: "Noto Sans Arabic", "DejaVu Sans", sans-serif;
            font-size: 54pt;
            font-weight: 800;
            z-index: -1;
        }}
    """

    return f"""<!doctype html>
<html lang="{language}" dir="{direction}">
<head>
    <meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src 'none'">
    <title>{title}</title>
    <style>{css}</style>
</head>
<body class="{'table-layout' if settings.layout == 'table' else 'document-layout'}">
    <div class="running-header" dir="auto">{header_text}</div>
    {footer_html}
    {watermark_html}
    <header class="document-title">{''.join(title_block)}</header>
    <main>{preview_notice}{body_html}</main>
</body>
</html>"""



def generate_pdf(value: Any, raw_json: str, settings: PdfSettings) -> bytes:
    from .chromium_renderer import render_pdf
    return render_pdf(build_document_html(value, raw_json, settings))
