# Approach Document

## Architecture and Tools
- **FastAPI**: Provides the RESTful API for browsing, selections, and triggering generation.
- **SQLAlchemy & SQLite**: Stores the parsed document nodes. SQLite handles the complex relational structure of `Document -> Version -> SectionNodes` easily and is zero-config.
- **TinyDB**: Used as a local NoSQL document store for storing the LLM-generated test cases and their associated staleness metadata (`original_hashes`), fulfilling the NoSQL store requirement without needing an external MongoDB setup.
- **OpenAI**: Used for generating QA Test Cases.

## Hierarchy Reconstruction Strategy
The system uses the existing `pdf_parser` with an enhancement: calculating a SHA-256 `content_hash` for each section's inner content. The recursive parsing builds a `logical_path` for each node (e.g. `Device Overview/Intended Use`). 

### Irregularities & Edge Cases
1. **Duplicate Headings**: The original parser would lose uniqueness. I resolved this by keeping track of heading frequencies per parent. If a duplicate heading is found (e.g., `Introduction` appearing twice), it receives a suffix like `Introduction (1)`.
2. **Table Duplication**: The underlying `pdf_parser` sometimes repeats table data. By ensuring `content_hash` hashes all lists, paragraphs, and tables, we ensure that if this content changes, it is correctly flagged as stale.
3. **Identification of Failures**: Identified using automated unit tests (`tests/test_parser.py`) which explicitly assert that duplicate headings receive distinct paths and hash logic accurately catches modifications.

## Version Matching and Staleness Strategy
- **Matching Strategy**: Path-based matching. A node in `v1` is considered the "same logical node" in `v2` if it has the exact same `logical_path`.
- **Staleness**: When test cases are fetched for a selection, the system retrieves the latest document version. It iterates through the original selection's nodes, finding them by `logical_path` in the new version. If the `content_hash` of the new node differs from the `original_hash` saved in the NoSQL store, the entire selection is flagged as `stale: true`.
- **Known Failure Modes**: If an author changes a heading's name (e.g., "1. Device Overview" to "1. System Overview"), the path-based matcher treats it as a deleted node and a completely new node. The old selection will be marked as stale (Node removed/renamed). This is an acceptable failure mode since a heading change often indicates a semantic shift requiring QA review.

## LLM Prompt & Output Strategy
- The prompt reconstructs the specific content of selected sections and asks the LLM to output 3-5 QA test cases. 
- Retry/Validation: If the LLM output is malformed, we could use `instructor` or Pydantic structured outputs to force a schema. Currently, the prompt simply asks for clear formatting, and the output is treated as a generic string. If it fails or returns unexpected data, the client receives the raw string, but a production system would retry or strictly enforce schema.
- **Idempotency Policy**: If a user submits the exact same Selection ID for generation multiple times, the API performs an `upsert` in the NoSQL TinyDB store. It silently overwrites the previous generation for that selection. This ensures that repeating a request acts as a "regenerate" feature without cluttering the database with duplicate records for the same logical selection.

## Decision Log

**What's the one part of this system most likely to silently give wrong results without erroring? How would you catch it?**
The parsing of badly formatted PDF tables. They can produce mangled text which gets hashed normally, but is illegible to the LLM. I would catch it by tracking the LLM's confidence or doing a quick regex heuristic to detect high ratios of whitespace/garbage characters in the parsed content.

**Where did you choose simplicity over correctness because of time, and what would break first if this went to production as-is?**
I chose a purely path-based version matching strategy. In production, an author might fix a typo in a heading name, breaking the path and invalidating all test cases attached to it, causing frustration. A hybrid approach using fuzzy-matching or Tree Edit Distance would be more robust.

**Name one input (to your parser, your versioning matcher, or your LLM call) that you did not handle, and what your system does when it sees it.**
I did not handle images/figures in the PDF. The system simply ignores images entirely and only extracts the text surrounding them. If a test case depends entirely on a wiring diagram, the LLM will hallucinate or fail to generate a relevant test case because the diagram is absent from the text.
