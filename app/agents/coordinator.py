from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from app.agents.prompts import COORDINATOR_SYSTEM_PROMPT
from app.agents.tool_registry import TOOLS, get_openai_tools_schema
from app.config import get_settings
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

    settings = get_settings()
    if settings.openai_api_key:
        try:
            return _run_tool_calling_agent(request, trace, add_trace)
        except Exception:
            # Fall back to deterministic coordinator on any API/parsing error
            pass

    return _run_deterministic_coordinator(request, trace, add_trace)


def _run_tool_calling_agent(
    request: SummarizeLectureRequest,
    trace: list[ToolCallTrace],
    add_trace: Any,
):
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    tools_schema = get_openai_tools_schema()

    user_content = (
        f"Lecture ID: {request.lecture_id}\n"
        f"Query: {request.query}\n"
        f"Explicit Slide IDs: {request.slide_ids}\n"
        f"Accepted Dependency Slide IDs: {request.accepted_dependency_slide_ids}\n"
        f"Include Dependencies Flag: {request.include_dependencies}\n"
        f"Summary Mode: {request.summary_mode}\n"
        f"Output Language: {request.output_language}"
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": COORDINATOR_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    is_explicit_request = bool(request.slide_ids)
    selected_slide_ids = sorted(set(request.slide_ids))

    # If no explicit slides, first execute initial topic search or let Agent call tools
    max_steps = 6
    for step in range(max_steps):
        response = client.chat.completions.create(
            model=settings.summary_model,
            messages=messages,
            tools=tools_schema,
            tool_choice="auto",
        )
        msg = response.choices[0].message
        if not msg.tool_calls:
            # LLM completed response without tool call
            summary_text = msg.content or ""
            res = CompletedSummaryResponse(
                summary=summary_text,
                selected_slide_ids=selected_slide_ids,
                included_slide_ids=selected_slide_ids,
                source_slides=selected_slide_ids,
                cache_hit=False,
                tool_calls=trace,
            )
            return res

        messages.append(msg.model_dump())

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            args_str = tool_call.function.arguments or "{}"
            try:
                args = json.loads(args_str)
            except Exception:
                args = {}

            if fn_name not in TOOLS:
                tool_result_str = f"Error: Tool {fn_name} not found."
                add_trace("agent", fn_name, args_str, tool_result_str, status="error")
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": tool_result_str})
                continue

            # Execute tool
            fn = TOOLS[fn_name]
            tool_result = fn(**args)

            # Record trace
            output_summary = str(tool_result)[:300]
            add_trace("agent", fn_name, args_str, output_summary)

            # Special intercept: if tool is search_slides_by_topic, update selected_slide_ids
            if fn_name == "search_slides_by_topic" and hasattr(tool_result, "matches"):
                selected_slide_ids = sorted({match.slide_id for match in tool_result.matches})

            # Special intercept: if tool is check_slide_dependencies
            if fn_name == "check_slide_dependencies" and hasattr(tool_result, "missing_dependencies"):
                essential_missing = [dep for dep in tool_result.missing_dependencies if dep.is_essential]
                accepted = set(request.accepted_dependency_slide_ids)
                unresolved = [dep for dep in essential_missing if dep.slide_id not in accepted]

                if unresolved and not request.include_dependencies and not request.skip_dependency_check:
                    if is_explicit_request:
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
                    else:
                        # Auto-include missing essential dependencies for topic search
                        selected_slide_ids = sorted(set(selected_slide_ids).union(dep.slide_id for dep in unresolved))
                        result_json = json.dumps(
                            {
                                "status": "dependencies_auto_included",
                                "auto_included_slide_ids": [dep.slide_id for dep in unresolved],
                                "working_slide_ids": selected_slide_ids,
                                "instruction": "Missing prerequisite slides were auto-included. Proceed to call summarize_slides or get_slide_contents with working_slide_ids.",
                            },
                            ensure_ascii=False,
                        )
                else:
                    if hasattr(tool_result, "model_dump_json"):
                        result_json = tool_result.model_dump_json()
                    elif isinstance(tool_result, (dict, list)):
                        result_json = json.dumps(tool_result, ensure_ascii=False)
                    else:
                        result_json = str(tool_result)
            else:
                # Serialize result for LLM message history
                if hasattr(tool_result, "model_dump_json"):
                    result_json = tool_result.model_dump_json()
                elif isinstance(tool_result, (dict, list)):
                    result_json = json.dumps(tool_result, ensure_ascii=False)
                else:
                    result_json = str(tool_result)

            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": result_json})

    # If loop finishes without returning, fallback to deterministic
    return _run_deterministic_coordinator(request, trace, add_trace)


def _run_deterministic_coordinator(
    request: SummarizeLectureRequest,
    trace: list[ToolCallTrace],
    add_trace: Any,
):
    is_explicit_request = bool(request.slide_ids)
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

    try:
        dependency_result = check_slide_dependencies(request.lecture_id, selected_slide_ids)
    except ValueError as exc:
        add_trace("system", "validate_slide_ids", f"slide_ids={selected_slide_ids}", str(exc), status="error")
        return CompletedSummaryResponse(
            summary=f"Slide ID không tồn tại trong bài giảng: {exc}",
            selected_slide_ids=[],
            included_slide_ids=[],
            source_slides=[],
            cache_hit=False,
            tool_calls=trace,
        )

    add_trace(
        "agent",
        "check_slide_dependencies",
        f"slide_ids={selected_slide_ids}",
        f"missing={[dep.slide_id for dep in dependency_result.missing_dependencies]}",
    )

    essential_missing = [dep for dep in dependency_result.missing_dependencies if dep.is_essential]
    accepted = set(request.accepted_dependency_slide_ids)
    unresolved = [dep for dep in essential_missing if dep.slide_id not in accepted]

    if unresolved and not request.include_dependencies and not request.skip_dependency_check:
        if is_explicit_request:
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
        else:
            # Auto-include missing essential dependencies for topic search / Q&A
            selected_slide_ids = sorted(set(selected_slide_ids).union(dep.slide_id for dep in unresolved))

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
