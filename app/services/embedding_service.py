from __future__ import annotations

import hashlib
import logging
import math

from openai import OpenAI

from app.config import get_settings
from app.repositories.slide_repository import list_slides
from app.schemas import SlideRecord

logger = logging.getLogger(__name__)


def embed_texts(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if settings.openai_api_key:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.embeddings.create(model=settings.embedding_model, input=texts)
        return [item.embedding for item in response.data]
    return [_local_embedding(text) for text in texts]


def build_slide_embeddings(lecture_id: str) -> None:
    slides = list_slides(lecture_id)
    if not slides:
        return
    texts = [_slide_embedding_text(slide) for slide in slides]
    embeddings = embed_texts(texts)
    ids = [f"{lecture_id}:{slide.slide_id}" for slide in slides]
    metadatas = [
        {"lecture_id": lecture_id, "slide_id": slide.slide_id, "content_type": slide.content_type}
        for slide in slides
    ]
    documents = [text[:4000] for text in texts]
    try:
        collection = _get_collection("slide_embeddings")
        collection.upsert(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=documents)
    except Exception:
        # Chroma is an optimization for the demo; BM25 fallback search still
        # works without it. Still logged, not silently swallowed -- e.g. an
        # embedding-dimension mismatch (mixing real OpenAI embeddings with the
        # local hash fallback used when no API key is configured) raises here
        # and previously vanished with no trace at all.
        logger.exception("build_slide_embeddings: failed to upsert embeddings for lecture_id=%s", lecture_id)
        return


def query_collection(collection_name: str, query_text: str, where: dict, n_results: int):
    collection = _get_collection(collection_name)
    query_embedding = embed_texts([query_text])[0]
    return collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where=where,
        include=["documents", "metadatas", "distances"],
    )


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _slide_embedding_text(slide: SlideRecord) -> str:
    return "\n".join(
        [
            slide.title,
            slide.raw_text,
            slide.visual_description,
            " ".join(slide.keywords),
        ]
    )


def _local_embedding(text: str, dimensions: int = 64) -> list[float]:
    vector = [0.0] * dimensions
    for token in text.lower().split():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dimensions
        vector[idx] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _get_collection(name: str):
    import chromadb

    client = chromadb.PersistentClient(path=str(get_settings().chroma_dir))
    return client.get_or_create_collection(name=name)
