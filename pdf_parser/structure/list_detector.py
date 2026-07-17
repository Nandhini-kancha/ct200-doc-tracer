from __future__ import annotations

import re


class ListDetector:
    BULLET_PATTERN = re.compile(r"^[\u2022\u2023\u25E6\u2043\u2219\-\*\u2013\u2014]\s+")
    ORDERED_PATTERN = re.compile(r"^(\(?[a-zA-Z\d]+[\)\.]|\d+[\.\)])\s+")

    def is_list_item(self, text: str) -> bool:
        stripped = text.strip()
        return bool(self.BULLET_PATTERN.match(stripped) or self.ORDERED_PATTERN.match(stripped))

    def normalize_item(self, text: str) -> str:
        stripped = text.strip()
        stripped = self.BULLET_PATTERN.sub("", stripped)
        stripped = self.ORDERED_PATTERN.sub("", stripped)
        return stripped.strip()

    def is_ordered(self, text: str) -> bool:
        return bool(self.ORDERED_PATTERN.match(text.strip()))
