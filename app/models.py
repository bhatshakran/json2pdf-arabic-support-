from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


LayoutMode = Literal["report", "outline", "table", "cards", "source", "ledger"]
PageSize = Literal["A3", "A4", "A5", "Letter", "Legal"]
Orientation = Literal["portrait", "landscape"]
TextDirection = Literal["auto", "rtl", "ltr"]


class PdfSettings(BaseModel):
    title: str = Field(default="JSON Document", max_length=160)
    subtitle: str = Field(default="", max_length=240)
    layout: LayoutMode = "report"
    page_size: PageSize = "A4"
    orientation: Orientation = "portrait"
    direction: TextDirection = "auto"
    font_size: int = Field(default=11, ge=8, le=18)
    margin_mm: int = Field(default=16, ge=8, le=32)
    accent_color: str = "#6757f5"
    include_page_numbers: bool = True
    include_timestamp: bool = True
    zebra_rows: bool = True
    header_text: str = Field(default="", max_length=140)
    footer_text: str = Field(default="", max_length=180)
    watermark: str = Field(default="", max_length=80)

    @field_validator("accent_color")
    @classmethod
    def validate_accent_color(cls, value: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("accent_color must be a six-digit hexadecimal color")
        return value.lower()

    @field_validator("title", "subtitle", "header_text", "footer_text", "watermark")
    @classmethod
    def strip_control_characters(cls, value: str) -> str:
        return "".join(ch for ch in value.strip() if ch in "\n\t" or ord(ch) >= 32)


class PdfExportRequest(BaseModel):
    json_text: str = Field(min_length=1, max_length=5_000_000)
    file_name: str = Field(default="json-document.pdf", min_length=1, max_length=160)
    settings: PdfSettings = Field(default_factory=PdfSettings)

    @field_validator("file_name")
    @classmethod
    def normalize_file_name(cls, value: str) -> str:
        cleaned = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', "-", value.strip()).strip(" .-")
        if not cleaned:
            cleaned = "json-document"
        if not cleaned.lower().endswith(".pdf"):
            cleaned += ".pdf"
        return cleaned[:160]
