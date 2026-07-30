from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import get_settings


def get_connection() -> sqlite3.Connection:
    db_path = Path(get_settings().database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS lectures (
                lecture_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source_filename TEXT NOT NULL,
                source_hash TEXT NOT NULL,
                total_slides INTEGER NOT NULL DEFAULT 0,
                processing_status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS slides (
                lecture_id TEXT NOT NULL,
                slide_id INTEGER NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                raw_text TEXT NOT NULL DEFAULT '',
                visual_description TEXT NOT NULL DEFAULT '',
                table_content_json TEXT NOT NULL DEFAULT '[]',
                speaker_notes TEXT NOT NULL DEFAULT '',
                keywords_json TEXT NOT NULL DEFAULT '[]',
                content_type TEXT NOT NULL DEFAULT 'text',
                PRIMARY KEY (lecture_id, slide_id),
                FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS dependencies (
                lecture_id TEXT NOT NULL,
                source_slide_id INTEGER NOT NULL,
                required_slide_id INTEGER NOT NULL,
                dependency_type TEXT NOT NULL,
                reason TEXT NOT NULL,
                confidence REAL NOT NULL DEFAULT 0,
                is_essential INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (lecture_id, source_slide_id, required_slide_id),
                FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS summaries (
                cache_id TEXT PRIMARY KEY,
                lecture_id TEXT NOT NULL,
                lecture_hash TEXT NOT NULL,
                selected_slide_ids_json TEXT NOT NULL,
                included_slide_ids_json TEXT NOT NULL,
                normalized_query TEXT NOT NULL,
                summary_mode TEXT NOT NULL,
                output_language TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt_version TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_summaries_lookup
                ON summaries (lecture_id, lecture_hash, summary_mode, output_language, model, prompt_version);
            """
        )
