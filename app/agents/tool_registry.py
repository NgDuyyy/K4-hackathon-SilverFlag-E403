from __future__ import annotations

import logging
from pathlib import Path

from app.schemas import SummarizeSlidesInput

logger = logging.getLogger(__name__)
from app.tools.check_dependencies import check_slide_dependencies
from app.tools.get_lecture_outline import get_lecture_outline
from app.tools.get_slide_contents import get_slide_contents
from app.tools.search_slides import search_slides_by_topic
from app.tools.summarize_slides import summarize_slides


def _summarize_slides_tool(
    lecture_id: str,
    slide_ids: list[int],
    query: str,
    summary_mode: str = "study_notes",
    output_language: str = "vi",
):
    """Adapter: the OpenAI tool schema exposes flat kwargs, but summarize_slides()
    takes a single SummarizeSlidesInput. Without this adapter, every LLM-issued
    call to this tool raises TypeError and the whole agent run is silently
    discarded by the outer fallback in coordinator.py."""
    return summarize_slides(
        SummarizeSlidesInput(
            lecture_id=lecture_id,
            slide_ids=slide_ids,
            query=query,
            summary_mode=summary_mode,
            output_language=output_language,
        )
    )


TOOLS = {
    "get_lecture_outline": get_lecture_outline,
    "search_slides_by_topic": search_slides_by_topic,
    "check_slide_dependencies": check_slide_dependencies,
    "get_slide_contents": get_slide_contents,
    "summarize_slides": _summarize_slides_tool,
}


def load_tool_yaml() -> list[dict]:
    # `_fallback_tool_definitions()` below is a hand-duplicated copy of tool.yaml's
    # content and drifts out of sync with it over time (e.g. description edits made
    # only in tool.yaml). It exists purely so a broken/missing tool.yaml doesn't
    # crash the agent -- any time it's actually used, that's a real regression the
    # LLM is silently getting worse tool descriptions from, so it must be logged.
    yaml_path = Path(__file__).parent / "tool.yaml"
    if not yaml_path.exists():
        logger.warning("load_tool_yaml: %s not found, using stale hardcoded fallback tool schema.", yaml_path)
        return _fallback_tool_definitions()

    try:
        import yaml

        # utf-8-sig tolerates a leading BOM (e.g. from a Windows editor re-saving
        # this file) instead of corrupting the "tools" top-level key and silently
        # falling through to the except below.
        with yaml_path.open("r", encoding="utf-8-sig") as f:
            data = yaml.safe_load(f)
            return data.get("tools", [])
    except Exception:
        logger.exception("load_tool_yaml: failed to parse %s, using stale hardcoded fallback tool schema.", yaml_path)
        return _fallback_tool_definitions()


def _fallback_tool_definitions() -> list[dict]:
    return [
        {
            "name": "get_lecture_outline",
            "description": "Retrieve the full outline (all slide IDs and titles) of a lecture to understand its overall structure.",
            "parameters": {
                "type": "object",
                "properties": {"lecture_id": {"type": "string", "description": "Unique identifier of the lecture."}},
                "required": ["lecture_id"],
            },
        },
        {
            "name": "search_slides_by_topic",
            "description": "Search slides by topic query using a hybrid of vector embedding similarity (semantic/paraphrase matches) and BM25 keyword ranking (exact terms, codes, formulas), fused by rank. Use this whenever the student names a topic/concept instead of explicit slide numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lecture_id": {"type": "string", "description": "Unique identifier of the lecture."},
                    "query_text": {"type": "string", "description": "Topic or phrase to search for."},
                    "top_k": {"type": "integer", "description": "Number of top matching slides to return.", "default": 5},
                },
                "required": ["lecture_id", "query_text"],
            },
        },
        {
            "name": "check_slide_dependencies",
            "description": "Check if selected slides require prerequisite context slides that are not yet selected.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lecture_id": {"type": "string", "description": "Unique identifier of the lecture."},
                    "slide_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "List of selected slide IDs.",
                    },
                },
                "required": ["lecture_id", "slide_ids"],
            },
        },
        {
            "name": "get_slide_contents",
            "description": "Fetch detailed slide content (raw text, visual description, speaker notes, keywords) for specific slide IDs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lecture_id": {"type": "string", "description": "Unique identifier of the lecture."},
                    "slide_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "List of slide IDs to fetch.",
                    },
                },
                "required": ["lecture_id", "slide_ids"],
            },
        },
        {
            "name": "summarize_slides",
            "description": "Generate a structured, grounded summary or study notes for the specified slide IDs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lecture_id": {"type": "string", "description": "Unique identifier of the lecture."},
                    "slide_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "List of slide IDs to summarize.",
                    },
                    "query": {"type": "string", "description": "User question or prompt for the summary."},
                    "summary_mode": {
                        "type": "string",
                        "enum": ["brief", "detailed", "study_notes"],
                        "description": "Style of summary desired.",
                        "default": "study_notes",
                    },
                    "output_language": {
                        "type": "string",
                        "description": "Target language code (e.g. 'vi', 'en').",
                        "default": "vi",
                    },
                },
                "required": ["lecture_id", "slide_ids", "query"],
            },
        },
    ]


def get_openai_tools_schema() -> list[dict]:
    tools_def = load_tool_yaml()
    openai_tools = []
    for tool in tools_def:
        openai_tools.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                },
            }
        )
    return openai_tools
