from __future__ import annotations

from app.config import get_settings
from app.repositories.slide_repository import list_slides
from app.schemas import SlideSearchMatch, SlideSearchResult
from app.services.embedding_service import query_collection


def search_slides_by_topic(lecture_id: str, query_text: str, top_k: int | None = None) -> SlideSearchResult:
    top_k = top_k or get_settings().default_top_k
    try:
        result = query_collection(
            "slide_embeddings",
            query_text,
            where={"lecture_id": lecture_id},
            n_results=top_k,
        )
        ids = result.get("ids", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        documents = result.get("documents", [[]])[0]
        distances = result.get("distances", [[]])[0]
        matches = []
        for idx, metadata in enumerate(metadatas):
            doc = documents[idx] if idx < len(documents) else ""
            matches.append(
                SlideSearchMatch(
                    slide_id=int(metadata["slide_id"]),
                    title=first_line(doc) or f"Slide {metadata['slide_id']}",
                    score=max(0.0, 1.0 - float(distances[idx])) if idx < len(distances) else 0.0,
                    snippet=doc[:240],
                )
            )
        if ids:
            return SlideSearchResult(matches=matches)
    except Exception:
        pass
    return keyword_search(lecture_id, query_text, top_k)


def keyword_search(lecture_id: str, query_text: str, top_k: int) -> SlideSearchResult:
    terms = {term.lower() for term in query_text.split() if len(term) > 2}
    scored: list[tuple[float, SlideSearchMatch]] = []
    for slide in list_slides(lecture_id):
        haystack = f"{slide.title} {slide.raw_text} {slide.visual_description} {' '.join(slide.keywords)}".lower()
        score = sum(1 for term in terms if term in haystack) / max(1, len(terms))
        if score > 0:
            scored.append(
                (
                    score,
                    SlideSearchMatch(
                        slide_id=slide.slide_id,
                        title=slide.title,
                        score=score,
                        snippet=slide.raw_text[:240],
                    ),
                )
            )
    scored.sort(key=lambda item: item[0], reverse=True)
    return SlideSearchResult(matches=[match for _, match in scored[:top_k]])


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:100]
    return ""
