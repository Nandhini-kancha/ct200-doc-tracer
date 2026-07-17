#!/usr/bin/env python3
"""CLI for the PDF hierarchical parsing pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdf_parser.output.json_exporter import export_json
from pdf_parser.output.markdown_exporter import export_markdown
from pdf_parser.pipeline import PDFParsingPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Parse a PDF and reconstruct its hierarchical document structure."
    )
    parser.add_argument(
        "pdf",
        nargs="?",
        help="Path to the input PDF file (defaults to first PDF in input/)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default="output",
        help="Directory for JSON and Markdown output (default: output)",
    )
    parser.add_argument(
        "--ocr",
        action="store_true",
        help="Enable OCR for scanned/image-based PDFs",
    )
    parser.add_argument(
        "--ocr-lang",
        default="eng",
        help="Tesseract language code for OCR (default: eng)",
    )
    return parser


def resolve_pdf_path(pdf_arg: str | None) -> Path:
    if pdf_arg:
        return Path(pdf_arg)

    input_dir = Path("input")
    if input_dir.is_dir():
        pdfs = sorted(input_dir.glob("*.pdf"))
        if pdfs:
            return pdfs[0]

    raise FileNotFoundError(
        "No PDF provided. Pass a path: python main.py your_document.pdf "
        "or place a PDF in the input/ folder."
    )


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        pdf_path = resolve_pdf_path(args.pdf)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pipeline = PDFParsingPipeline(use_ocr=args.ocr, ocr_lang=args.ocr_lang)

    try:
        document = pipeline.parse(pdf_path)
    except Exception as exc:
        print(f"Parsing failed: {exc}", file=sys.stderr)
        return 1

    stem = pdf_path.stem
    json_path = export_json(document, output_dir / f"{stem}.json")
    md_path = export_markdown(document, output_dir / f"{stem}.md")

    print(f"Parsed: {pdf_path}")
    print(f"  Title: {document.title}")
    print(f"  Pages: {document.page_count}")
    print(f"  OCR used: {document.used_ocr}")
    print(f"  Top-level sections: {len(document.sections)}")
    print(f"  JSON: {json_path}")
    print(f"  Markdown: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
