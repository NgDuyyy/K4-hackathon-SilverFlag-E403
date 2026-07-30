from app.database import init_db
from app.repositories.lecture_repository import create_lecture
from app.schemas import CompletedSummaryResponse, LectureRecord, SummarizeLectureRequest
from app.services.cache_service import lookup_exact_cache, save_summary_cache


def test_exact_cache_roundtrip():
    init_db()
    create_lecture(
        LectureRecord(
            lecture_id="lecture_001",
            title="Demo",
            source_filename="demo.pdf",
            source_hash="abc",
            total_slides=2,
            processing_status="ready",
        )
    )
    request = SummarizeLectureRequest(
        lecture_id="lecture_001",
        slide_ids=[2, 1],
        query="Tóm tắt ngắn",
        summary_mode="brief",
        output_language="vi",
    )
    response = CompletedSummaryResponse(
        summary="- Demo [Slide 1]",
        selected_slide_ids=[1, 2],
        included_slide_ids=[1, 2],
        source_slides=[1, 2],
    )
    save_summary_cache(request, response)

    hit = lookup_exact_cache(request, [1, 2])

    assert hit is not None
    assert hit.summary == "- Demo [Slide 1]"
