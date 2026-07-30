from __future__ import annotations

import base64
import json
from pathlib import Path

from openai import OpenAI

from app.config import get_settings
from app.repositories.slide_repository import list_slides, update_slide_visuals
from app.schemas import SlideRecord, SlideVisualAnalysis


class VisionParser:
    def parse_slide(self, image_path: Path, extracted_text: str) -> SlideVisualAnalysis:
        settings = get_settings()
        if settings.vlm_provider != "openai" or not settings.openai_api_key:
            return SlideVisualAnalysis(
                visual_description="VLM skipped: provider/key not configured.",
                content_type="visual",
            )

        encoded = base64.b64encode(Path(image_path).read_bytes()).decode("ascii")
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.vlm_model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "Return compact JSON describing the slide visuals, tables, labels, and content_type.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Extracted text:\n{extracted_text}"},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{encoded}"},
                        },
                    ],
                },
            ],
        )
        content = response.choices[0].message.content or "{}"
        return SlideVisualAnalysis(**json.loads(content))


def should_use_vlm(slide: SlideRecord, image_path: Path | None) -> bool:
    if not image_path or not image_path.exists():
        return False
    short_text = len(slide.raw_text.strip()) < 120
    visual_type = slide.content_type in {"visual", "formula", "exercise"}
    return short_text or visual_type


def enrich_slide_visuals(lecture_id: str, max_slides: int | None = None) -> None:
    parser = VisionParser()
    lecture_dir = get_settings().lectures_dir / lecture_id / "slides"
    slides = list_slides(lecture_id)
    processed = 0
    for slide in slides:
        image_path = lecture_dir / f"slide_{slide.slide_id:03d}.png"
        if not should_use_vlm(slide, image_path):
            continue
        try:
            analysis = parser.parse_slide(image_path, slide.raw_text)
            slide.visual_description = analysis.visual_description
            slide.table_content = analysis.table_content
            slide.content_type = analysis.content_type or slide.content_type
        except Exception as exc:
            slide.visual_description = f"VLM failed for this slide: {exc}"
        update_slide_visuals(lecture_id, slide)
        processed += 1
        if max_slides is not None and processed >= max_slides:
            break
