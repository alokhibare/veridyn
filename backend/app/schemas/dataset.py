from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentRegionCreate(BaseModel):
    region_name: str = Field(..., max_length=128)
    x: float = Field(default=0.0, ge=0.0, le=100.0)
    y: float = Field(default=0.0, ge=0.0, le=100.0)
    width: float = Field(default=0.0, ge=0.0, le=100.0)
    height: float = Field(default=0.0, ge=0.0, le=100.0)
    notes: str | None = None


class DocumentRegionResponse(DocumentRegionCreate):
    id: UUID


class DatasetDocumentResponse(BaseModel):
    id: UUID
    file_name: str
    file_size_bytes: int
    mime_type: str
    content_hash: str
    created_at: datetime


class AnalysisResultResponse(BaseModel):
    id: UUID
    module_name: str
    status: str
    score: float | None = None
    findings: dict[str, Any] | None = None


class EvidenceSignalResponse(BaseModel):
    id: UUID
    signal_key: str
    severity: str
    message: str
    details: dict[str, Any] | None = None


class AnalysisRunResponse(BaseModel):
    id: UUID
    run_type: str
    status: str
    risk_score: float | None = None
    risk_level: str | None = None
    created_at: datetime
    results: list[AnalysisResultResponse] = []
    evidence_signals: list[EvidenceSignalResponse] = []


class DatasetSampleResponse(BaseModel):
    id: UUID
    document_type: str
    label: Literal["Genuine", "Manipulated", "Reference", "Unknown"]
    severity: Literal["None", "Low", "Medium", "High", "Critical"]
    notes: str | None = None
    uploaded_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    document: DatasetDocumentResponse
    categories: list[str] = []
    regions: list[DocumentRegionResponse] = []
    latest_analysis: AnalysisRunResponse | None = None


class DatasetSampleSummaryResponse(BaseModel):
    id: UUID
    file_name: str
    document_type: str
    label: str
    severity: str
    content_hash: str
    file_size_bytes: int
    categories: list[str] = []
    created_at: datetime


class DatasetSampleListResponse(BaseModel):
    items: list[DatasetSampleSummaryResponse]
    page: int
    page_size: int
    total: int


class DatasetDashboardResponse(BaseModel):
    total_samples: int
    genuine_samples: int
    manipulated_samples: int
    reference_samples: int
    unknown_samples: int
    categories: dict[str, int]
    document_types: dict[str, int]
    recent_uploads: list[dict[str, Any]]
