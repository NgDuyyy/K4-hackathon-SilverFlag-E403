from __future__ import annotations

from collections import defaultdict

from app.repositories.dependency_repository import dependencies_for_sources
from app.repositories.slide_repository import get_slides
from app.schemas import DependencyCheckResult, MissingDependency


def check_slide_dependencies(lecture_id: str, slide_ids: list[int]) -> DependencyCheckResult:
    selected = set(slide_ids)
    existing = {slide.slide_id for slide in get_slides(lecture_id, slide_ids)}
    if selected != existing:
        missing_ids = sorted(selected - existing)
        raise ValueError(f"Slide ID(s) do not exist in lecture {lecture_id}: {missing_ids}")

    grouped: dict[int, list[int]] = defaultdict(list)
    reasons: dict[int, str] = {}
    essentials: dict[int, bool] = {}
    for dep in dependencies_for_sources(lecture_id, slide_ids):
        if not dep.is_essential:
            continue
        if dep.required_slide_id in selected:
            continue
        grouped[dep.required_slide_id].append(dep.source_slide_id)
        reasons[dep.required_slide_id] = dep.reason
        essentials[dep.required_slide_id] = dep.is_essential

    return DependencyCheckResult(
        missing_dependencies=[
            MissingDependency(
                slide_id=required_id,
                required_by=sorted(set(required_by)),
                reason=reasons[required_id],
                is_essential=essentials.get(required_id, True),
            )
            for required_id, required_by in sorted(grouped.items())
        ]
    )
