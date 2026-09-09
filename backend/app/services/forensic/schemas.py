from typing import Any, Literal
from pydantic import BaseModel, Field


class SupportingRegion(BaseModel):
    region_name: str | None = None
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    notes: str | None = None


class SignalResult(BaseModel):
    status: Literal["passed", "failed", "warning", "inconclusive", "not_applicable"] = "passed"
    score: float | None = Field(default=0.0, description="Risk or anomaly score (0-100)")
    explanation: str = Field(default="", description="Human-readable explanation of signal result")
    method: str = Field(default="", description="Technical method or algorithm used")
    supporting_region: SupportingRegion | list[float] | str | None = None
    details: dict[str, Any] = Field(default_factory=dict, description="Module specific technical measurements")


class FlaggedRegion(BaseModel):
    region_name: str
    x: float
    y: float
    width: float
    height: float
    anomaly_type: str
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    description: str
    source_module: str


class AggregatedAnalysisResult(BaseModel):
    assessment: Literal["AUTHENTIC", "REVIEW_REQUIRED", "SUSPECTED_MANIPULATION"] = "REVIEW_REQUIRED"
    confidence: float = Field(default=0.85, description="Uncalibrated confidence indicator (0.0-1.0)")
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    risk_score: float = Field(default=0.0, description="Overall aggregated risk score (0-100)")
    signals: dict[str, SignalResult] = Field(default_factory=dict)
    regions: list[FlaggedRegion] = Field(default_factory=list)
    explanations: list[str] = Field(default_factory=list)
    recommended_action: Literal["ACCEPT", "HUMAN_REVIEW", "REJECT"] = "HUMAN_REVIEW"
