from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TextBlock:
    text: str
    page: int
    x0: float
    y0: float
    x1: float
    y1: float
    font_size: float
    font_name: str
    is_bold: bool


@dataclass
class ContentItem:
    type: str
    data: Any


@dataclass
class Section:
    level: int
    heading: str
    page: int
    content: list[ContentItem] = field(default_factory=list)
    subsections: list[Section] = field(default_factory=list)

    @property
    def content_text(self) -> str:
        parts = []
        for item in self.content:
            if item.type == "paragraph":
                parts.append(str(item.data))
            elif item.type == "list":
                if isinstance(item.data, dict):
                    parts.append("\n".join(f"- {li}" for li in item.data.get("items", [])))
                else:
                    parts.append("\n".join(f"- {li}" for li in item.data))
            elif item.type == "table":
                for row in item.data:
                    parts.append(" | ".join(str(cell) if cell else "" for cell in row))
        return "\n".join(parts)

    @property
    def content_hash(self) -> str:
        import hashlib
        return hashlib.sha256(self.content_text.encode('utf-8')).hexdigest()

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "heading": self.heading,
            "page": self.page,
            "content_hash": self.content_hash,
            "content": [
                {"type": item.type, **self._serialize_content(item)}
                for item in self.content
            ],
            "subsections": [sub.to_dict() for sub in self.subsections],
        }

    @staticmethod
    def _serialize_content(item: ContentItem) -> dict:
        if item.type == "paragraph":
            return {"text": item.data}
        if item.type == "list":
            if isinstance(item.data, dict):
                return {"items": item.data["items"], "ordered": item.data.get("ordered", False)}
            return {"items": item.data, "ordered": False}
        if item.type == "table":
            return {"rows": item.data}
        return {"data": item.data}


@dataclass
class ParsedDocument:
    title: str
    source: str
    page_count: int
    used_ocr: bool
    sections: list[Section] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "source": self.source,
            "page_count": self.page_count,
            "used_ocr": self.used_ocr,
            "sections": [section.to_dict() for section in self.sections],
        }
