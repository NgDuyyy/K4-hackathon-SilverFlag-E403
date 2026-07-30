from pathlib import Path

import fitz

from app.database import init_db
from app.repositories.slide_repository import list_slides
from app.services.parser_service import process_lecture_file


def test_process_pdf_creates_slide_records_and_markdown(tmp_path):
    init_db()
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "EOQ formula")
    doc.save(pdf_path)
    doc.close()

    result = process_lecture_file(pdf_path, lecture_id="lecture_pdf")

    slides = list_slides("lecture_pdf")
    assert result.total_slides == 1
    assert slides[0].slide_id == 1
    assert "EOQ" in slides[0].raw_text
    lecture_md = Path("unused")
    from app.config import get_settings

    lecture_md = get_settings().lectures_dir / "lecture_pdf" / "lecture.md"
    assert lecture_md.exists()
