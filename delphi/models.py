"""Canonical contracts; versioned doctrine definitions are loaded separately."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Status = Literal[
    "supported", "partially_supported", "gap_identified", "intentional_exception",
    "not_applicable", "insufficient_evidence", "contradicted",
]


class Evidence(BaseModel):
    id: str
    kind: str
    description: str
    path: str
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    excerpt: str = ""
    collector: str
    verification: Literal["source_observed", "inferred"] = "source_observed"


class Assessment(BaseModel):
    principle_id: str
    title: str
    status: Status
    rationale: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "low"
    recommendations: list[str] = Field(default_factory=list)
    evaluator: str


class EvaluatorRef(BaseModel):
    """The exact evaluator definition a review ran; the digest detects later in-place edits."""
    id: str
    version: str
    stage: str
    digest: str


class LLMCall(BaseModel):
    """One model request for one principle, as sent and as answered. Stored outside the report.

    Holds repository excerpts (user_message) and model output, so it has the same sensitivity
    as the report itself. Never holds the API key.
    """
    seq: int
    principle_id: str
    evaluator: str
    model: str
    started_at: str
    latency_ms: int
    # accepted: answer used; rejected: model answered but failed parsing/validation;
    # error: no usable response (HTTP error, timeout, malformed body).
    outcome: Literal["accepted", "rejected", "error"]
    error: str | None = None
    http_status: int | None = None
    request_params: dict = Field(default_factory=dict)
    system_prompt: str = ""
    user_message: str = ""
    evidence_sent: int = 0
    response_model: str | None = None
    response_id: str | None = None
    finish_reason: str | None = None
    answer_text: str | None = None
    reasoning_text: str | None = None
    raw_response: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    cached_tokens: int | None = None
    total_tokens: int | None = None
    usage: dict | None = None
    static_status: str
    model_status: str | None = None
    final_status: str | None = None
    confidence: str | None = None
    cited_evidence: int | None = None
    downgraded: bool = False


class LLMRunSummary(BaseModel):
    evaluator: str
    model: str
    calls: int
    accepted: int
    rejected: int
    errors: int
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    cached_tokens: int
    total_tokens: int
    latency_ms_total: int
    latency_ms_median: int
    latency_ms_max: int
    changed_from_static: int


class ReviewReport(BaseModel):
    review_id: str
    repository_url: str
    revision: str
    doctrine_id: str
    doctrine_version: str
    doctrine_digest: str
    evaluator_versions: dict[str, str]
    # Absent on reports created before evaluator definitions were versioned.
    evaluators: list[EvaluatorRef] = Field(default_factory=list)
    llm_model: str | None = None
    llm_usage: LLMRunSummary | None = None
    rerun_of: str | None = None
    review_mode: str
    file_count: int
    scanned_bytes: int
    truncation_warning: str | None = None
    evidence: list[Evidence]
    assessments: list[Assessment]
    limitations: list[str] = Field(default_factory=list)


class ReviewRequest(BaseModel):
    repository_url: str = Field(min_length=10, max_length=2048)
    branch: str | None = Field(default=None, max_length=250)
    # Evaluator id -> version; omitted evaluators use their latest version.
    evaluator_versions: dict[str, str] | None = None


class RerunRequest(BaseModel):
    evaluator_versions: dict[str, str] | None = None


class ReviewTicket(BaseModel):
    review_id: str
    state: Literal["queued", "running", "completed", "failed", "interrupted"]
    repository_url: str
    created_at: str
    updated_at: str
    error: str | None = None
    report: ReviewReport | None = None
