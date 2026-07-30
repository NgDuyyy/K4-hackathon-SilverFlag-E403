from __future__ import annotations

import json

from app.database import get_connection


def save_summary_record(
    cache_id: str,
    lecture_id: str,
    lecture_hash: str,
    selected_slide_ids: list[int],
    included_slide_ids: list[int],
    normalized_query: str,
    summary_mode: str,
    output_language: str,
    model: str,
    prompt_version: str,
    summary: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO summaries
                (cache_id, lecture_id, lecture_hash, selected_slide_ids_json, included_slide_ids_json,
                 normalized_query, summary_mode, output_language, model, prompt_version, summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cache_id,
                lecture_id,
                lecture_hash,
                json.dumps(sorted(selected_slide_ids)),
                json.dumps(sorted(included_slide_ids)),
                normalized_query,
                summary_mode,
                output_language,
                model,
                prompt_version,
                summary,
            ),
        )


def find_exact_summary(
    lecture_id: str,
    lecture_hash: str,
    included_slide_ids: list[int],
    normalized_query: str,
    summary_mode: str,
    output_language: str,
    model: str,
    prompt_version: str,
):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM summaries
            WHERE lecture_id = ?
              AND lecture_hash = ?
              AND included_slide_ids_json = ?
              AND normalized_query = ?
              AND summary_mode = ?
              AND output_language = ?
              AND model = ?
              AND prompt_version = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (
                lecture_id,
                lecture_hash,
                json.dumps(sorted(included_slide_ids)),
                normalized_query,
                summary_mode,
                output_language,
                model,
                prompt_version,
            ),
        ).fetchone()


def list_summary_candidates(
    lecture_id: str,
    lecture_hash: str,
    included_slide_ids: list[int],
    summary_mode: str,
    output_language: str,
    model: str,
    prompt_version: str,
):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM summaries
            WHERE lecture_id = ?
              AND lecture_hash = ?
              AND included_slide_ids_json = ?
              AND summary_mode = ?
              AND output_language = ?
              AND model = ?
              AND prompt_version = ?
            ORDER BY created_at DESC
            """,
            (
                lecture_id,
                lecture_hash,
                json.dumps(sorted(included_slide_ids)),
                summary_mode,
                output_language,
                model,
                prompt_version,
            ),
        ).fetchall()
