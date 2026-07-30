from __future__ import annotations

import json

from app.database import get_connection
from app.schemas import SlideRecord


def upsert_slides(lecture_id: str, slides: list[SlideRecord]) -> None:
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO slides
                (lecture_id, slide_id, title, raw_text, visual_description, table_content_json,
                 speaker_notes, keywords_json, content_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    lecture_id,
                    slide.slide_id,
                    slide.title,
                    slide.raw_text,
                    slide.visual_description,
                    json.dumps(slide.table_content, ensure_ascii=False),
                    slide.speaker_notes,
                    json.dumps(slide.keywords, ensure_ascii=False),
                    slide.content_type,
                )
                for slide in slides
            ],
        )


def _row_to_slide(row) -> SlideRecord:
    data = dict(row)
    return SlideRecord(
        lecture_id=data["lecture_id"],
        slide_id=data["slide_id"],
        title=data["title"],
        raw_text=data["raw_text"],
        visual_description=data["visual_description"],
        table_content=json.loads(data["table_content_json"] or "[]"),
        speaker_notes=data["speaker_notes"],
        keywords=json.loads(data["keywords_json"] or "[]"),
        content_type=data["content_type"],
    )


def list_slides(lecture_id: str) -> list[SlideRecord]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM slides WHERE lecture_id = ? ORDER BY slide_id",
            (lecture_id,),
        ).fetchall()
    return [_row_to_slide(row) for row in rows]


def get_slides(lecture_id: str, slide_ids: list[int]) -> list[SlideRecord]:
    if not slide_ids:
        return []
    placeholders = ",".join("?" for _ in slide_ids)
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM slides
            WHERE lecture_id = ? AND slide_id IN ({placeholders})
            ORDER BY slide_id
            """,
            (lecture_id, *slide_ids),
        ).fetchall()
    return [_row_to_slide(row) for row in rows]


def update_slide_visuals(lecture_id: str, slide: SlideRecord) -> None:
    upsert_slides(lecture_id, [slide])
