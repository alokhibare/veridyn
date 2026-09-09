from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import IdentityRecord, VerificationAttempt, VerificationCheckRecord
from app.services.auth import UserRecord, require_officer, require_admin
from app.services.verification_engine import (
    evaluate_identity_verification,
    hash_identifier,
    mask_identifier,
)
from app.services.audit import audit_repository

router = APIRouter(prefix="/identities", tags=["identities"])


# --- Schemas ---

class IdentityCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=256)
    dob: str | None = None
    gender: str | None = None
    nationality: str | None = "Indian"
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = "India"
    postal_code: str | None = None
    id_type: Literal["passport", "national_id", "driving_licence", "permit"] = "national_id"
    id_number: str = Field(min_length=4, max_length=128)
    issuing_authority: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    email: str | None = None
    phone: str | None = None
    alternate_contact: str | None = None
    notes: str | None = None


class IdentityResponse(BaseModel):
    id: UUID
    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    dob: str | None = None
    gender: str | None = None
    nationality: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    id_type: str
    id_number_masked: str
    issuing_authority: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    verification_status: str
    email: str | None = None
    phone: str | None = None
    risk_score: float
    risk_level: str
    verification_count: int
    created_at: datetime


class IdentityListResponse(BaseModel):
    items: list[IdentityResponse]
    total: int
    page: int
    page_size: int


class VerifyIdentityRequest(BaseModel):
    full_name: str
    dob: str | None = None
    id_type: str | None = None
    id_number: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None


class VerificationCheckResponse(BaseModel):
    check_name: str
    check_category: str
    status: str
    confidence: float | None
    message: str


class VerificationResultResponse(BaseModel):
    case_id: str
    decision: str
    confidence_score: float
    risk_level: str
    reasons: list[str]
    warnings: list[str]
    matched_identity: IdentityResponse | None = None
    checks: list[VerificationCheckResponse]


# --- Endpoints ---

@router.get("", response_model=IdentityListResponse)
async def list_identities(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query()] = None,
    id_type: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_officer),
) -> IdentityListResponse:
    query = db.query(IdentityRecord)

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            (IdentityRecord.full_name.ilike(s)) |
            (IdentityRecord.email.ilike(s)) |
            (IdentityRecord.phone.ilike(s)) |
            (IdentityRecord.city.ilike(s))
        )

    if id_type:
        query = query.filter(IdentityRecord.id_type == id_type)

    if status_filter:
        query = query.filter(IdentityRecord.verification_status == status_filter)

    total = query.count()
    records = query.order_by(IdentityRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return IdentityListResponse(
        items=[IdentityResponse(**r.__dict__) for r in records],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=IdentityResponse, status_code=201)
async def create_identity(
    request: IdentityCreateRequest,
    db: Session = Depends(get_db),
    user: UserRecord = Depends(require_admin),
) -> IdentityResponse:
    id_hash = hash_identifier(request.id_number)
    
    # Check duplicate identifier
    existing = db.query(IdentityRecord).filter(IdentityRecord.id_number_hash == id_hash).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An identity record with identifier token '{existing.id_number_masked}' already exists in system database.",
        )

    names = request.full_name.strip().split(" ", 1)
    first_n = names[0]
    last_n = names[1] if len(names) > 1 else ""

    record = IdentityRecord(
        full_name=request.full_name.strip(),
        first_name=first_n,
        last_name=last_n,
        dob=request.dob,
        gender=request.gender,
        nationality=request.nationality,
        address_line1=request.address_line1,
        address_line2=request.address_line2,
        city=request.city,
        state=request.state,
        country=request.country,
        postal_code=request.postal_code,
        id_type=request.id_type,
        id_number_masked=mask_identifier(request.id_number),
        id_number_hash=id_hash,
        issuing_authority=request.issuing_authority,
        issue_date=request.issue_date,
        expiry_date=request.expiry_date,
        verification_status="VERIFIED",
        email=request.email.lower().strip() if request.email else None,
        phone=request.phone.strip() if request.phone else None,
        alternate_contact=request.alternate_contact,
        notes=request.notes,
        risk_score=0.0,
        risk_level="LOW",
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    audit_repository.record_event(
        str(record.id),
        "IDENTITY_CREATED",
        "identity_management",
        "SUCCESS",
        f"Created identity record for {record.full_name} ({record.id_type}: {record.id_number_masked})",
        actor_id=user.user_id,
        actor_role=user.role,
    )

    return IdentityResponse(**record.__dict__)


@router.get("/{identity_id}", response_model=IdentityResponse)
async def get_identity(
    identity_id: UUID,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_officer),
) -> IdentityResponse:
    record = db.query(IdentityRecord).filter(IdentityRecord.id == identity_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Identity record not found.")
    return IdentityResponse(**record.__dict__)


@router.delete("/{identity_id}", status_code=204)
async def delete_identity(
    identity_id: UUID,
    db: Session = Depends(get_db),
    user: UserRecord = Depends(require_admin),
) -> None:
    record = db.query(IdentityRecord).filter(IdentityRecord.id == identity_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Identity record not found.")

    db.delete(record)
    db.commit()

    audit_repository.record_event(
        str(identity_id),
        "IDENTITY_DELETED",
        "identity_management",
        "SUCCESS",
        f"Deleted identity record: {record.full_name}",
        actor_id=user.user_id,
        actor_role=user.role,
    )


@router.post("/verify", response_model=VerificationResultResponse)
async def verify_identity(
    request: VerifyIdentityRequest,
    db: Session = Depends(get_db),
    user: UserRecord = Depends(require_officer),
) -> VerificationResultResponse:
    case_id = f"VERIFY-{datetime.utcnow().year}-{uuid4().hex[:10].upper()}"

    outcome = evaluate_identity_verification(
        db=db,
        submitted_name=request.full_name,
        submitted_dob=request.dob,
        submitted_id_type=request.id_type,
        submitted_id_number=request.id_number,
        submitted_phone=request.phone,
        submitted_email=request.email,
        submitted_address=request.address,
    )

    attempt = VerificationAttempt(
        case_id=case_id,
        identity_id=outcome.matched_identity.id if outcome.matched_identity else None,
        submitted_name=request.full_name,
        submitted_dob=request.dob,
        submitted_id_type=request.id_type,
        submitted_id_number=mask_identifier(request.id_number) if request.id_number else None,
        submitted_phone=request.phone,
        submitted_email=request.email,
        submitted_address=request.address,
        decision=outcome.decision,
        confidence_score=outcome.confidence_score,
        risk_level=outcome.risk_level,
        reasons_json=outcome.reasons,
        warnings_json=outcome.warnings,
    )
    db.add(attempt)
    db.commit()

    for chk in outcome.checks:
        rec = VerificationCheckRecord(
            attempt_id=attempt.id,
            check_name=chk.check_name,
            check_category=chk.check_category,
            status=chk.status,
            confidence=chk.confidence,
            message=chk.message,
            details_json=chk.details,
        )
        db.add(rec)
    db.commit()

    audit_repository.start_case(case_id, request.id_type or "identity", user.user_id, user.role)
    audit_repository.record_event(
        case_id,
        "IDENTITY_VERIFICATION_COMPLETED",
        "verification_engine",
        outcome.decision,
        f"Verified identity: '{request.full_name}'. Decision: {outcome.decision} (Confidence: {outcome.confidence_score}%, Risk: {outcome.risk_level})",
        actor_id=user.user_id,
        actor_role=user.role,
    )
    audit_repository.complete_case(case_id, int(100 - outcome.confidence_score), outcome.risk_level)

    matched_resp = IdentityResponse(**outcome.matched_identity.__dict__) if outcome.matched_identity else None

    return VerificationResultResponse(
        case_id=case_id,
        decision=outcome.decision,
        confidence_score=outcome.confidence_score,
        risk_level=outcome.risk_level,
        reasons=outcome.reasons,
        warnings=outcome.warnings,
        matched_identity=matched_resp,
        checks=[VerificationCheckResponse(
            check_name=c.check_name,
            check_category=c.check_category,
            status=c.status,
            confidence=c.confidence,
            message=c.message,
        ) for c in outcome.checks],
    )


@router.post("/seed-scenarios")
async def seed_synthetic_scenarios(
    db: Session = Depends(get_db),
    user: UserRecord = Depends(require_admin),
) -> dict[str, str | int]:
    synthetic_identities = [
        {
            "full_name": "Aarav Sharma",
            "dob": "1992-05-14",
            "gender": "Male",
            "id_type": "passport",
            "id_number": "A1234567",
            "email": "aarav.sharma@example.com",
            "phone": "+91 98765 43210",
            "city": "New Delhi",
            "state": "Delhi",
            "country": "India",
        },
        {
            "full_name": "Priya Patel",
            "dob": "1995-11-20",
            "gender": "Female",
            "id_type": "national_id",
            "id_number": "987654321098",
            "email": "priya.patel@example.com",
            "phone": "+91 98123 45678",
            "city": "Ahmedabad",
            "state": "Gujarat",
            "country": "India",
        },
        {
            "full_name": "Vikram Singh",
            "dob": "1988-03-09",
            "gender": "Male",
            "id_type": "driving_licence",
            "id_number": "DL1420110012345",
            "email": "vikram.singh@example.com",
            "phone": "+91 99887 76655",
            "city": "Chandigarh",
            "state": "Punjab",
            "country": "India",
        },
    ]

    added = 0
    for data in synthetic_identities:
        h = hash_identifier(data["id_number"])
        if not db.query(IdentityRecord).filter(IdentityRecord.id_number_hash == h).first():
            rec = IdentityRecord(
                full_name=data["full_name"],
                dob=data["dob"],
                gender=data["gender"],
                id_type=data["id_type"],
                id_number_masked=mask_identifier(data["id_number"]),
                id_number_hash=h,
                email=data["email"],
                phone=data["phone"],
                city=data["city"],
                state=data["state"],
                country=data["country"],
                verification_status="VERIFIED",
            )
            db.add(rec)
            added += 1
    db.commit()

    return {"message": f"Successfully seeded {added} synthetic identity records.", "added_count": added}
