from app.database import init_db
from app.repositories.dependency_repository import upsert_dependencies
from app.repositories.lecture_repository import create_lecture
from app.repositories.slide_repository import upsert_slides
from app.schemas import DependencyRecord, LectureRecord, SlideRecord
from app.tools.check_dependencies import check_slide_dependencies
from app.services.dependency_service import build_dependency_map


def test_check_slide_dependencies_returns_missing_sources():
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
    upsert_slides(
        "lecture_001",
        [
            SlideRecord(lecture_id="lecture_001", slide_id=6, title="Formula", raw_text="EOQ = ..."),
            SlideRecord(lecture_id="lecture_001", slide_id=7, title="Exercise", raw_text="Apply EOQ"),
        ],
    )
    upsert_dependencies(
        "lecture_001",
        [
            DependencyRecord(
                lecture_id="lecture_001",
                source_slide_id=7,
                required_slide_id=6,
                dependency_type="formula",
                reason="Slide 7 applies the EOQ formula from slide 6.",
                confidence=0.9,
                is_essential=True,
            )
        ],
    )

    result = check_slide_dependencies("lecture_001", [7])

    assert result.missing_dependencies[0].slide_id == 6
    assert result.missing_dependencies[0].required_by == [7]


def test_build_dependency_map_suggests_missing_middle_slide_for_same_topic_sequence():
    init_db()
    create_lecture(
        LectureRecord(
            lecture_id="ai_systems",
            title="AI Systems",
            source_filename="ai.pdf",
            source_hash="def",
            total_slides=4,
            processing_status="ready",
        )
    )
    upsert_slides(
        "ai_systems",
        [
            SlideRecord(
                lecture_id="ai_systems",
                slide_id=5,
                title="3 Kiểu Hệ Thống AI",
                raw_text="3 Kiểu Hệ Thống AI. Từ bot có rule đến agent có khả năng lập kế hoạch và dùng công cụ",
                keywords=["kiểu", "hệ", "thống", "agent", "bot"],
            ),
            SlideRecord(
                lecture_id="ai_systems",
                slide_id=6,
                title="Spectrum: Bot → Chatbot → Agent",
                raw_text="Rule-based Bot. LLM Chatbot. Reactive Agent. Autonomous Agent. Tool use memory risk tăng dần.",
                content_type="visual",
                keywords=["spectrum", "chatbot", "agent", "bot", "tool"],
            ),
            SlideRecord(
                lecture_id="ai_systems",
                slide_id=7,
                title="So Sánh 3 Kiểu Hệ Thống AI",
                raw_text="So sánh Rule-based Bot, LLM Chatbot, Agent theo flexibility, memory, tool use, cost, risk.",
                content_type="exercise",
                keywords=["sánh", "hệ", "thống", "chatbot", "agent"],
            ),
            SlideRecord(
                lecture_id="ai_systems",
                slide_id=8,
                title="Ví Dụ Nhanh: Cùng Một Câu Hỏi, 3 Mức Độ Hệ Thống",
                raw_text="Bot có rule trả menu. LLM chatbot viết câu trả lời. Reactive agent tách goal và gọi tool.",
                content_type="exercise",
                keywords=["ví", "dụ", "hệ", "thống", "agent"],
            ),
        ],
    )

    build_dependency_map("ai_systems")
    result = check_slide_dependencies("ai_systems", [6, 8])

    suggested_ids = {dep.slide_id for dep in result.missing_dependencies}
    assert 7 in suggested_ids
