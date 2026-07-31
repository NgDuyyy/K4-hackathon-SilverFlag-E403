from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


SummaryMode = Literal["brief", "detailed", "study_notes"]
ProcessingStatus = Literal["uploaded", "processing", "ready", "failed"]
DependencyType = Literal[
    "definition",
    "formula",
    "concept",
    "example",
    "application",
    "continuation",
    "comparison",
    "data_reference",
]


class LectureRecord(BaseModel):
    lecture_id: str
    title: str
    source_filename: str
    source_hash: str
    total_slides: int = 0
    processing_status: ProcessingStatus = "uploaded"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SlideRecord(BaseModel):
    lecture_id: str
    slide_id: int
    title: str = ""
    raw_text: str = ""
    visual_description: str = ""
    table_content: list[dict] = Field(default_factory=list)
    speaker_notes: str = ""
    keywords: list[str] = Field(default_factory=list)
    content_type: str = "text"


class DependencyRecord(BaseModel):
    lecture_id: str
    source_slide_id: int
    required_slide_id: int
    dependency_type: DependencyType = "concept"
    reason: str
    confidence: float = 0.0
    is_essential: bool = True


class SlideVisualAnalysis(BaseModel):
    visual_description: str = ""
    table_content: list[dict] = Field(default_factory=list)
    diagram_relationships: list[str] = Field(default_factory=list)
    important_labels: list[str] = Field(default_factory=list)
    content_type: str = "visual"


class LectureProcessResult(BaseModel):
    lecture_id: str
    processing_status: ProcessingStatus
    total_slides: int
    slide_count: int
    dependency_count: int = 0


class LectureUploadResponse(BaseModel):
    lecture_id: str
    title: str
    source_filename: str
    total_slides: int
    processing_status: ProcessingStatus


class ProcessLectureRequest(BaseModel):
    run_vlm: bool = False
    build_dependencies: bool = False
    rebuild_embeddings: bool = True


class SlideSearchMatch(BaseModel):
    slide_id: int
    title: str
    score: float
    snippet: str


class SlideSearchResult(BaseModel):
    matches: list[SlideSearchMatch] = Field(default_factory=list)


class MissingDependency(BaseModel):
    slide_id: int
    required_by: list[int]
    reason: str
    is_essential: bool = True


class DependencyCheckResult(BaseModel):
    missing_dependencies: list[MissingDependency] = Field(default_factory=list)


class SlideContentResult(BaseModel):
    slides: list[SlideRecord] = Field(default_factory=list)


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class SummarizeLectureRequest(BaseModel):
    lecture_id: str
    slide_ids: list[int] = Field(default_factory=list)
    query: str
    summary_mode: SummaryMode = "study_notes"
    output_language: str = "vi"
    include_dependencies: bool = False
    accepted_dependency_slide_ids: list[int] = Field(default_factory=list)
    skip_dependency_check: bool = False
    # Prior chat turns (most recent last), so the LLM tool-calling agent has real
    # multi-turn memory instead of relying solely on the client resending flags.
    history: list[ConversationTurn] = Field(default_factory=list)


class SummarizeSlidesInput(BaseModel):
    lecture_id: str
    slide_ids: list[int]
    query: str
    summary_mode: SummaryMode = "study_notes"
    output_language: str = "vi"


class SummarizeSlidesOutput(BaseModel):
    summary: str
    slide_citations: list[int] = Field(default_factory=list)
    key_points: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class GuardrailResult(BaseModel):
    ok: bool
    warnings: list[str] = Field(default_factory=list)


class ToolCallTrace(BaseModel):
    step: int
    actor: Literal["system", "agent", "tool"] = "agent"
    tool: str
    input_summary: str = ""
    output_summary: str = ""
    status: Literal["ok", "skipped", "error"] = "ok"


class DependencyConfirmationResponse(BaseModel):
    status: Literal["dependency_confirmation_required"] = "dependency_confirmation_required"
    selected_slide_ids: list[int]
    suggested_dependencies: list[MissingDependency]
    cache_hit: bool = False
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)


class CompletedSummaryResponse(BaseModel):
    status: Literal["completed"] = "completed"
    summary: str
    selected_slide_ids: list[int]
    included_slide_ids: list[int]
    source_slides: list[int]
    cache_hit: bool = False
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)


SummarizeLectureResponse = DependencyConfirmationResponse | CompletedSummaryResponse


class SummaryCacheHit(BaseModel):
    summary: str
    included_slide_ids: list[int]
    source_slides: list[int]
    cache_id: str


class UploadProcessResult(BaseModel):
    lecture: LectureRecord
    process_result: LectureProcessResult
