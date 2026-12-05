from datetime import datetime
from typing import Literal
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


class PhotoCheckSignals(BaseModel):
    sha256_match: bool
    visual_similarity: float
    keypoint_inliers: int | None = None
    aligned_ncc: float
    regional_consistency: float
    dhash_similarity: float
    reason: str


class PhotoCheckResponse(BaseModel):
    check_id: str
    verified: bool
    verdict: Literal["VERIFIED", "NOT_VERIFIED"]
    match_type: Literal["EXACT_HASH", "VISUAL_MATCH", "NOT_FOUND"]
    confidence_score: float
    message: str
    uploaded_file: UploadedFileMeta
    signals: PhotoCheckSignals
    checked_at: datetime
