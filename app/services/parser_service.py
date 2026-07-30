from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import fitz

from app.config import get_settings
from app.repositories.lecture_repository import create_lecture, update_lecture_status
from app.repositories.slide_repository import upsert_slides
from app.schemas import LectureProcessResult, LectureRecord, SlideRecord


EMPTY_TEXT = "(Slide này không có nội dung văn bản trích xuất được.)"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_lecture_id(source_path: Path, lecture_id: str | None = None) -> str:
    if lecture_id:
        return lecture_id
    stem = re.sub(r"[^a-zA-Z0-9]+", "_", source_path.stem).strip("_").lower()
    return f"{stem or 'lecture'}_{uuid4().hex[:8]}"


def process_lecture_file(source_path: Path, lecture_id: str | None = None) -> LectureProcessResult:
    source_path = Path(source_path)
    if not source_path.exists():
        raise FileNotFoundError(f"Lecture source not found: {source_path}")

    settings = get_settings()
    lecture_id = safe_lecture_id(source_path, lecture_id)
    lecture_dir = settings.lectures_dir / lecture_id
    slides_dir = lecture_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)

    suffix = source_path.suffix.lower()
    stored_source = lecture_dir / f"source{suffix}"
    if source_path.resolve() != stored_source.resolve():
        shutil.copyfile(source_path, stored_source)

    source_hash = sha256_file(stored_source)
    lecture = LectureRecord(
        lecture_id=lecture_id,
        title=source_path.stem,
        source_filename=source_path.name,
        source_hash=source_hash,
        total_slides=0,
        processing_status="processing",
    )
    create_lecture(lecture)

    try:
        if suffix == ".pdf":
            slides = extract_pdf_slides(stored_source, slides_dir)
        elif suffix == ".pptx":
            slides = extract_pptx_slides(stored_source, slides_dir)
        else:
            raise ValueError("Only PDF and PPTX are supported by the backend parser.")

        upsert_slides(lecture_id, slides)
        write_structured_markdown(lecture_id, slides)
        update_lecture_status(lecture_id, "ready", len(slides))
        return LectureProcessResult(
            lecture_id=lecture_id,
            processing_status="ready",
            total_slides=len(slides),
            slide_count=len(slides),
            dependency_count=0,
        )
    except Exception:
        update_lecture_status(lecture_id, "failed")
        raise


def extract_pdf_slides(source_path: Path, output_dir: Path) -> list[SlideRecord]:
    output_dir.mkdir(parents=True, exist_ok=True)
    lecture_id = output_dir.parent.name
    slides: list[SlideRecord] = []
    with fitz.open(source_path) as doc:
        for index, page in enumerate(doc, start=1):
            raw_text = page.get_text("text").strip() or EMPTY_TEXT
            title = infer_title(raw_text, index)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            pix.save(output_dir / f"slide_{index:03d}.png")
            slides.append(
                SlideRecord(
                    lecture_id=lecture_id,
                    slide_id=index,
                    title=title,
                    raw_text=raw_text,
                    content_type=infer_content_type(raw_text),
                    keywords=infer_keywords(raw_text),
                )
            )
    if not slides:
        slides.append(
            SlideRecord(lecture_id=lecture_id, slide_id=1, title="Slide 1", raw_text=EMPTY_TEXT)
        )
    return slides


def extract_pptx_slides(source_path: Path, output_dir: Path) -> list[SlideRecord]:
    output_dir.mkdir(parents=True, exist_ok=True)
    lecture_id = output_dir.parent.name
    slides: list[SlideRecord] = []
    with ZipFile(source_path) as archive:
        slide_files = sorted(
            [name for name in archive.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", name)],
            key=lambda name: int(re.search(r"slide(\d+)\.xml$", name).group(1)),
        )
        for index, name in enumerate(slide_files, start=1):
            xml = archive.read(name).decode("utf-8", errors="ignore")
            raw_text = extract_pptx_text(xml) or EMPTY_TEXT
            slides.append(
                SlideRecord(
                    lecture_id=lecture_id,
                    slide_id=index,
                    title=infer_title(raw_text, index),
                    raw_text=raw_text,
                    content_type=infer_content_type(raw_text),
                    keywords=infer_keywords(raw_text),
                )
            )
    if not slides:
        slides.append(
            SlideRecord(lecture_id=lecture_id, slide_id=1, title="Slide 1", raw_text=EMPTY_TEXT)
        )
    return slides


def write_structured_markdown(lecture_id: str, slides: list[SlideRecord]) -> Path:
    lecture_dir = get_settings().lectures_dir / lecture_id
    lecture_dir.mkdir(parents=True, exist_ok=True)
    path = lecture_dir / "lecture.md"
    blocks: list[str] = []
    for slide in slides:
        blocks.append(
            "\n".join(
                [
                    f"<!-- SLIDE_START: {slide.slide_id} -->",
                    "",
                    f"# {slide.title or f'Slide {slide.slide_id}'}",
                    "",
                    "## Extracted Text",
                    slide.raw_text,
                    "",
                    "## Visual Description",
                    slide.visual_description or "",
                    "",
                    "## Metadata",
                    f"- Content type: {slide.content_type}",
                    f"- Keywords: {', '.join(slide.keywords)}",
                    "",
                    f"<!-- SLIDE_END: {slide.slide_id} -->",
                ]
            )
        )
    path.write_text("\n\n".join(blocks), encoding="utf-8")
    return path


def extract_pptx_text(xml: str) -> str:
    text_runs = re.findall(r"<a:t>(.*?)</a:t>", xml, flags=re.DOTALL)
    lines = [decode_xml(value).strip() for value in text_runs if decode_xml(value).strip()]
    return "\n".join(lines)


def decode_xml(value: str) -> str:
    return (
        value.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
    )


def infer_title(raw_text: str, slide_id: int) -> str:
    for line in raw_text.splitlines():
        clean = line.strip()
        if clean and clean != EMPTY_TEXT:
            return clean[:100]
    return f"Slide {slide_id}"


def infer_keywords(raw_text: str, limit: int = 8) -> list[str]:
    words = re.findall(r"[\wÀ-ỹ']{4,}", raw_text.lower())
    stop = {"this", "that", "with", "from", "trong", "slide", "của", "cho", "được", "không"}
    seen: list[str] = []
    for word in words:
        if word in stop or word in seen:
            continue
        seen.append(word)
        if len(seen) >= limit:
            break
    return seen


def infer_content_type(raw_text: str) -> str:
    lower = raw_text.lower()
    if any(token in lower for token in ["formula", "công thức", "equation", "="]):
        return "formula"
    if any(token in lower for token in ["exercise", "bài tập", "example", "ví dụ"]):
        return "exercise"
    if any(token in lower for token in ["table", "bảng", "chart", "diagram", "sơ đồ"]):
        return "visual"
    return "text"
