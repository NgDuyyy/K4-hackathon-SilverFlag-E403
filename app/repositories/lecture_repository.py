from __future__ import annotations

from app.database import get_connection
from app.schemas import LectureRecord


def create_lecture(record: LectureRecord) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO lectures
                (lecture_id, title, source_filename, source_hash, total_slides, processing_status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                record.lecture_id,
                record.title,
                record.source_filename,
                record.source_hash,
                record.total_slides,
                record.processing_status,
            ),
        )


def get_lecture(lecture_id: str) -> LectureRecord | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM lectures WHERE lecture_id = ?", (lecture_id,)).fetchone()
    return LectureRecord(**dict(row)) if row else None


def list_all_lectures() -> list[LectureRecord]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM lectures ORDER BY updated_at DESC").fetchall()
    return [LectureRecord(**dict(row)) for row in rows]


def update_lecture_status(lecture_id: str, status: str, total_slides: int | None = None) -> None:
    with get_connection() as conn:
        if total_slides is None:
            conn.execute(
                "UPDATE lectures SET processing_status = ?, updated_at = CURRENT_TIMESTAMP WHERE lecture_id = ?",
                (status, lecture_id),
            )
        else:
            conn.execute(
                """
                UPDATE lectures
                SET processing_status = ?, total_slides = ?, updated_at = CURRENT_TIMESTAMP
                WHERE lecture_id = ?
                """,
                (status, total_slides, lecture_id),
            )
