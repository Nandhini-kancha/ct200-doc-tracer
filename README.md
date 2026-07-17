# PDF Parsing Pipeline — Assignment

Build a pipeline that extracts a PDF document while preserving its hierarchical structure: headings, sections, subsections, lists, tables, and other structural elements.

## Quick start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

For OCR on scanned PDFs, also install [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) on your system.

### 2. Add your PDF

Place your assignment PDF in the `input/` folder, or pass the path directly:

```bash
python main.py input/your_document.pdf
```

### 3. Run the parser

```bash
python main.py input/your_document.pdf
```

Outputs are written to `output/`:

- `your_document.json` — structured hierarchy
- `your_document.md` — readable Markdown reconstruction

### 4. Test with sample PDF (optional)

If you don't have the PDF yet:

```bash
python scripts/create_sample_pdf.py
python main.py input/sample_document.pdf
```

## OCR for scanned PDFs

```bash
python main.py input/scanned_document.pdf --ocr
```

## How it works

1. **Text extraction** — PyMuPDF reads text blocks with font size, position, and style metadata.
2. **Heading detection** — Uses font size ratios, bold styling, and numbered patterns (`1.`, `1.1`, `Section 2`).
3. **List detection** — Identifies bullet and numbered list items.
4. **Table extraction** — pdfplumber extracts tabular data per page.
5. **Hierarchy building** — Nests sections, attaches content and tables to the correct section.
6. **Export** — JSON and Markdown outputs for review and submission.

## Project structure

```
AI ENGINEER/
├── main.py                 # CLI entry point
├── requirements.txt
├── input/                  # Put your PDF here
├── output/                 # Parsed JSON + Markdown
├── pdf_parser/
│   ├── pipeline.py         # Main orchestration
│   ├── models.py           # Data structures
│   ├── structure/          # Heading, list, hierarchy logic
│   └── output/             # JSON and Markdown exporters
└── scripts/
    └── create_sample_pdf.py
```

## Output format (JSON)

```json
{
  "title": "Document Title",
  "sections": [
    {
      "level": 1,
      "heading": "1. Introduction",
      "content": [
        {"type": "paragraph", "text": "..."},
        {"type": "list", "items": ["..."], "ordered": false}
      ],
      "subsections": []
    }
  ]
}
```

## Notes

## How to Run the API

### 1. Set Environment Variables
For generating test cases using OpenAI:
```bash
export OPENAI_API_KEY="your-api-key-here"
```

### 2. Start the FastAPI Server
```bash
uvicorn api.main:app --reload
```
The API will be available at `http://127.0.0.1:8000`. You can access the interactive Swagger documentation at `http://127.0.0.1:8000/docs`.

### 3. Testing the V1 -> V2 Re-ingestion Flow
1. **Ingest V1**: Upload `ct200_manual.pdf` to the `/ingest` endpoint.
2. **Make a Selection**: Fetch the nodes using `/versions/1/sections` and create a selection via POST `/selections`.
3. **Generate**: Trigger `/selections/{sel_id}/generate` to create the test cases.
4. **Ingest V2**: Upload `ct200_manual_v2.pdf` to the `/ingest` endpoint. This creates Version 2.
5. **Check Staleness**: Hit `/selections/{sel_id}/testcases` to retrieve the test cases generated in V1. The API will compare the logical paths against V2 and return `stale: true` if the underlying content changed.

## Running Tests
Run the unit tests (verifying edge cases like duplicate headings and content hashing):
```bash
pytest tests/
```
