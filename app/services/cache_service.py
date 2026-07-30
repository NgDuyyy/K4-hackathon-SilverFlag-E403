from __future__ import annotations

import hashlib
import json
import re

from app.config import get_settings
from app.repositories.lecture_repository import get_lecture
from app.repositories.summary_repository import (
    find_exact_summary,
    list_summary_candidates,
    save_summary_record,
)
from app.schemas import CompletedSummaryResponse, SummarizeLectureRequest, SummaryCacheHit
from app.services.embedding_service import cosine_similarity, embed_texts


def normalize_query(query: str) -> str:
    normalized = query.strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = re.sub(r"[^\wÀ-ỹ\s]", "", normalized)
    return normalized


def lookup_exact_cache(
    request: SummarizeLectureRequest, final_slide_ids: list[int]
) -> SummaryCacheHit | None:
    lecture = get_lecture(request.lecture_id)
    if not lecture:
        return None
    row = find_exact_summary(
        request.lecture_id,
        lecture.source_hash,
        final_slide_ids,
        normalize_query(request.query),
        request.summary_mode,
        request.output_language,
        get_settings().summary_model,
        get_settings().prompt_version,
    )
    if not row:
        return None
    included = json.loads(row["included_slide_ids_json"])
    return SummaryCacheHit(
        summary=row["summary"],
        included_slide_ids=included,
        source_slides=included,
        cache_id=row["cache_id"],
    )


def lookup_semantic_cache(
    request: SummarizeLectureRequest, final_slide_ids: list[int]
) -> SummaryCacheHit | None:
    lecture = get_lecture(request.lecture_id)
    if not lecture:
        return None
    candidates = list_summary_candidates(
        request.lecture_id,
        lecture.source_hash,
        final_slide_ids,
        request.summary_mode,
        request.output_language,
        get_settings().summary_model,
        get_settings().prompt_version,
    )
    if not candidates:
        return None
    query_embedding = embed_texts([normalize_query(request.query)])[0]
    best = None
    best_score = -1.0
    for row in candidates:
        candidate_embedding = embed_texts([row["normalized_query"]])[0]
        score = cosine_similarity(query_embedding, candidate_embedding)
        if score > best_score:
            best = row
            best_score = score
    if best is None or best_score < get_settings().semantic_cache_threshold:
        return None
    included = json.loads(best["included_slide_ids_json"])
    return SummaryCacheHit(
        summary=best["summary"],
        included_slide_ids=included,
        source_slides=included,
        cache_id=best["cache_id"],
    )


def save_summary_cache(request: SummarizeLectureRequest, response: CompletedSummaryResponse) -> None:
    lecture = get_lecture(request.lecture_id)
    if not lecture:
        return
    key_material = "|".join(
        [
            lecture.source_hash,
            ",".join(map(str, sorted(response.included_slide_ids))),
            normalize_query(request.query),
            request.summary_mode,
            request.output_language,
            get_settings().summary_model,
            get_settings().prompt_version,
        ]
    )
    cache_id = hashlib.sha256(key_material.encode("utf-8")).hexdigest()
    save_summary_record(
        cache_id=cache_id,
        lecture_id=request.lecture_id,
        lecture_hash=lecture.source_hash,
        selected_slide_ids=request.slide_ids,
        included_slide_ids=response.included_slide_ids,
        normalized_query=normalize_query(request.query),
        summary_mode=request.summary_mode,
        output_language=request.output_language,
        model=get_settings().summary_model,
        prompt_version=get_settings().prompt_version,
        summary=response.summary,
    )
