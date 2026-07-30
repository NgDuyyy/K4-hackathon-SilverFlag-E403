from __future__ import annotations

from app.database import get_connection
from app.schemas import DependencyRecord


def upsert_dependencies(lecture_id: str, dependencies: list[DependencyRecord]) -> None:
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO dependencies
                (lecture_id, source_slide_id, required_slide_id, dependency_type, reason, confidence, is_essential)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    lecture_id,
                    dep.source_slide_id,
                    dep.required_slide_id,
                    dep.dependency_type,
                    dep.reason,
                    dep.confidence,
                    1 if dep.is_essential else 0,
                )
                for dep in dependencies
            ],
        )


def replace_dependencies(lecture_id: str, dependencies: list[DependencyRecord]) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM dependencies WHERE lecture_id = ?", (lecture_id,))
    upsert_dependencies(lecture_id, dependencies)


def list_dependencies(lecture_id: str) -> list[DependencyRecord]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM dependencies WHERE lecture_id = ? ORDER BY source_slide_id, required_slide_id",
            (lecture_id,),
        ).fetchall()
    return [
        DependencyRecord(
            lecture_id=row["lecture_id"],
            source_slide_id=row["source_slide_id"],
            required_slide_id=row["required_slide_id"],
            dependency_type=row["dependency_type"],
            reason=row["reason"],
            confidence=row["confidence"],
            is_essential=bool(row["is_essential"]),
        )
        for row in rows
    ]


def dependencies_for_sources(lecture_id: str, source_slide_ids: list[int]) -> list[DependencyRecord]:
    if not source_slide_ids:
        return []
    placeholders = ",".join("?" for _ in source_slide_ids)
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM dependencies
            WHERE lecture_id = ? AND source_slide_id IN ({placeholders})
            ORDER BY source_slide_id, required_slide_id
            """,
            (lecture_id, *source_slide_ids),
        ).fetchall()
    return [
        DependencyRecord(
            lecture_id=row["lecture_id"],
            source_slide_id=row["source_slide_id"],
            required_slide_id=row["required_slide_id"],
            dependency_type=row["dependency_type"],
            reason=row["reason"],
            confidence=row["confidence"],
            is_essential=bool(row["is_essential"]),
        )
        for row in rows
    ]
