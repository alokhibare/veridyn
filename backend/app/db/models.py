import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class ScreeningSession(Base):
    __tablename__ = "screening_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    document_type: Mapped[str | None] = mapped_column(String(32))
    document_hash: Mapped[str | None] = mapped_column(String(128))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_score: Mapped[float | None]
    risk_level: Mapped[str | None] = mapped_column(String(16))
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    officer_id: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    documents: Mapped[list["DocumentRecord"]] = relationship(back_populates="session")
    risk_assessment: Mapped["RiskAssessment | None"] = relationship(
        back_populates="session", uselist=False
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(back_populates="session")

    __table_args__ = (
        Index("ix_screening_sessions_created_at", "created_at"),
        Index("ix_screening_sessions_risk_level", "risk_level"),
        Index("ix_screening_sessions_status", "status"),
        Index("ix_screening_sessions_document_type", "document_type"),
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_users_role", "role"),
        Index("ix_users_is_active", "is_active"),
    )


class DocumentRecord(Base):
    __tablename__ = "document_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    screening_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("screening_sessions.id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    storage_reference: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[ScreeningSession] = relationship(back_populates="documents")
    extracted_fields: Mapped[list["ExtractedField"]] = relationship(back_populates="document")
    validation_results: Mapped[list["ValidationResult"]] = relationship(back_populates="document")
    tampering_analysis: Mapped["TamperingAnalysis | None"] = relationship(
        back_populates="document", uselist=False
    )
    face_verifications: Mapped[list["FaceVerification"]] = relationship(back_populates="document")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_records.id", ondelete="CASCADE"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    field_value: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float | None]

    document: Mapped[DocumentRecord] = relationship(back_populates="extracted_fields")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_records.id", ondelete="CASCADE"), nullable=False
    )
    check_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    document: Mapped[DocumentRecord] = relationship(back_populates="validation_results")


class TamperingAnalysis(Base):
    __tablename__ = "tampering_analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_records.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    assessment: Mapped[str] = mapped_column(String(32), nullable=False)
    indicators: Mapped[list | None] = mapped_column(JSON)
    evidence: Mapped[dict | None] = mapped_column(JSON)

    document: Mapped[DocumentRecord] = relationship(back_populates="tampering_analysis")


class FaceVerification(Base):
    __tablename__ = "face_verifications"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_records.id", ondelete="CASCADE"), nullable=False
    )
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    similarity: Mapped[float | None]
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    document: Mapped[DocumentRecord] = relationship(back_populates="face_verifications")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    screening_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("screening_sessions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    score: Mapped[float | None]
    reasons: Mapped[list | None] = mapped_column(JSON)

    session: Mapped[ScreeningSession] = relationship(back_populates="risk_assessment")


class DocumentReferenceProfile(Base):
    __tablename__ = "document_reference_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    profile_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="LOCKED")
    document_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    profile_summary: Mapped[dict | None] = mapped_column(JSON, default=dict)
    characteristics: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_by: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_action: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (
        Index("ix_reference_profiles_document_type", "document_type"),
        Index("ix_reference_profiles_status", "status"),
        Index("ix_reference_profiles_created_at", "created_at"),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    screening_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("screening_sessions.id", ondelete="SET NULL")
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    module_name: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str | None] = mapped_column(String(32))
    details: Mapped[str | None] = mapped_column(Text)
    record_hash: Mapped[str | None] = mapped_column(String(128))
    actor_id: Mapped[str | None] = mapped_column(String(128))
    actor_role: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[ScreeningSession | None] = relationship(back_populates="audit_events")


# =====================================================================
# DATASET & REFERENCE MANAGEMENT MODELS
# =====================================================================

class DatasetDocument(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sample: Mapped["DatasetSample | None"] = relationship(back_populates="document", uselist=False)

    __table_args__ = (
        Index("ix_documents_content_hash", "content_hash"),
        Index("ix_documents_created_at", "created_at"),
    )


class DatasetSample(Base):
    __tablename__ = "dataset_samples"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False, default="passport")
    label: Mapped[str] = mapped_column(String(32), nullable=False, default="Genuine")  # Genuine, Manipulated, Reference, Unknown
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="None")   # None, Low, Medium, High, Critical
    notes: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    document: Mapped[DatasetDocument] = relationship(back_populates="sample")
    manipulation_labels: Mapped[list["ManipulationLabel"]] = relationship(back_populates="sample", cascade="all, delete-orphan")
    regions: Mapped[list["DocumentRegion"]] = relationship(back_populates="sample", cascade="all, delete-orphan")
    analysis_runs: Mapped[list["AnalysisRun"]] = relationship(back_populates="sample", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_dataset_samples_document_type", "document_type"),
        Index("ix_dataset_samples_label", "label"),
        Index("ix_dataset_samples_severity", "severity"),
        Index("ix_dataset_samples_created_at", "created_at"),
    )


class ManipulationLabel(Base):
    __tablename__ = "manipulation_labels"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    dataset_sample_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dataset_samples.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # None, Text, Font, Position, Photograph, Logo, Color, Background, Texture, Compression, Copy/Paste, QR/Barcode, Multiple, Other
    description: Mapped[str | None] = mapped_column(Text)

    sample: Mapped[DatasetSample] = relationship(back_populates="manipulation_labels")


class DocumentRegion(Base):
    __tablename__ = "document_regions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    dataset_sample_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dataset_samples.id", ondelete="CASCADE"), nullable=False
    )
    region_name: Mapped[str] = mapped_column(String(128), nullable=False)
    x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    width: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    height: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[str | None] = mapped_column(Text)

    sample: Mapped[DatasetSample] = relationship(back_populates="regions")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    dataset_sample_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dataset_samples.id", ondelete="CASCADE"), nullable=False
    )
    run_type: Mapped[str] = mapped_column(String(64), nullable=False, default="INGESTION_ANALYSIS")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    risk_score: Mapped[float | None] = mapped_column(Float)
    risk_level: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sample: Mapped[DatasetSample] = relationship(back_populates="analysis_runs")
    results: Mapped[list["AnalysisResult"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    evidence_signals: Mapped[list["EvidenceSignal"]] = relationship(back_populates="run", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_analysis_runs_created_at", "created_at"),
    )


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    module_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    findings: Mapped[dict | None] = mapped_column(JSON)

    run: Mapped[AnalysisRun] = relationship(back_populates="results")


class EvidenceSignal(Base):
    __tablename__ = "evidence_signals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    signal_key: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON)

    run: Mapped[AnalysisRun] = relationship(back_populates="evidence_signals")


class DatasetAuditLog(Base):
    __tablename__ = "dataset_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_username: Mapped[str | None] = mapped_column(String(128))
    actor_role: Mapped[str | None] = mapped_column(String(32))
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_dataset_audit_logs_action", "action"),
        Index("ix_dataset_audit_logs_created_at", "created_at"),
    )


class DatasetEvaluationRun(Base):
    __tablename__ = "dataset_evaluation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_name: Mapped[str] = mapped_column(String(128), nullable=False, default="Evaluation Run")
    dataset_filter: Mapped[dict | None] = mapped_column(JSON)
    analyzer_versions: Mapped[str] = mapped_column(String(128), nullable=False, default="HexNova Forensic Pipeline v2.4")
    configuration: Mapped[dict | None] = mapped_column(JSON)

    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    genuine_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manipulated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    tp: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fp: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    accuracy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    precision: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    f1_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    metrics_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_dataset_evaluation_runs_created_at", "created_at"),
    )


# =====================================================================
# FINE-GRAINED IDENTITY DIFFERENTIATION & VERIFICATION MODELS
# =====================================================================

class IdentityRecord(Base):
    __tablename__ = "identity_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    
    # Personal Information
    full_name: Mapped[str] = mapped_column(String(256), nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(128))
    last_name: Mapped[str | None] = mapped_column(String(128))
    dob: Mapped[str | None] = mapped_column(String(32))  # YYYY-MM-DD
    gender: Mapped[str | None] = mapped_column(String(32))
    nationality: Mapped[str | None] = mapped_column(String(64))
    
    # Address
    address_line1: Mapped[str | None] = mapped_column(String(256))
    address_line2: Mapped[str | None] = mapped_column(String(256))
    city: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(128), default="India")
    postal_code: Mapped[str | None] = mapped_column(String(32))

    # Identifiers
    id_type: Mapped[str] = mapped_column(String(64), nullable=False, default="national_id") # passport, national_id, driving_licence, permit
    id_number_masked: Mapped[str] = mapped_column(String(128), nullable=False)
    id_number_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    issuing_authority: Mapped[str | None] = mapped_column(String(128))
    issue_date: Mapped[str | None] = mapped_column(String(32))
    expiry_date: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="VERIFIED")

    # Contact Info
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(64))
    alternate_contact: Mapped[str | None] = mapped_column(String(64))

    # Supporting Attributes & History
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="LOW")
    verification_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    verification_attempts: Mapped[list["VerificationAttempt"]] = relationship(back_populates="identity", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_identity_records_full_name", "full_name"),
        Index("ix_identity_records_id_number_hash", "id_number_hash"),
        Index("ix_identity_records_email", "email"),
        Index("ix_identity_records_phone", "phone"),
        Index("ix_identity_records_id_type", "id_type"),
        Index("ix_identity_records_verification_status", "verification_status"),
    )


class VerificationAttempt(Base):
    __tablename__ = "verification_attempts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("identity_records.id", ondelete="SET NULL"))

    # Submitted Parameters
    submitted_name: Mapped[str] = mapped_column(String(256), nullable=False)
    submitted_dob: Mapped[str | None] = mapped_column(String(32))
    submitted_id_type: Mapped[str | None] = mapped_column(String(64))
    submitted_id_number: Mapped[str | None] = mapped_column(String(128))
    submitted_phone: Mapped[str | None] = mapped_column(String(64))
    submitted_email: Mapped[str | None] = mapped_column(String(320))
    submitted_address: Mapped[str | None] = mapped_column(String(512))

    # Engine Outcomes
    decision: Mapped[str] = mapped_column(String(64), nullable=False) # VERIFIED, VERIFIED_WITH_REVIEW, NEEDS_ADDITIONAL_VERIFICATION, SUSPICIOUS, REJECTED
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0) # 0 to 100
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="LOW")
    reasons_json: Mapped[list | None] = mapped_column(JSON)
    warnings_json: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    identity: Mapped[IdentityRecord | None] = relationship(back_populates="verification_attempts")
    checks: Mapped[list["VerificationCheckRecord"]] = relationship(back_populates="attempt", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_verification_attempts_case_id", "case_id"),
        Index("ix_verification_attempts_decision", "decision"),
        Index("ix_verification_attempts_created_at", "created_at"),
    )


class VerificationCheckRecord(Base):
    __tablename__ = "verification_check_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    attempt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("verification_attempts.id", ondelete="CASCADE"), nullable=False)

    check_name: Mapped[str] = mapped_column(String(128), nullable=False)
    check_category: Mapped[str] = mapped_column(String(64), nullable=False) # input_validation, exact_matching, fuzzy_matching, duplicate_detection, ocr_consistency, biometric_verification, historical_consistency
    status: Mapped[str] = mapped_column(String(32), nullable=False) # PASSED, WARNING, FAILED, SKIPPED
    confidence: Mapped[float | None] = mapped_column(Float)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict | None] = mapped_column(JSON)

    attempt: Mapped[VerificationAttempt] = relationship(back_populates="checks")


# =====================================================================
# REFERENCE PHOTO DATABASE & SINGLE-FILE PRESENCE VERIFICATION MODELS
# =====================================================================

class PhotoDatabaseRecord(Base):
    __tablename__ = "photo_database_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(256), nullable=False)
    reference_code: Mapped[str | None] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="Identity Card")
    notes: Mapped[str | None] = mapped_column(Text)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    dhash_hex: Mapped[str | None] = mapped_column(String(128))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_photo_database_records_content_hash", "content_hash"),
        Index("ix_photo_database_records_created_at", "created_at"),
    )


class PhotoCheckLog(Base):
    __tablename__ = "photo_check_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    uploaded_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    uploaded_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    present_in_database: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    match_type: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_FOUND")
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    matched_photo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("photo_database_records.id", ondelete="SET NULL")
    )
    matched_label: Mapped[str | None] = mapped_column(String(256))
    details_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_photo_check_logs_created_at", "created_at"),
    )