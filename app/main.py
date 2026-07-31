from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.agents.coordinator import run_coordinator
from app.config import get_settings
from app.database import init_db
from app.repositories.dependency_repository import list_dependencies
from app.repositories.lecture_repository import get_lecture, list_all_lectures
from app.repositories.slide_repository import list_slides
from app.schemas import (
    LectureUploadResponse,
    ProcessLectureRequest,
    SummarizeLectureRequest,
)
from app.services.dependency_service import build_dependency_map, import_dependency_map
from app.services.embedding_service import build_slide_embeddings
from app.services.parser_service import process_lecture_file, safe_lecture_id
from app.services.vision_service import enrich_slide_visuals


app = FastAPI(title="Smart Lecture Summarizer Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/lectures")
def list_lectures():
    init_db()
    return list_all_lectures()


@app.post("/api/lectures/upload", response_model=LectureUploadResponse)
async def upload_lecture(file: UploadFile = File(...)):
    init_db()
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".pptx"}:
        raise HTTPException(status_code=400, detail="Only PDF and PPTX files are supported.")

    lecture_id = safe_lecture_id(Path(file.filename or "lecture"))
    lecture_dir = get_settings().lectures_dir / lecture_id
    lecture_dir.mkdir(parents=True, exist_ok=True)
    source_path = lecture_dir / f"upload{suffix}"
    with source_path.open("wb") as fh:
        shutil.copyfileobj(file.file, fh)

    result = process_lecture_file(source_path, lecture_id=lecture_id)
    try:
        build_slide_embeddings(lecture_id)
    except Exception:
        pass
    try:
        build_dependency_map(lecture_id)
    except Exception:
        pass
    lecture = get_lecture(lecture_id)
    if not lecture:
        raise HTTPException(status_code=500, detail="Lecture was not created.")
    return LectureUploadResponse(
        lecture_id=lecture.lecture_id,
        title=lecture.title,
        source_filename=lecture.source_filename,
        total_slides=result.total_slides,
        processing_status=result.processing_status,
    )


@app.post("/api/lectures/{lecture_id}/process")
def process_lecture(lecture_id: str, request: ProcessLectureRequest):
    init_db()
    lecture = get_lecture(lecture_id)
    if not lecture:
        raise HTTPException(status_code=404, detail="Lecture not found.")
    source = _find_source_file(lecture_id)
    if not source:
        raise HTTPException(status_code=404, detail="Lecture source file not found.")

    result = process_lecture_file(source, lecture_id=lecture_id)
    if request.run_vlm:
        enrich_slide_visuals(lecture_id)
    if request.rebuild_embeddings:
        build_slide_embeddings(lecture_id)
    dependency_count = len(list_dependencies(lecture_id))
    if request.build_dependencies:
        manual = import_dependency_map(lecture_id)
        deps = manual if manual else build_dependency_map(lecture_id)
        dependency_count = len(deps)
    result.dependency_count = dependency_count
    return result


@app.get("/api/lectures/{lecture_id}/status")
def lecture_status(lecture_id: str):
    init_db()
    lecture = get_lecture(lecture_id)
    if not lecture:
        raise HTTPException(status_code=404, detail="Lecture not found.")
    return lecture


@app.get("/api/lectures/{lecture_id}/slides")
def lecture_slides(lecture_id: str):
    init_db()
    if not get_lecture(lecture_id):
        raise HTTPException(status_code=404, detail="Lecture not found.")
    return {"lecture_id": lecture_id, "slides": list_slides(lecture_id)}


@app.post("/api/summarize-lecture")
def summarize_lecture(request: SummarizeLectureRequest):
    init_db()
    if not get_lecture(request.lecture_id):
        raise HTTPException(status_code=404, detail="Lecture not found.")
    try:
        return run_coordinator(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _find_source_file(lecture_id: str) -> Path | None:
    lecture_dir = get_settings().lectures_dir / lecture_id
    for name in ["source.pdf", "source.pptx", "upload.pdf", "upload.pptx"]:
        path = lecture_dir / name
        if path.exists():
            return path
    matches = list(lecture_dir.glob("source.*")) + list(lecture_dir.glob("upload.*"))
    return matches[0] if matches else None
