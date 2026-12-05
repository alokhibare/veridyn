from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel


class PhotoRecordResponse(BaseModel):
    id: UUID
    label: str
    reference_code: str | None = None
    category: str
    notes: str | None = None
    file_name: str
    mime_type: str
    file_size_bytes: int
    content_hash: str
    width: int | None = None
    height: int | None = None
    image_url: str
    created_at: datetime


class PhotoListResponse(BaseModel):
    items: list[PhotoRecordResponse]
    total: int


class PhotoUploadBatchResponse(BaseModel):
    added: list[PhotoRecordResponse]
    skipped: list[dict[str, str]]
    total_added: int


class UploadedFileMeta(BaseModel):
    file_name: str
    file_size_bytes: int
    content_hash: str
    width: int
    height: int


class ForensicRiskSummary(BaseModel):
    level: Literal["low", "medium", "high", "critical"]
    score: float
    reasons: list[str]


class ForensicSignalOutput(BaseModel):
    status: Literal["passed", "failed", "warning", "inconclusive", "not_applicable"]
    score: float
    explanation: str
    method: str
    supporting_region: dict[str, Any] | list[float] | str | None = None


class ForensicFlaggedRegion(BaseModel):
    region_name: str
    x: float
    y: float
    width: float
    height: float
    anomaly_type: str
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    description: str
    source_module: str


class PhotoCheckResponse(BaseModel):
    check_id: str
    case_id: str
    document_type: str
    document_hash: str
    audit_timestamp: datetime
    verified: bool
    verdict: Literal["VERIFIED", "HIGH_RISK"]
    match_type: Literal["EXACT_HASH", "VISUAL_MATCH", "RISK_FLAGGED"]
    confidence_score: float
    confidence: float
    recommended_action: Literal["ACCEPT", "HUMAN_REVIEW", "REJECT"]
    message: str
    risk: ForensicRiskSummary
    signals: dict[str, ForensicSignalOutput]
    regions: list[ForensicFlaggedRegion]
    explanations: list[str]
    uploaded_file: UploadedFileMeta


class HumanReviewRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED", "NEEDS_FURTHER_REVIEW"]
    notes: str | None = None


class HumanReviewResponse(BaseModel):
    case_id: str
    decision: str
    notes: str | None = None
    status: str
    reviewed_at: datetime
