from __future__ import annotations

from pathlib import Path

from pdf_parser.models import ContentItem, ParsedDocument, Section


def export_markdown(document: ParsedDocument, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [f"# {document.title}", ""]
    for section in document.sections:
        lines.extend(_render_section(section))

    output_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return output_path


def _render_section(section: Section) -> list[str]:
    lines = [f"{'#' * min(section.level + 1, 6)} {section.heading}", ""]

    for item in section.content:
        lines.extend(_render_content(item))

    for subsection in section.subsections:
        lines.extend(_render_section(subsection))

    return lines


def _render_content(item: ContentItem) -> list[str]:
    if item.type == "paragraph":
        return [str(item.data), ""]

    if item.type == "list":
        if isinstance(item.data, dict):
            items = item.data["items"]
            ordered = item.data.get("ordered", False)
        else:
            items = item.data
            ordered = False

        lines = []
        for index, entry in enumerate(items, start=1):
            prefix = f"{index}." if ordered else "-"
            lines.append(f"{prefix} {entry}")
        lines.append("")
        return lines

    if item.type == "table":
        rows = item.data
        if not rows:
            return []

        header = rows[0]
        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(["---"] * len(header)) + " |",
        ]
        for row in rows[1:]:
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
        return lines

    return []
