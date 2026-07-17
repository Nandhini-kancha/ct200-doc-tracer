from __future__ import annotations

from pdf_parser.models import ContentItem, Section, TextBlock
from pdf_parser.structure.list_detector import ListDetector


class HierarchyBuilder:
    def __init__(self) -> None:
        self.list_detector = ListDetector()

    def build(
        self,
        classified: list[tuple[str, TextBlock | ContentItem, int | None]],
        tables_by_page: dict[int, list[list[list[str | None]]]],
    ) -> list[Section]:
        root_sections: list[Section] = []
        stack: list[Section] = []
        pending_list: list[str] | None = None
        pending_ordered: bool = False

        def flush_list(target: Section) -> None:
            nonlocal pending_list, pending_ordered
            if pending_list:
                target.content.append(
                    ContentItem(
                        "list",
                        {"items": pending_list, "ordered": pending_ordered},
                    )
                )
                pending_list = None
                pending_ordered = False

        for kind, item, heading_level in classified:
            if kind == "list" and isinstance(item, ContentItem):
                text = str(item.data)
                normalized = self.list_detector.normalize_item(text)
                if pending_list is None:
                    pending_list = []
                    pending_ordered = self.list_detector.is_ordered(text)
                pending_list.append(normalized)
                continue

            if pending_list is not None:
                if stack:
                    flush_list(stack[-1])
                elif root_sections:
                    flush_list(root_sections[-1])
                else:
                    pending_list = None

            if kind == "heading" and isinstance(item, TextBlock):
                level = heading_level or 1
                section = Section(level=level, heading=item.text.strip(), page=item.page)

                while stack and stack[-1].level >= level:
                    stack.pop()

                if stack:
                    stack[-1].subsections.append(section)
                else:
                    root_sections.append(section)

                stack.append(section)
                continue

            if kind == "paragraph" and isinstance(item, ContentItem):
                paragraph = ContentItem("paragraph", item.data)
                if stack:
                    stack[-1].content.append(paragraph)
                elif root_sections:
                    root_sections[-1].content.append(paragraph)
                else:
                    root_sections.append(
                        Section(level=1, heading="Document", page=1, content=[paragraph])
                    )
                    stack.append(root_sections[-1])

        if pending_list is not None:
            if stack:
                flush_list(stack[-1])
            elif root_sections:
                flush_list(root_sections[-1])

        self._attach_tables(root_sections, tables_by_page)
        return root_sections

    def _attach_tables(
        self,
        sections: list[Section],
        tables_by_page: dict[int, list[list[list[str | None]]]],
    ) -> None:
        if not sections or not tables_by_page:
            return

        for page, tables in sorted(tables_by_page.items()):
            target = self._find_section_for_page(sections, page)
            for table in tables:
                cleaned = [
                    [cell.strip() if isinstance(cell, str) else (cell or "") for cell in row]
                    for row in table
                    if any(cell for cell in row)
                ]
                if cleaned:
                    target.content.append(ContentItem("table", cleaned))

    def _find_section_for_page(self, sections: list[Section], page: int) -> Section:
        candidates: list[Section] = []

        def walk(nodes: list[Section]) -> None:
            for node in nodes:
                if node.page <= page:
                    candidates.append(node)
                walk(node.subsections)

        walk(sections)
        return candidates[-1] if candidates else sections[0]
