from __future__ import annotations

import re

from app.schemas import GuardrailResult


SLIDE_CITATION_RE = re.compile(r"\[Slide\s+(\d+)\]", re.IGNORECASE)


def validate_summary(summary: str, allowed_slide_ids: list[int]) -> GuardrailResult:
    warnings: list[str] = []
    if not summary.strip():
        return GuardrailResult(ok=False, warnings=["Summary is empty."])
    allowed = set(allowed_slide_ids)
    cited = {int(match) for match in SLIDE_CITATION_RE.findall(summary)}
    unknown = sorted(cited - allowed)
    if unknown:
        warnings.append(f"Summary cited slides outside provided context: {unknown}.")
    if not cited:
        warnings.append("Summary did not include slide citations.")
    return GuardrailResult(ok=not unknown, warnings=warnings)


def extract_citations(summary: str) -> list[int]:
    return sorted({int(match) for match in SLIDE_CITATION_RE.findall(summary)})
