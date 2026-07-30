from __future__ import annotations

from app.schemas import (
    CompletedSummaryResponse,
    DependencyConfirmationResponse,
    SummarizeLectureRequest,
    SummarizeSlidesInput,
    ToolCallTrace,
)
from app.services.cache_service import lookup_exact_cache, lookup_semantic_cache, save_summary_cache
from app.tools.check_dependencies import check_slide_dependencies
from app.tools.search_slides import search_slides_by_topic
from app.tools.summarize_slides import summarize_slides


def run_coordinator(request: SummarizeLectureRequest):
    trace: list[ToolCallTrace] = []

    def add_trace(actor: str, tool: str, input_summary: str, output_summary: str, status: str = "ok") -> None:
        trace.append(
            ToolCallTrace(
                step=len(trace) + 1,
                actor=actor,
                tool=tool,
                input_summary=input_summary,
                output_summary=output_summary,
                status=status,
            )
        )

    selected_slide_ids = sorted(set(request.slide_ids))
    if not selected_slide_ids:
        search_result = search_slides_by_topic(request.lecture_id, request.query, top_k=5)
        selected_slide_ids = sorted({match.slide_id for match in search_result.matches})
        add_trace(
            "agent",
            "search_slides_by_topic",
            f"query={request.query!r}, top_k=5",
            f"matches={selected_slide_ids}",
        )
    else:
        add_trace(
            "system",
            "use_explicit_slide_ids",
            f"slide_ids={request.slide_ids}",
            f"selected_slide_ids={selected_slide_ids}",
        )

    if not selected_slide_ids:
        return CompletedSummaryResponse(
            summary="Không tìm thấy slide phù hợp với yêu cầu này trong bài giảng.",
            selected_slide_ids=[],
            included_slide_ids=[],
            source_slides=[],
            cache_hit=False,
            tool_calls=trace,
        )

    dependency_result = check_slide_dependencies(request.lecture_id, selected_slide_ids)
    add_trace(
        "agent",
        "check_slide_dependencies",
        f"slide_ids={selected_slide_ids}",
        f"missing={[dep.slide_id for dep in dependency_result.missing_dependencies]}",
    )

    essential_missing = [dep for dep in dependency_result.missing_dependencies if dep.is_essential]
    accepted = set(request.accepted_dependency_slide_ids)
    unresolved = [dep for dep in essential_missing if dep.slide_id not in accepted]

    if unresolved and not request.include_dependencies:
        add_trace(
            "system",
            "dependency_confirmation_required",
            f"selected={selected_slide_ids}",
            f"suggested={[dep.slide_id for dep in unresolved]}",
        )
        return DependencyConfirmationResponse(
            selected_slide_ids=selected_slide_ids,
            suggested_dependencies=unresolved,
            cache_hit=False,
            tool_calls=trace,
        )

    final_slide_ids = sorted(
        set(selected_slide_ids).union(accepted).union(
            dep.slide_id for dep in essential_missing if request.include_dependencies
        )
    )

    exact = lookup_exact_cache(request, final_slide_ids)
    add_trace(
        "system",
        "lookup_exact_cache",
        f"final_slide_ids={final_slide_ids}",
        "hit=true" if exact else "hit=false",
    )
    if exact:
        return CompletedSummaryResponse(
            summary=exact.summary,
            selected_slide_ids=selected_slide_ids,
            included_slide_ids=exact.included_slide_ids,
            source_slides=exact.source_slides,
            cache_hit=True,
            tool_calls=trace,
        )

    semantic = lookup_semantic_cache(request, final_slide_ids)
    add_trace(
        "system",
        "lookup_semantic_cache",
        f"final_slide_ids={final_slide_ids}",
        "hit=true" if semantic else "hit=false",
    )
    if semantic:
        return CompletedSummaryResponse(
            summary=semantic.summary,
            selected_slide_ids=selected_slide_ids,
            included_slide_ids=semantic.included_slide_ids,
            source_slides=semantic.source_slides,
            cache_hit=True,
            tool_calls=trace,
        )

    output = summarize_slides(
        SummarizeSlidesInput(
            lecture_id=request.lecture_id,
            slide_ids=final_slide_ids,
            query=request.query,
            summary_mode=request.summary_mode,
            output_language=request.output_language,
        )
    )
    add_trace(
        "agent",
        "summarize_slides",
        f"slide_ids={final_slide_ids}, mode={request.summary_mode}, language={request.output_language}",
        f"citations={output.slide_citations}, warnings={output.warnings}",
    )

    response = CompletedSummaryResponse(
        summary=output.summary,
        selected_slide_ids=selected_slide_ids,
        included_slide_ids=final_slide_ids,
        source_slides=final_slide_ids,
        cache_hit=False,
        tool_calls=trace,
    )
    save_summary_cache(request, response)
    add_trace("system", "save_summary_cache", f"final_slide_ids={final_slide_ids}", "saved=true")
    response.tool_calls = trace
    return response
