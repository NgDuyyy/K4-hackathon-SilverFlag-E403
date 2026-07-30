from app.database import init_db
from app.repositories.lecture_repository import create_lecture, get_lecture
from app.repositories.slide_repository import list_slides, upsert_slides
from app.schemas import LectureRecord, SlideRecord


def test_lecture_and_slide_roundtrip():
    init_db()
    create_lecture(
        LectureRecord(
            lecture_id="lecture_001",
            title="Demo",
            source_filename="demo.pdf",
            source_hash="abc",
            total_slides=1,
            processing_status="ready",
        )
    )
    upsert_slides(
        "lecture_001",
        [
            SlideRecord(
                lecture_id="lecture_001",
                slide_id=1,
                title="Intro",
                raw_text="Definition of supply chain risk",
                keywords=["supply", "risk"],
            )
        ],
    )

    assert get_lecture("lecture_001").title == "Demo"
    assert list_slides("lecture_001")[0].title == "Intro"
    assert get_lecture("missing") is None
