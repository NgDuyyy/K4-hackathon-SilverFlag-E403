import json
from types import SimpleNamespace

from app.agents import coordinator as coordinator_module
from app.agents.coordinator import run_coordinator
from app.config import get_settings
from app.database import init_db
from app.repositories.dependency_repository import upsert_dependencies
from app.repositories.lecture_repository import create_lecture
from app.repositories.slide_repository import upsert_slides
from app.schemas import DependencyRecord, LectureRecord, SlideRecord, SummarizeLectureRequest
from app.services.dependency_service import build_dependency_map
from app.tools import summarize_slides as summarize_slides_module


# --- Lightweight fakes for the OpenAI client, so the LLM tool-calling path can
# be exercised deterministically without a real API key or network access. ---


class _FakeToolCall:
    def __init__(self, call_id: str, name: str, arguments: dict):
        self.id = call_id
        self.function = SimpleNamespace(name=name, arguments=json.dumps(arguments, ensure_ascii=False))


class _FakeMessage:
    def __init__(self, tool_calls: list[_FakeToolCall] | None = None, content: str | None = None):
        self.tool_calls = tool_calls
        self.content = content

    def model_dump(self) -> dict:
        return {
            "role": "assistant",
            "content": self.content,
            "tool_calls": (
                [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in self.tool_calls
                ]
                if self.tool_calls
                else None
            ),
        }


def _tool_call_response(*calls: tuple[str, str, dict]) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=_FakeMessage(tool_calls=[_FakeToolCall(*c) for c in calls]))])


def _final_response(content: str) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=_FakeMessage(content=content))])


def _fake_openai_factory(responses: list):
    """Stands in for the `openai.OpenAI` class: each `.chat.completions.create(...)`
    call returns the next canned response, in order."""
    state = {"index": 0}

    def create(**_kwargs):
        idx = state["index"]
        assert idx < len(responses), f"FakeOpenAI: no canned response left for call #{idx + 1}"
        state["index"] += 1
        return responses[idx]

    def factory(*_args, **_kwargs):
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    return factory


def _seed_simple_lecture(lecture_id: str = "lecture_llm") -> None:
    init_db()
    create_lecture(
        LectureRecord(
            lecture_id=lecture_id,
            title="Demo",
            source_filename="demo.pdf",
            source_hash="abc",
            total_slides=1,
            processing_status="ready",
        )
    )
    upsert_slides(
        lecture_id,
        [SlideRecord(lecture_id=lecture_id, slide_id=6, title="Formula", raw_text="EOQ = sqrt(2DS/H)")],
    )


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


def test_llm_tool_calling_agent_completes_full_flow(monkeypatch):
    """Regression test for the bug where summarize_slides' tool schema (flat
    kwargs) didn't match its Python signature (a single pydantic model), so
    every LLM-issued summarize_slides call raised TypeError and the whole
    request silently fell back to the deterministic coordinator. With the
    tool_registry adapter in place, a full check -> summarize round trip
    driven entirely by (fake) LLM tool calls should now complete."""
    _seed_simple_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(
                    ("call_1", "check_slide_dependencies", {"lecture_id": "lecture_llm", "slide_ids": [6]})
                ),
                _tool_call_response(
                    (
                        "call_2",
                        "summarize_slides",
                        {
                            "lecture_id": "lecture_llm",
                            "slide_ids": [6],
                            "query": "Explain EOQ",
                            "summary_mode": "brief",
                            "output_language": "vi",
                        },
                    )
                ),
                _final_response("### Tóm tắt\n- EOQ formula [Slide 6]"),
            ]
        ),
    )
    monkeypatch.setattr(
        summarize_slides_module,
        "OpenAI",
        _fake_openai_factory([_final_response("EOQ = sqrt(2DS/H) [Slide 6]")]),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_llm", slide_ids=[6], query="Explain EOQ", summary_mode="brief")
    )

    assert response.status == "completed"
    assert response.summary == "### Tóm tắt\n- EOQ formula [Slide 6]"
    tools_used = {(t.tool, t.status) for t in response.tool_calls}
    assert ("check_slide_dependencies", "ok") in tools_used
    assert ("summarize_slides", "ok") in tools_used
    assert "fallback_to_deterministic" not in {t.tool for t in response.tool_calls}


def test_llm_tool_calling_agent_recovers_from_tool_error(monkeypatch):
    """A tool call with bad arguments (e.g. a slide_id that doesn't exist) must
    not kill the whole agent run via the outer catch-all fallback -- the error
    should be fed back to the model as a tool message so it can recover."""
    _seed_simple_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(
                    ("call_1", "get_slide_contents", {"lecture_id": "lecture_llm", "slide_ids": [999]})
                ),
                _final_response("Xin lỗi, slide 999 không tồn tại trong bài giảng."),
            ]
        ),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_llm", slide_ids=[], query="Tóm tắt slide 999")
    )

    assert response.status == "completed"
    assert response.summary == "Xin lỗi, slide 999 không tồn tại trong bài giảng."
    error_steps = [t for t in response.tool_calls if t.tool == "get_slide_contents" and t.status == "error"]
    assert len(error_steps) == 1
    assert "999" in error_steps[0].output_summary
    assert "fallback_to_deterministic" not in {t.tool for t in response.tool_calls}


def test_llm_tool_calling_agent_blocks_summarize_before_dependency_check(monkeypatch):
    """Code-level guard: the model must call check_slide_dependencies before
    summarize_slides, even though nothing stops it from trying to call
    summarize_slides first -- this is enforced in code, not just prompted."""
    _seed_simple_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(
                    ("call_1", "summarize_slides", {"lecture_id": "lecture_llm", "slide_ids": [6], "query": "Explain"})
                ),
                _tool_call_response(
                    ("call_2", "check_slide_dependencies", {"lecture_id": "lecture_llm", "slide_ids": [6]})
                ),
                _tool_call_response(
                    ("call_3", "summarize_slides", {"lecture_id": "lecture_llm", "slide_ids": [6], "query": "Explain"})
                ),
                _final_response("Done [Slide 6]"),
            ]
        ),
    )
    monkeypatch.setattr(
        summarize_slides_module,
        "OpenAI",
        _fake_openai_factory([_final_response("EOQ explanation [Slide 6]")]),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_llm", slide_ids=[6], query="Explain")
    )

    assert response.status == "completed"
    assert response.summary == "Done [Slide 6]"
    summarize_steps = [t for t in response.tool_calls if t.tool == "summarize_slides"]
    assert len(summarize_steps) == 2
    assert summarize_steps[0].status == "error" and summarize_steps[0].actor == "system"
    assert summarize_steps[1].status == "ok" and summarize_steps[1].actor == "agent"


def _seed_three_slide_lecture(lecture_id: str = "lecture_outline") -> None:
    init_db()
    create_lecture(
        LectureRecord(
            lecture_id=lecture_id,
            title="Inventory",
            source_filename="inv.pdf",
            source_hash="abc",
            total_slides=3,
            processing_status="ready",
        )
    )
    upsert_slides(
        lecture_id,
        [
            SlideRecord(lecture_id=lecture_id, slide_id=6, title="EOQ Formula", raw_text="EOQ = sqrt(2DS/H)"),
            SlideRecord(lecture_id=lecture_id, slide_id=7, title="EOQ Exercise", raw_text="Apply EOQ"),
            SlideRecord(lecture_id=lecture_id, slide_id=8, title="Safety Stock", raw_text="Buffers demand risk"),
        ],
    )


def test_llm_tool_calling_agent_self_composed_answer_retries_on_ungrounded_citation(monkeypatch):
    """Regression test: previously a self-composed final answer (no tool_calls)
    was returned verbatim with no grounding check at all -- only the
    summarize_slides tool had a guardrail. Empirically, the agent almost always
    self-composes (fetches via get_slide_contents, then writes the reply
    itself) rather than calling summarize_slides, so that guardrail rarely ran
    in practice. A citation for a slide never actually retrieved this turn
    (e.g. [Slide 99] when only slide 6 was fetched) must trigger one
    corrective retry, and the retried, clean answer must be what's returned."""
    _seed_simple_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(
                    ("call_1", "get_slide_contents", {"lecture_id": "lecture_llm", "slide_ids": [6]})
                ),
                _final_response(
                    "### Tóm tắt\n- EOQ formula [Slide 6] and a fabricated fact [Slide 99]."
                ),
                _final_response("### Tóm tắt\n- EOQ formula only, grounded [Slide 6]."),
            ]
        ),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_llm", slide_ids=[], query="Explain EOQ")
    )

    assert response.status == "completed"
    assert response.summary == "### Tóm tắt\n- EOQ formula only, grounded [Slide 6]."
    assert response.included_slide_ids == [6]
    retry_steps = [t for t in response.tool_calls if t.tool == "guardrail_retry"]
    assert len(retry_steps) == 1 and retry_steps[0].status == "error"


def test_llm_tool_calling_agent_strips_stray_code_fence(monkeypatch):
    """Regression test: the model sometimes wraps its whole reply in a
    ```markdown fence because the prompt's OUTPUT FORMAT section illustrated
    the template that way. The fence must be stripped from the final answer,
    and a validly-grounded citation must NOT trigger a guardrail retry."""
    _seed_simple_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(
                    ("call_1", "get_slide_contents", {"lecture_id": "lecture_llm", "slide_ids": [6]})
                ),
                _final_response("```markdown\n### Tóm tắt\n- EOQ formula [Slide 6]\n```"),
            ]
        ),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_llm", slide_ids=[], query="Explain EOQ")
    )

    assert response.status == "completed"
    assert response.summary == "### Tóm tắt\n- EOQ formula [Slide 6]"
    assert response.included_slide_ids == [6]
    assert "guardrail_retry" not in {t.tool for t in response.tool_calls}


def test_llm_tool_calling_agent_included_slide_ids_reflect_outline_driven_answer(monkeypatch):
    """Regression test: get_lecture_outline (unlike search_slides_by_topic)
    never updated the tracked slide_ids, so an outline-driven overview answer
    that legitimately cited all three slides used to come back with
    included_slide_ids=[] -- breaking citation display on the frontend even
    though the text itself was correctly grounded and cited."""
    _seed_three_slide_lecture()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        coordinator_module,
        "OpenAI",
        _fake_openai_factory(
            [
                _tool_call_response(("call_1", "get_lecture_outline", {"lecture_id": "lecture_outline"})),
                _final_response(
                    "### Tóm tắt\n"
                    "- EOQ formula [Slide 6]\n"
                    "- EOQ exercise [Slide 7]\n"
                    "- Safety stock [Slide 8]"
                ),
            ]
        ),
    )

    response = run_coordinator(
        SummarizeLectureRequest(lecture_id="lecture_outline", slide_ids=[], query="Bài giảng này nói về gì?")
    )

    assert response.status == "completed"
    assert response.included_slide_ids == [6, 7, 8]
    assert response.source_slides == [6, 7, 8]
    assert "guardrail_retry" not in {t.tool for t in response.tool_calls}
