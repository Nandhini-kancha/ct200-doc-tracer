from __future__ import annotations

import re
from pathlib import Path

import fitz
import pdfplumber

from pdf_parser.models import ContentItem, ParsedDocument, Section, TextBlock
from pdf_parser.structure.heading_detector import HeadingDetector
from pdf_parser.structure.hierarchy_builder import HierarchyBuilder
from pdf_parser.structure.list_detector import ListDetector


class PDFParsingPipeline:
    """Extract hierarchical structure from PDF documents."""

    HEADING_NUMBER_PATTERN = re.compile(
        r"^(\d+(?:\.\d+)*\.?)\s+(.+)$|^(Section|Chapter|Appendix)\s+(\d+[\.\d]*)\s*[:\.]?\s*(.*)$",
        re.IGNORECASE,
    )
    BULLET_PATTERN = re.compile(r"^[\u2022\u2023\u25E6\u2043\u2219\-\*\u2013\u2014]\s+")
    ORDERED_LIST_PATTERN = re.compile(r"^(\(?[a-zA-Z\d]+[\)\.]|\d+[\.\)])\s+")

    def __init__(self, use_ocr: bool = False, ocr_lang: str = "eng"):
        self.use_ocr = use_ocr
        self.ocr_lang = ocr_lang
        self.heading_detector = HeadingDetector()
        self.list_detector = ListDetector()
        self.hierarchy_builder = HierarchyBuilder()

    def parse(self, pdf_path: str | Path) -> ParsedDocument:
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        blocks = self._extract_text_blocks(pdf_path)
        used_ocr = False

        if self._needs_ocr(blocks):
            if not self.use_ocr:
                raise ValueError(
                    "PDF appears to be scanned or image-based. Re-run with --ocr enabled."
                )
            blocks = self._extract_with_ocr(pdf_path)
            used_ocr = True

        tables_by_page = self._extract_tables(pdf_path)
        classified = self._classify_blocks(blocks)
        sections = self.hierarchy_builder.build(classified, tables_by_page)

        page_count = self._page_count(pdf_path)
        title = self._infer_title(sections, blocks)

        return ParsedDocument(
            title=title,
            source=str(pdf_path),
            page_count=page_count,
            used_ocr=used_ocr,
            sections=sections,
        )

    def _page_count(self, pdf_path: Path) -> int:
        with fitz.open(pdf_path) as doc:
            return len(doc)

    def _extract_text_blocks(self, pdf_path: Path) -> list[TextBlock]:
        blocks: list[TextBlock] = []

        with fitz.open(pdf_path) as doc:
            for page_index, page in enumerate(doc):
                page_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
                for block in page_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    for line in block.get("lines", []):
                        spans = line.get("spans", [])
                        if not spans:
                            continue

                        text = "".join(span.get("text", "") for span in spans).strip()
                        if not text:
                            continue

                        primary = max(spans, key=lambda s: len(s.get("text", "")))
                        font_size = float(primary.get("size", 12))
                        font_name = str(primary.get("font", ""))
                        is_bold = "bold" in font_name.lower() or "black" in font_name.lower()

                        x0 = min(span["bbox"][0] for span in spans)
                        y0 = min(span["bbox"][1] for span in spans)
                        x1 = max(span["bbox"][2] for span in spans)
                        y1 = max(span["bbox"][3] for span in spans)

                        blocks.append(
                            TextBlock(
                                text=text,
                                page=page_index + 1,
                                x0=x0,
                                y0=y0,
                                x1=x1,
                                y1=y1,
                                font_size=font_size,
                                font_name=font_name,
                                is_bold=is_bold,
                            )
                        )

        blocks.sort(key=lambda b: (b.page, b.y0, b.x0))
        return blocks

    def _needs_ocr(self, blocks: list[TextBlock]) -> bool:
        if not blocks:
            return True
        meaningful = [b for b in blocks if len(b.text.strip()) > 2]
        return len(meaningful) < 3

    def _extract_with_ocr(self, pdf_path: Path) -> list[TextBlock]:
        try:
            import pytesseract
            from pdf2image import convert_from_path
        except ImportError as exc:
            raise ImportError(
                "OCR dependencies missing. Install pytesseract and pdf2image, "
                "and ensure Tesseract OCR is installed on your system."
            ) from exc

        blocks: list[TextBlock] = []
        images = convert_from_path(str(pdf_path), dpi=300)

        for page_index, image in enumerate(images):
            data = pytesseract.image_to_data(
                image, lang=self.ocr_lang, output_type=pytesseract.Output.DICT
            )
            line_map: dict[tuple[int, int, int], list[str]] = {}

            for i, text in enumerate(data["text"]):
                cleaned = text.strip()
                if not cleaned:
                    continue
                key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
                line_map.setdefault(key, []).append(cleaned)

            for key in sorted(line_map.keys()):
                line_text = " ".join(line_map[key]).strip()
                if line_text:
                    blocks.append(
                        TextBlock(
                            text=line_text,
                            page=page_index + 1,
                            x0=0,
                            y0=float(key[2]),
                            x1=0,
                            y1=float(key[2]),
                            font_size=12.0,
                            font_name="OCR",
                            is_bold=False,
                        )
                    )

        return blocks

    def _extract_tables(self, pdf_path: Path) -> dict[int, list[list[list[str | None]]]]:
        tables_by_page: dict[int, list[list[list[str | None]]]] = {}

        with pdfplumber.open(pdf_path) as pdf:
            for page_index, page in enumerate(pdf.pages):
                tables = page.extract_tables()
                if tables:
                    tables_by_page[page_index + 1] = tables

        return tables_by_page

    def _classify_blocks(
        self, blocks: list[TextBlock]
    ) -> list[tuple[str, TextBlock | ContentItem, int | None]]:
        if not blocks:
            return []

        body_size = self.heading_detector.estimate_body_font_size(blocks)
        title_text = self._detect_title_text(blocks)
        classified: list[tuple[str, TextBlock | ContentItem, int | None]] = []

        for block in blocks:
            if title_text and block.text.strip() == title_text and block.page == 1:
                continue

            heading_level = self.heading_detector.detect_level(
                block, body_size=body_size, pattern=self.HEADING_NUMBER_PATTERN
            )
            if heading_level is not None:
                classified.append(("heading", block, heading_level))
                continue

            if self.list_detector.is_list_item(block.text):
                classified.append(("list", ContentItem("list", block.text), None))
                continue

            classified.append(("paragraph", ContentItem("paragraph", block.text), None))

        return classified

    def _detect_title_text(self, blocks: list[TextBlock]) -> str | None:
        page_one = [b for b in blocks if b.page == 1]
        if not page_one:
            return None
        largest = max(page_one, key=lambda b: b.font_size)
        if largest.font_size >= 16 or len(largest.text.split()) <= 8:
            return largest.text.strip()
        return None

    def _infer_title(self, sections: list[Section], blocks: list[TextBlock]) -> str:
        title = self._detect_title_text(blocks)
        if title:
            return title

        if sections:
            return sections[0].heading

        if blocks:
            return max(blocks, key=lambda b: b.font_size).text.strip()

        return "Untitled Document"
