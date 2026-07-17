from __future__ import annotations

import json
from pathlib import Path

from pdf_parser.models import ParsedDocument


def export_json(document: ParsedDocument, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(document.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path
