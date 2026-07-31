from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from openai import OpenAI

logger = logging.getLogger(__name__)

from app.config import get_settings
from app.repositories.dependency_repository import list_dependencies, replace_dependencies, upsert_dependencies
from app.repositories.slide_repository import list_slides
from app.schemas import DependencyRecord
from app.tools.search_slides import search_slides_by_topic


ALLOWED_TYPES = {
    "definition",
    "formula",
    "concept",
    "example",
    "application",
    "continuation",
    "comparison",
    "data_reference",
}


def build_dependency_map(lecture_id: str) -> list[DependencyRecord]:
    slides = list_slides(lecture_id)
    dependencies: list[DependencyRecord] = []
    dependencies.extend(build_dependency_map_with_llm(lecture_id, slides))
    dependencies.extend(build_deterministic_dependencies(lecture_id, slides))
    dependencies = dedupe_and_validate_dependencies(
        lecture_id, dependencies, {slide.slide_id for slide in slides}, {slide.slide_id: slide for slide in slides}
    )
    replace_dependencies(lecture_id, dependencies)
    export_dependency_map(lecture_id)
    return dependencies


def build_dependency_map_with_llm(lecture_id: str, slides) -> list[DependencyRecord]:
    settings = get_settings()
    lecture_md = settings.lectures_dir / lecture_id / "lecture.md"
    if not settings.openai_api_key:
        logger.info("build_dependency_map_with_llm: no OPENAI_API_KEY, skipping LLM dependency map for %s", lecture_id)
        return []
    if not lecture_md.exists():
        logger.info("build_dependency_map_with_llm: no lecture.md for %s, skipping LLM dependency map", lecture_id)
        return []

    markdown = lecture_md.read_text(encoding="utf-8")
    if len(markdown) > 80_000:
        # The real constraint is context size, not slide count -- a 44-slide deck
        # (this course's typical size) is ~29KB and well within budget. A slide-count
        # cap here previously skipped the LLM entirely for every real lecture in the
        # golden set, silently leaving dependency detection 100% heuristic-based.
        logger.warning(
            "build_dependency_map_with_llm: lecture.md too large (%d chars) for %s, skipping LLM dependency map",
            len(markdown),
            lecture_id,
        )
        return []

    system = f"""You create slide dependency maps for lecture summarization.
Return JSON only with this shape:
{{"dependencies":[{{"source_slide_id":8,"required_slide_id":7,"dependency_type":"continuation","reason":"...","confidence":0.0,"is_essential":true}}]}}

Rules:
- source_slide_id is the slide being summarized.
- required_slide_id is a prerequisite/context slide that should be included if source is selected.
- Use only slide IDs present in the lecture.
- Prefer dependencies from later slides to earlier slides.
- Add dependencies for definitions, formulas, comparisons, continuations, examples, applications, or data references.
- If consecutive slides form one coherent topic, add continuation dependencies such as 8 requires 7 and 7 requires 6.
- Allowed dependency_type values: {", ".join(sorted(ALLOWED_TYPES))}.
- Do not invent slide IDs or dependency types.
- Write `reason` in Vietnamese, short and user-facing -- it is shown directly to Vietnamese students in the chat UI.
"""
    try:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.dependency_model,
            response_format={"type": "json_object"},
            temperature=0,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Lecture markdown:\n\n{markdown}"},
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
    except Exception:
        logger.exception("build_dependency_map_with_llm: LLM dependency generation failed for %s", lecture_id)
        return []

    records: list[DependencyRecord] = []
    for item in payload.get("dependencies", []):
        try:
            dep_type = item.get("dependency_type")
            if dep_type not in ALLOWED_TYPES:
                dep_type = "concept"
            records.append(
                DependencyRecord(
                    lecture_id=lecture_id,
                    source_slide_id=int(item["source_slide_id"]),
                    required_slide_id=int(item["required_slide_id"]),
                    dependency_type=dep_type,
                    reason=str(item.get("reason") or "Slide này cung cấp ngữ cảnh cần thiết."),
                    confidence=float(item.get("confidence") or 0.75),
                    is_essential=bool(item.get("is_essential", True)),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return records


def build_deterministic_dependencies(lecture_id: str, slides) -> list[DependencyRecord]:
    dependencies: list[DependencyRecord] = []
    for slide in slides:
        for candidate in collect_dependency_candidates(lecture_id, slide.slide_id):
            dep = infer_dependency(slide, candidate)
            if dep:
                dependencies.append(dep)

    by_id = {slide.slide_id: slide for slide in slides}
    for slide in slides:
        previous = by_id.get(slide.slide_id - 1)
        if previous and are_same_topic(previous, slide):
            dependencies.append(
                DependencyRecord(
                    lecture_id=lecture_id,
                    source_slide_id=slide.slide_id,
                    required_slide_id=previous.slide_id,
                    dependency_type=infer_continuation_type(slide),
                    reason=(
                        f"Slide {slide.slide_id} tiếp nối cùng chủ đề với slide {previous.slide_id}; "
                        f"nên bao gồm slide {previous.slide_id} để giữ mạch giải thích."
                    ),
                    confidence=0.82,
                    is_essential=True,
                )
            )
    return dependencies


def collect_dependency_candidates(lecture_id: str, target_slide_id: int):
    slides = list_slides(lecture_id)
    by_id = {slide.slide_id: slide for slide in slides}
    nearby_ids = [slide_id for slide_id in range(max(1, target_slide_id - 5), target_slide_id)]
    candidates = [by_id[slide_id] for slide_id in nearby_ids if slide_id in by_id]

    target = by_id.get(target_slide_id)
    if target:
        search = search_slides_by_topic(lecture_id, target.title or target.raw_text[:120], top_k=5)
        for match in search.matches:
            if match.slide_id < target_slide_id and match.slide_id in by_id:
                if all(existing.slide_id != match.slide_id for existing in candidates):
                    candidates.append(by_id[match.slide_id])
    return candidates


def infer_dependency(slide, candidate) -> DependencyRecord | None:
    target_text = f"{slide.title} {slide.raw_text}".lower()
    candidate_text = f"{candidate.title} {candidate.raw_text}".lower()
    if candidate.slide_id >= slide.slide_id:
        return None

    formula_target = any(token in target_text for token in ["exercise", "bài tập", "apply", "áp dụng"])
    formula_source = any(token in candidate_text for token in ["formula", "công thức", "=", "equation"])
    if formula_target and formula_source:
        return DependencyRecord(
            lecture_id=slide.lecture_id,
            source_slide_id=slide.slide_id,
            required_slide_id=candidate.slide_id,
            dependency_type="formula",
            reason=f"Slide {slide.slide_id} áp dụng công thức được giới thiệu ở slide {candidate.slide_id}.",
            confidence=0.72,
            is_essential=True,
        )

    shared_keywords = set(slide.keywords).intersection(candidate.keywords)
    intro_source = any(token in candidate_text for token in ["definition", "định nghĩa", "concept", "khái niệm"])
    if intro_source and shared_keywords:
        return DependencyRecord(
            lecture_id=slide.lecture_id,
            source_slide_id=slide.slide_id,
            required_slide_id=candidate.slide_id,
            dependency_type="definition",
            reason=f"Slide {candidate.slide_id} định nghĩa các khái niệm nền tảng được dùng lại ở slide {slide.slide_id}.",
            confidence=0.64,
            is_essential=True,
        )
    return None


def are_same_topic(previous, current) -> bool:
    prev_tokens = topic_tokens(f"{previous.title} {previous.raw_text}")
    curr_tokens = topic_tokens(f"{current.title} {current.raw_text}")
    shared = prev_tokens.intersection(curr_tokens)
    if len(shared) >= 3:
        return True
    ai_system_terms = {"agent", "chatbot", "bot", "tool", "tools", "memory", "rule", "system", "hệ", "thống"}
    if len(shared.intersection(ai_system_terms)) >= 2:
        return True
    sequence_terms = {"so", "sánh", "ví", "dụ", "example", "compare", "comparison", "spectrum"}
    return bool(prev_tokens.intersection(sequence_terms) and curr_tokens.intersection(ai_system_terms))


def topic_tokens(text: str) -> set[str]:
    stop = {
        "slide",
        "trang",
        "này",
        "của",
        "cho",
        "với",
        "the",
        "and",
        "for",
        "this",
        "that",
        "một",
        "các",
        "kiểu",
        "nhanh",
    }
    tokens = re.findall(r"[\wÀ-ỹ']{2,}", text.lower())
    normalized = {token for token in tokens if token not in stop}
    if "hệ" in normalized and "thống" in normalized:
        normalized.add("hệ_thống")
    return normalized


def infer_continuation_type(slide) -> str:
    text = f"{slide.title} {slide.raw_text}".lower()
    if any(token in text for token in ["so sánh", "compare", "comparison"]):
        return "comparison"
    if any(token in text for token in ["ví dụ", "example", "bài toán", "exercise", "áp dụng", "apply"]):
        return "application"
    return "continuation"


def dedupe_and_validate_dependencies(
    lecture_id: str,
    dependencies: list[DependencyRecord],
    valid_slide_ids: set[int],
    slides_by_id: dict[int, object] | None = None,
) -> list[DependencyRecord]:
    best: dict[tuple[int, int], DependencyRecord] = {}
    for dep in dependencies:
        if dep.lecture_id != lecture_id:
            dep.lecture_id = lecture_id
        if dep.source_slide_id == dep.required_slide_id:
            continue
        if dep.source_slide_id not in valid_slide_ids or dep.required_slide_id not in valid_slide_ids:
            continue
        if dep.dependency_type not in ALLOWED_TYPES:
            dep.dependency_type = "concept"
        required_slide = slides_by_id.get(dep.required_slide_id) if slides_by_id else None
        if required_slide and is_section_intro(required_slide) and dep.dependency_type not in {"definition", "formula"}:
            dep.is_essential = False
            dep.reason = (
                f"Slide {dep.required_slide_id} là slide mở đầu của phần này; "
                "có thể giúp định hướng nhưng không phải nội dung bắt buộc."
            )
        key = (dep.source_slide_id, dep.required_slide_id)
        current = best.get(key)
        if current is None or dep.confidence > current.confidence:
            best[key] = dep
    return sorted(best.values(), key=lambda dep: (dep.source_slide_id, dep.required_slide_id))


def is_section_intro(slide) -> bool:
    text = f"{slide.title}\n{slide.raw_text}".strip()
    lines = [line.strip() for line in slide.raw_text.splitlines() if line.strip()]
    has_detail_markers = any(
        marker in slide.raw_text.lower()
        for marker in ["so sánh", "ví dụ", "bài toán", "if/else", "tool use", "cost", "risk", "memory", "formula", "="]
    )
    return slide.content_type == "text" and len(text) < 260 and len(lines) <= 3 and not has_detail_markers


def export_dependency_map(lecture_id: str) -> Path:
    path = get_settings().lectures_dir / lecture_id / "dependency_map.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    deps = [dep.model_dump() for dep in list_dependencies(lecture_id)]
    path.write_text(json.dumps(deps, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def import_dependency_map(lecture_id: str) -> list[DependencyRecord]:
    path = get_settings().lectures_dir / lecture_id / "dependency_map.json"
    if not path.exists():
        return []
    records = []
    for item in json.loads(path.read_text(encoding="utf-8")):
        if item.get("dependency_type") not in ALLOWED_TYPES:
            item["dependency_type"] = "concept"
        records.append(
            DependencyRecord(lecture_id=lecture_id, **{k: v for k, v in item.items() if k != "lecture_id"})
        )
    upsert_dependencies(lecture_id, records)
    return records
