from __future__ import annotations

import logging
import math
import re
from collections import Counter

from app.config import get_settings
from app.repositories.slide_repository import list_slides
from app.schemas import SlideRecord, SlideSearchMatch, SlideSearchResult
from app.services.embedding_service import query_collection

# Standard Okapi BM25 hyperparameters.
_BM25_K1 = 1.5
_BM25_B = 0.75
# Reciprocal Rank Fusion constant (the usual default from IR literature, e.g.
# Elasticsearch's RRF). Only a slide's RANK in each ranking matters, not the raw
# score, so vector cosine-similarity and BM25's unbounded score never need to be
# normalized onto a shared scale to be combined.
_RRF_K = 60

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[\wÀ-ỹ']{2,}")
_STOPWORDS = {
    "the", "and", "for", "this", "that", "with", "from", "are", "was",
    "của", "và", "các", "cho", "với", "một", "là", "này", "những", "được", "trong", "có", "không", "để",
}


def search_slides_by_topic(lecture_id: str, query_text: str, top_k: int | None = None) -> SlideSearchResult:
    """Hybrid retrieval: fuse dense vector search (catches paraphrases/synonyms)
    with lexical BM25 (catches exact terms, codes, formulas that an embedding can
    blur together -- e.g. "ReAct", "gpt-4o", "Slide 12") via Reciprocal Rank
    Fusion. Either signal can be empty (e.g. Chroma unavailable, or a query with
    no lexical overlap) without special-casing: RRF just sums whatever rankings
    are non-empty.
    """
    top_k = top_k or get_settings().default_top_k
    slides = list_slides(lecture_id)
    if not slides:
        return SlideSearchResult(matches=[])
    slides_by_id = {slide.slide_id: slide for slide in slides}

    candidate_pool = max(top_k * 3, 15)
    vector_ranked = _vector_rank(lecture_id, query_text, candidate_pool)
    bm25_ranked = _bm25_rank(slides, query_text, candidate_pool)

    fused: dict[int, float] = {}
    for ranked_list in (vector_ranked, bm25_ranked):
        for rank, slide_id in enumerate(ranked_list):
            fused[slide_id] = fused.get(slide_id, 0.0) + 1.0 / (_RRF_K + rank + 1)

    if not fused:
        return SlideSearchResult(matches=[])

    ranked_ids = sorted(fused.items(), key=lambda item: item[1], reverse=True)[:top_k]
    max_score = ranked_ids[0][1]

    matches = []
    for slide_id, fused_score in ranked_ids:
        slide = slides_by_id.get(slide_id)
        if not slide:
            continue
        matches.append(
            SlideSearchMatch(
                slide_id=slide_id,
                title=slide.title or f"Slide {slide_id}",
                score=round(fused_score / max_score, 4) if max_score else 0.0,
                snippet=slide.raw_text[:240],
            )
        )
    return SlideSearchResult(matches=matches)


def _vector_rank(lecture_id: str, query_text: str, n_results: int) -> list[int]:
    """Semantic ranking via Chroma vector search. Returns slide_ids best-first."""
    try:
        result = query_collection(
            "slide_embeddings",
            query_text,
            where={"lecture_id": lecture_id},
            n_results=n_results,
        )
        metadatas = result.get("metadatas", [[]])[0]
        return [int(metadata["slide_id"]) for metadata in metadatas]
    except Exception:
        # Falls back to BM25-only silently by design (Chroma is an optimization,
        # not a hard dependency) -- but it must be logged, not just swallowed.
        # This exact bare-except previously hid a real bug for a long time: a
        # Chroma collection created under stale 64-dim local-hash embeddings
        # (from when OPENAI_API_KEY failed to load) raised InvalidArgumentError
        # against every real 1536-dim OpenAI embedding, and every call silently
        # fell back to BM25-only with no sign anything was wrong.
        logger.exception("_vector_rank: vector search failed for lecture_id=%s, falling back to BM25-only.", lecture_id)
        return []


def _bm25_rank(slides: list[SlideRecord], query_text: str, top_n: int) -> list[int]:
    """Lexical ranking via Okapi BM25 over slide title + raw text + visuals +
    keywords. Returns slide_ids best-first; slides with zero term overlap with
    the query are excluded rather than ranked with a meaningless zero score."""
    query_terms = _tokenize(query_text)
    if not query_terms:
        return []

    docs = [_tokenize(_slide_search_text(slide)) for slide in slides]
    doc_lengths = [len(doc) for doc in docs]
    avg_len = (sum(doc_lengths) / len(doc_lengths)) if doc_lengths else 0.0
    if not avg_len:
        return []

    doc_freq: Counter[str] = Counter()
    for doc in docs:
        doc_freq.update(set(doc))
    n_docs = len(docs)

    scored: list[tuple[int, float]] = []
    for slide, doc, doc_len in zip(slides, docs, doc_lengths):
        term_counts = Counter(doc)
        score = 0.0
        for term in query_terms:
            freq = term_counts.get(term, 0)
            if not freq:
                continue
            n_t = doc_freq.get(term, 0)
            idf = math.log((n_docs - n_t + 0.5) / (n_t + 0.5) + 1)
            denom = freq + _BM25_K1 * (1 - _BM25_B + _BM25_B * doc_len / avg_len)
            score += idf * (freq * (_BM25_K1 + 1)) / denom
        if score > 0:
            scored.append((slide.slide_id, score))

    scored.sort(key=lambda item: item[1], reverse=True)
    return [slide_id for slide_id, _score in scored[:top_n]]


def _slide_search_text(slide: SlideRecord) -> str:
    return " ".join([slide.title, slide.raw_text, slide.visual_description, " ".join(slide.keywords)])


def _tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOPWORDS]
