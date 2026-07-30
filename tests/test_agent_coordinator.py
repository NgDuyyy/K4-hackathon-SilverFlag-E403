from app.agents.coordinator import run_coordinator
from app.database import init_db
from app.repositories.dependency_repository import upsert_dependencies
from app.repositories.lecture_repository import create_lecture
from app.repositories.slide_repository import upsert_slides
from app.schemas import DependencyRecord, LectureRecord, SlideRecord, SummarizeLectureRequest
from app.services.dependency_service import build_dependency_map


def test_coordinator_requires_dependency_confirmation():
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
                reason="Slide 7 applies slide 6.",
                is_essential=True,
            )
        ],
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_001", slide_ids=[7], query="Explain")
    )

    assert response.status == "dependency_confirmation_required"


def test_coordinator_suggests_middle_slide_not_section_opener_for_ai_system_sequence():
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
                raw_text="3 Kiểu Hệ Thống AI\nTừ bot có rule đến agent có khả năng lập kế hoạch và dùng công cụ",
                keywords=["kiểu", "hệ", "thống", "agent", "bot"],
            ),
            SlideRecord(
                lecture_id="ai_systems",
                slide_id=6,
                title="Spectrum: Bot → Chatbot → Agent",
                raw_text="Rule-based Bot. LLM Chatbot. Reactive Agent dùng tools + loop. Autonomous Agent. Tool use memory risk tăng dần.",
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
                raw_text="Bot có rule. LLM chatbot. Reactive agent tách goal và gọi tool.",
                content_type="exercise",
                keywords=["ví", "dụ", "hệ", "thống", "agent"],
            ),
        ],
    )
    build_dependency_map("ai_systems")

    response = run_coordinator(
        SummarizeLectureRequest(
            lecture_id="ai_systems",
            slide_ids=[6, 8],
            query="Tóm tắt slide 6 và 8",
        )
    )

    assert response.status == "dependency_confirmation_required"
    assert {dep.slide_id for dep in response.suggested_dependencies} == {7}
