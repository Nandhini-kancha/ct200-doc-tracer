"""Create a sample PDF for testing the parsing pipeline."""

from __future__ import annotations

from pathlib import Path

import fitz


def create_sample_pdf(output_path: Path) -> Path:
    doc = fitz.open()
    page = doc.new_page()

    y = 72
    page.insert_text((72, y), "Engineering Safety Manual", fontsize=20, fontname="helv")
    y += 40

    page.insert_text((72, y), "1. Introduction", fontsize=16, fontname="helv")
    y += 28
    page.insert_text(
        (72, y),
        "This document defines safety requirements for engineering operations.",
        fontsize=11,
        fontname="helv",
    )
    y += 24
    page.insert_text((90, y), "- Follow all regulatory guidelines", fontsize=11, fontname="helv")
    y += 18
    page.insert_text((90, y), "- Report incidents within 24 hours", fontsize=11, fontname="helv")
    y += 30

    page.insert_text((72, y), "1.1 Scope", fontsize=13, fontname="helv")
    y += 24
    page.insert_text(
        (72, y),
        "Applies to all personnel working on active project sites.",
        fontsize=11,
        fontname="helv",
    )
    y += 30

    page.insert_text((72, y), "2. Equipment Requirements", fontsize=16, fontname="helv")
    y += 28
    page.insert_text((72, y), "Equipment must meet the following standards:", fontsize=11, fontname="helv")
    y += 24
    page.insert_text((90, y), "1. Certified calibration records", fontsize=11, fontname="helv")
    y += 18
    page.insert_text((90, y), "2. Protective housing installed", fontsize=11, fontname="helv")

    page2 = doc.new_page()
    page2.insert_text((72, 72), "Appendix A: Inspection Table", fontsize=14, fontname="helv")
    page2.insert_text((72, 110), "Item | Requirement | Frequency", fontsize=11, fontname="helv")
    page2.insert_text((72, 130), "PPE | Mandatory | Daily", fontsize=11, fontname="helv")
    page2.insert_text((72, 150), "Alarms | Functional test | Weekly", fontsize=11, fontname="helv")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    doc.close()
    return output_path


if __name__ == "__main__":
    target = Path("input") / "sample_document.pdf"
    path = create_sample_pdf(target)
    print(f"Created sample PDF: {path}")
