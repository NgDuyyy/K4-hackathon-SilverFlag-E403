from __future__ import annotations

from app.repositories.slide_repository import get_slides
from app.schemas import SlideContentResult


def get_slide_contents(lecture_id: str, slide_ids: list[int]) -> SlideContentResult:
    slides = get_slides(lecture_id, slide_ids)
    found_ids = {slide.slide_id for slide in slides}
    missing = sorted(set(slide_ids) - found_ids)
    if missing:
        raise ValueError(f"Slide ID(s) do not exist in lecture {lecture_id}: {missing}")
    return SlideContentResult(slides=slides)
