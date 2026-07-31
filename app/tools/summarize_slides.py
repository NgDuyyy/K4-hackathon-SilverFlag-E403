from __future__ import annotations

import logging

from openai import OpenAI

from app.config import get_settings
from app.schemas import GuardrailResult, SummarizeSlidesInput, SummarizeSlidesOutput
from app.services.guardrail_service import extract_citations, validate_summary
from app.tools.get_slide_contents import get_slide_contents

logger = logging.getLogger(__name__)


def summarize_slides(request: SummarizeSlidesInput) -> SummarizeSlidesOutput:
    contents = get_slide_contents(request.lecture_id, request.slide_ids)
    settings = get_settings()
    if settings.openai_api_key:
        summary, guardrail = _model_summary_with_guardrail_retry(request, contents.slides)
    else:
        summary = _extractive_summary(request, contents.slides)
        guardrail = validate_summary(summary, request.slide_ids)
    return SummarizeSlidesOutput(
        summary=summary,
        slide_citations=extract_citations(summary),
        warnings=guardrail.warnings,
    )


def _model_summary_with_guardrail_retry(
    request: SummarizeSlidesInput, slides
) -> tuple[str, GuardrailResult]:
    """Generate the grounded summary, and if the guardrail catches citations
    outside the provided slide set, give the model one corrective retry instead
    of just surfacing a warning on an ungrounded answer."""
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    messages = _build_summary_messages(request, slides)

    summary = _call_summary_model(client, settings, messages)
    guardrail = validate_summary(summary, request.slide_ids)
    if guardrail.ok:
        return summary, guardrail

    logger.info(
        "Grounded summary for lecture_id=%s slide_ids=%s failed guardrail (%s); retrying once.",
        request.lecture_id,
        request.slide_ids,
        guardrail.warnings,
    )
    messages.append({"role": "assistant", "content": summary})
    messages.append(
        {
            "role": "user",
            "content": (
                f"Your previous answer cited slide(s) not present in the provided context. "
                f"Only slides {request.slide_ids} were supplied. Rewrite the full answer using "
                "ONLY those slide numbers in citations, and drop any claim you cannot ground in them."
            ),
        }
    )
    retried_summary = _call_summary_model(client, settings, messages)
    retried_guardrail = validate_summary(retried_summary, request.slide_ids)
    return retried_summary, retried_guardrail


def _build_summary_messages(request: SummarizeSlidesInput, slides) -> list[dict[str, str]]:
    context = "\n\n".join(
        [
            "\n".join(
                [
                    f"--- Slide {slide.slide_id}: {slide.title} ---",
                    slide.raw_text,
                    f"Visual description: {slide.visual_description}" if slide.visual_description else "",
                ]
            )
            for slide in slides
        ]
    )
    mode_instruction = {
        "brief": "Return 3-5 concise bullets.",
        "detailed": "Explain slide by slide with important details preserved.",
        "study_notes": "Return study notes with concepts, relationships, formulas, examples, and key takeaways.",
    }[request.summary_mode]
    system = f"""You are a grounded lecture summarizer.
Use only the supplied slide content.
Do not add outside facts as if they came from the lecture.
Preserve formulas, numbers, and table details.
Every bullet or paragraph must include citations like [Slide 6].
If content is missing or unreadable, say so clearly.
Respond in language code: {request.output_language}.
{mode_instruction}"""
    user = f"Student request: {request.query}\n\nSlides:\n{context}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _call_summary_model(client: OpenAI, settings, messages: list[dict[str, str]]) -> str:
    response = client.chat.completions.create(
        model=settings.summary_model,
        max_tokens=1200,
        messages=messages,
    )
    return response.choices[0].message.content.strip()


def _extractive_summary(request: SummarizeSlidesInput, slides) -> str:
    max_lines = 2 if request.summary_mode == "brief" else 4
    blocks: list[str] = []
    for slide in slides:
        lines = [line.strip() for line in slide.raw_text.splitlines() if line.strip()]
        selected = " ".join(lines[:max_lines])[:700]
        if not selected:
            selected = "Nội dung slide không đọc được rõ ràng."
        blocks.append(f"- {selected} [Slide {slide.slide_id}]")
    if request.summary_mode == "study_notes":
        return "Study notes dựa trên slide được chọn:\n" + "\n".join(blocks)
    return "\n".join(blocks)
