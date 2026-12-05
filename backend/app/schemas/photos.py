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


class ClosestCandidateInfo(BaseModel):
    id: str
    label: str
    reference_code: str | None = None
    confidence_score: float
    reason: str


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
    present_in_database: bool
    verdict: Literal["PRESENT", "NOT_PRESENT"]
    match_type: Literal["EXACT_HASH", "VISUAL_MATCH", "NOT_FOUND"]
    confidence_score: float
    database_count: int
    message: str
    uploaded_file: UploadedFileMeta
    matched_photo: PhotoRecordResponse | None = None
    closest_candidate: ClosestCandidateInfo | None = None
    signals: PhotoCheckSignals
    checked_at: datetime


class PhotoCheckHistoryItem(BaseModel):
    id: UUID
    uploaded_filename: str
    uploaded_hash: str
    present_in_database: bool
    match_type: str
    confidence_score: float
    matched_photo_id: UUID | None = None
    matched_label: str | None = None
    created_at: datetime


class PhotoCheckHistoryResponse(BaseModel):
    items: list[PhotoCheckHistoryItem]
    total: int
