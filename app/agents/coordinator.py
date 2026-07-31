from __future__ import annotations

import json
import logging
import re
from typing import Any

from openai import OpenAI

from app.agents.prompts import COORDINATOR_SYSTEM_PROMPT
from app.agents.tool_registry import TOOLS, get_openai_tools_schema
from app.config import get_settings
from app.schemas import (
    CompletedSummaryResponse,
    DependencyCheckResult,
    DependencyConfirmationResponse,
    MissingDependency,
    SummarizeLectureRequest,
    SummarizeSlidesInput,
    ToolCallTrace,
)
from app.services.cache_service import lookup_exact_cache, lookup_semantic_cache, save_summary_cache
from app.services.guardrail_service import extract_citations, validate_summary
from app.tools.check_dependencies import check_slide_dependencies
from app.tools.search_slides import search_slides_by_topic
from app.tools.summarize_slides import summarize_slides

logger = logging.getLogger(__name__)

MAX_AGENT_STEPS = 6
HISTORY_TURNS_SENT_TO_MODEL = 8

_STRAY_CODE_FENCE_RE = re.compile(r"^```(?:markdown)?\s*\n(.*)\n```\s*$", re.DOTALL)


def _strip_stray_code_fence(text: str) -> str:
    """The model occasionally wraps its whole reply in a ```markdown fence
    because the system prompt's OUTPUT FORMAT section shows the template that
    way. Strip it defensively even after tightening the prompt, since LLM
    formatting compliance is never 100%."""
    match = _STRAY_CODE_FENCE_RE.match(text.strip())
    return match.group(1) if match else text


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
            # The LLM tool-calling agent can fail for many reasons (bad tool args
            # from the model, transient API errors, an unhandled tool exception).
            # We fall back to the deterministic coordinator so the user still gets
            # an answer, but the failure must be visible -- both in server logs and
            # in the response trace -- instead of disappearing silently. `trace`
            # already contains whatever steps the agent completed before failing.
            logger.exception(
                "LLM tool-calling agent failed for lecture_id=%s query=%r; falling back to deterministic coordinator",
                request.lecture_id,
                request.query,
            )
            add_trace(
                "system",
                "fallback_to_deterministic",
                f"lecture_id={request.lecture_id}",
                "LLM tool-calling agent raised an exception; see server logs.",
                status="error",
            )

    return _run_deterministic_coordinator(request, trace, add_trace)


def _apply_dependency_gate(
    request: SummarizeLectureRequest,
    dependency_result: DependencyCheckResult,
    selected_slide_ids: list[int],
    is_explicit_request: bool,
    trace: list[ToolCallTrace],
    add_trace: Any,
) -> tuple[DependencyConfirmationResponse | None, list[int], list[MissingDependency], list[MissingDependency]]:
    """Shared dependency-gate decision used by both the LLM and deterministic
    coordinator paths, so the two implementations can't silently drift apart.

    Returns (early_response_or_None, updated_selected_slide_ids, essential_missing, unresolved).
    `unresolved` is the subset of essential_missing not yet in accepted_dependency_slide_ids.
    If early_response is not None, callers must return it immediately.
    """
    essential_missing = [dep for dep in dependency_result.missing_dependencies if dep.is_essential]
    accepted = set(request.accepted_dependency_slide_ids)
    unresolved = [dep for dep in essential_missing if dep.slide_id not in accepted]

    if not unresolved or request.include_dependencies or request.skip_dependency_check:
        return None, selected_slide_ids, essential_missing, unresolved

    if is_explicit_request:
        add_trace(
            "system",
            "dependency_confirmation_required",
            f"selected={selected_slide_ids}",
            f"suggested={[dep.slide_id for dep in unresolved]}",
        )
        return (
            DependencyConfirmationResponse(
                selected_slide_ids=selected_slide_ids,
                suggested_dependencies=unresolved,
                cache_hit=False,
                tool_calls=trace,
            ),
            selected_slide_ids,
            essential_missing,
            unresolved,
        )

    # Topic search / open Q&A: don't block the user on a confirmation dialog,
    # just fold the missing prerequisites into the working set.
    updated = sorted(set(selected_slide_ids).union(dep.slide_id for dep in unresolved))
    return None, updated, essential_missing, unresolved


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

    messages: list[dict[str, Any]] = [{"role": "system", "content": COORDINATOR_SYSTEM_PROMPT}]
    for turn in request.history[-HISTORY_TURNS_SENT_TO_MODEL:]:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": user_content})

    is_explicit_request = bool(request.slide_ids)
    selected_slide_ids = sorted(set(request.slide_ids))
    # Every slide_id the model has actually retrieved real data for this run
    # (from any tool, not just search) -- the citation guardrail's allowed set.
    # `selected_slide_ids` above tracks the *active working set* for the
    # dependency gate and gets replaced (not merged) by search results, so it
    # isn't a reliable "what has this agent actually seen" ledger on its own.
    content_slide_ids: set[int] = set(selected_slide_ids)
    dependency_checked = False

    for _step in range(MAX_AGENT_STEPS):
        response = client.chat.completions.create(
            model=settings.agent_model,
            messages=messages,
            tools=tools_schema,
            tool_choice="auto",
        )
        msg = response.choices[0].message
        if not msg.tool_calls:
            return _finalize_self_composed_answer(
                client, settings, messages, msg.content or "", selected_slide_ids, content_slide_ids, trace, add_trace
            )

        messages.append(msg.model_dump())

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            args_str = tool_call.function.arguments or "{}"

            try:
                args = json.loads(args_str)
            except Exception as exc:
                error_text = f"Error: arguments were not valid JSON ({exc}). Re-issue the call with valid JSON arguments."
                add_trace("agent", fn_name, args_str, error_text, status="error")
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": error_text})
                continue

            if fn_name not in TOOLS:
                error_text = f"Error: Tool '{fn_name}' not found. Available tools: {sorted(TOOLS)}."
                add_trace("agent", fn_name, args_str, error_text, status="error")
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": error_text})
                continue

            # Enforce the SOP's mandatory dependency check in code, not just in the
            # prompt: the model cannot summarize a slide set it hasn't checked yet.
            if fn_name == "summarize_slides" and not dependency_checked:
                error_text = (
                    "Error: call check_slide_dependencies on the current working slide_ids "
                    "before calling summarize_slides."
                )
                add_trace("system", fn_name, args_str, error_text, status="error")
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": error_text})
                continue

            fn = TOOLS[fn_name]
            try:
                tool_result = fn(**args)
            except Exception as exc:
                # A bad-argument tool call (e.g. a slide_id that doesn't exist) must
                # not kill the whole agent run. Feed the error back so the model can
                # self-correct, matching normal agentic tool-calling behavior.
                error_text = f"Error executing {fn_name}: {exc}"
                add_trace("agent", fn_name, args_str, error_text, status="error")
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": error_text})
                continue

            output_summary = str(tool_result)[:300]
            add_trace("agent", fn_name, args_str, output_summary)

            # Track every slide_id this tool call actually touched, regardless
            # of which tool it was -- this is what makes the final grounding
            # guardrail below meaningful for get_lecture_outline/get_slide_contents
            # paths, not just search_slides_by_topic.
            if isinstance(args.get("slide_ids"), list):
                content_slide_ids.update(i for i in args["slide_ids"] if isinstance(i, int))
            if fn_name == "get_lecture_outline" and isinstance(tool_result, dict):
                content_slide_ids.update(
                    item["slide_id"] for item in tool_result.get("outline", []) if "slide_id" in item
                )

            if fn_name == "search_slides_by_topic" and hasattr(tool_result, "matches"):
                selected_slide_ids = sorted({match.slide_id for match in tool_result.matches})
                content_slide_ids.update(selected_slide_ids)

            if fn_name == "check_slide_dependencies" and hasattr(tool_result, "missing_dependencies"):
                dependency_checked = True
                early_response, selected_slide_ids, _essential_missing, unresolved = _apply_dependency_gate(
                    request, tool_result, selected_slide_ids, is_explicit_request, trace, add_trace
                )
                if early_response is not None:
                    return early_response

                auto_included = [dep.slide_id for dep in unresolved]
                if not is_explicit_request and auto_included:
                    result_json = json.dumps(
                        {
                            "status": "dependencies_auto_included",
                            "auto_included_slide_ids": auto_included,
                            "working_slide_ids": selected_slide_ids,
                            "instruction": (
                                "Missing prerequisite slides were auto-included. Proceed to call "
                                "summarize_slides or get_slide_contents with working_slide_ids."
                            ),
                        },
                        ensure_ascii=False,
                    )
                else:
                    result_json = tool_result.model_dump_json()
            elif hasattr(tool_result, "model_dump_json"):
                result_json = tool_result.model_dump_json()
            elif isinstance(tool_result, (dict, list)):
                result_json = json.dumps(tool_result, ensure_ascii=False)
            else:
                result_json = str(tool_result)

            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": result_json})

    logger.warning(
        "LLM tool-calling agent exhausted %s steps without a final answer for lecture_id=%s query=%r",
        MAX_AGENT_STEPS,
        request.lecture_id,
        request.query,
    )
    add_trace(
        "system",
        "max_steps_exhausted",
        f"max_steps={MAX_AGENT_STEPS}",
        "Agent did not finish within the step budget; falling back to deterministic coordinator.",
        status="error",
    )
    return _run_deterministic_coordinator(request, trace, add_trace)


def _finalize_self_composed_answer(
    client: OpenAI,
    settings: Any,
    messages: list[dict[str, Any]],
    raw_summary_text: str,
    selected_slide_ids: list[int],
    content_slide_ids: set[int],
    trace: list[ToolCallTrace],
    add_trace: Any,
) -> CompletedSummaryResponse:
    """Handle the model's final turn when it stops calling tools and writes the
    answer itself (the common case in practice -- the agent usually prefers
    get_slide_contents + writing its own reply over calling summarize_slides).

    Two things the raw tool-calling loop never checked before:
    1. Grounding: `summarize_slides` has its own citation guardrail+retry, but
       a self-composed answer bypassed it entirely, so a hallucinated
       `[Slide N]` citation for a slide never retrieved this turn would sail
       through unchecked. Apply the same guardrail here, with one corrective
       retry, using every slide_id actually touched by any tool this run.
    2. Response metadata: `included_slide_ids`/`source_slides` used to just
       mirror `selected_slide_ids`, which only `search_slides_by_topic` ever
       updated -- a get_lecture_outline/get_slide_contents-driven answer would
       report empty/incomplete citations to the client even though the reply
       text cited real slides. Derive it from the actual `[Slide N]` citations
       in the final text instead.
    """
    summary_text = _strip_stray_code_fence(raw_summary_text)
    guardrail = validate_summary(summary_text, sorted(content_slide_ids))
    if not guardrail.ok:
        logger.info(
            "Self-composed final answer failed grounding guardrail (%s); retrying once.",
            guardrail.warnings,
        )
        add_trace(
            "system",
            "guardrail_retry",
            f"content_slide_ids={sorted(content_slide_ids)}",
            f"warnings={guardrail.warnings}",
            status="error",
        )
        retry_messages = messages + [
            {"role": "assistant", "content": summary_text},
            {
                "role": "user",
                "content": (
                    "Your previous answer cited slide(s) you never actually retrieved this turn. "
                    f"Only cite slides from: {sorted(content_slide_ids)}. Rewrite the full answer using "
                    "ONLY those citations, and drop any claim you can't ground in them."
                ),
            },
        ]
        # No `tools` here: this is a corrective rewrite, not another research step.
        retry_response = client.chat.completions.create(model=settings.agent_model, messages=retry_messages)
        retry_msg = retry_response.choices[0].message
        if retry_msg.content:
            summary_text = _strip_stray_code_fence(retry_msg.content)

    citations = extract_citations(summary_text)
    included_ids = sorted(citations) if citations else selected_slide_ids
    return CompletedSummaryResponse(
        summary=summary_text,
        selected_slide_ids=selected_slide_ids,
        included_slide_ids=included_ids,
        source_slides=included_ids,
        cache_hit=False,
        tool_calls=trace,
    )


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

    early_response, selected_slide_ids, essential_missing, _unresolved = _apply_dependency_gate(
        request, dependency_result, selected_slide_ids, is_explicit_request, trace, add_trace
    )
    if early_response is not None:
        return early_response

    accepted = set(request.accepted_dependency_slide_ids)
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
