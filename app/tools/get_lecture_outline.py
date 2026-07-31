from __future__ import annotations

from app.repositories.slide_repository import list_slides


def get_lecture_outline(lecture_id: str) -> dict[str, object]:
    slides = list_slides(lecture_id)
    outline = [
        {
            "slide_id": slide.slide_id,
            "title": slide.title or f"Slide {slide.slide_id}",
            "keywords": slide.keywords[:5],
        }
        for slide in slides
    ]
    return {"lecture_id": lecture_id, "total_slides": len(slides), "outline": outline}
