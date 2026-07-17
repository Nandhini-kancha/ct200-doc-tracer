from __future__ import annotations

import re
from statistics import median

from pdf_parser.models import TextBlock


class HeadingDetector:
    """Detect heading levels from font metadata and numbering patterns."""

    def estimate_body_font_size(self, blocks: list[TextBlock]) -> float:
        sizes = [block.font_size for block in blocks if len(block.text.split()) >= 3]
        if not sizes:
            sizes = [block.font_size for block in blocks]
        return float(median(sizes)) if sizes else 12.0

    def detect_level(
        self,
        block: TextBlock,
        body_size: float,
        pattern: re.Pattern[str],
    ) -> int | None:
        text = block.text.strip()
        if not text or len(text) > 200:
            return None

        numbered_level = self._level_from_numbering(text, pattern)
        if numbered_level is not None:
            size_ratio = block.font_size / body_size if body_size else 1.0
            if size_ratio >= 1.08 or block.is_bold:
                return numbered_level
            return None

        size_ratio = block.font_size / body_size if body_size else 1.0

        if size_ratio >= 1.45 or (size_ratio >= 1.25 and block.is_bold):
            return 1
        if size_ratio >= 1.2 or (size_ratio >= 1.08 and block.is_bold):
            return 2
        if block.is_bold and size_ratio >= 1.02 and len(text.split()) <= 12:
            return 3

        if block.is_bold and len(text.split()) <= 8 and text.isupper():
            return 2

        return None

    def _level_from_numbering(self, text: str, pattern: re.Pattern[str]) -> int | None:
        match = pattern.match(text)
        if not match:
            return None

        if match.group(1):
            number_part = match.group(1).rstrip(".")
            depth = number_part.count(".") + 1
            return min(depth, 4)

        keyword = (match.group(3) or "").lower()
        if keyword in {"chapter", "section"}:
            return 1
        if keyword == "appendix":
            return 2

        return 2
