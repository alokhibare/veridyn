import re
import hashlib
from difflib import SequenceMatcher
from dataclasses import dataclass, field
from typing import Literal
from sqlalchemy.orm import Session
from app.db.models import IdentityRecord


def normalize_string(text: str | None) -> str:
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"\b(mr|mrs|ms|dr|prof|sir|shri|smt)\b\.?", "", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def hash_identifier(id_number: str | None) -> str:
    if not id_number:
        return ""
    clean = re.sub(r"[^a-zA-Z0-9]", "", id_number).upper()
    return hashlib.sha256(clean.encode()).hexdigest()


def mask_identifier(id_number: str | None) -> str:
    if not id_number or len(id_number) < 4:
        return "XXXX-XXXX"
    clean = id_number.strip()
    visible = clean[-4:]
    return f"XXXX-XXXX-{visible}"


def calculate_name_similarity(name1: str, name2: str) -> float:
    norm1 = normalize_string(name1)
    norm2 = normalize_string(name2)
    if not norm1 or not norm2:
        return 0.0
    if norm1 == norm2:
        return 1.0
    
    # Direct ratio
    seq_ratio = SequenceMatcher(None, norm1, norm2).ratio()
    
    # Token set ratio
    tokens1 = sorted(norm1.split())
    tokens2 = sorted(norm2.split())
    token_ratio = SequenceMatcher(None, " ".join(tokens1), " ".join(tokens2)).ratio()
    
    return max(seq_ratio, token_ratio)


def calculate_address_similarity(addr1: str | None, addr2: str | None) -> float:
    norm1 = normalize_string(addr1)
    norm2 = normalize_string(addr2)
    if not norm1 or not norm2:
        return 0.5  # Neutral default when missing
    return SequenceMatcher(None, norm1, norm2).ratio()


@dataclass
class VerificationCheckResult:
    check_name: str
    check_category: str
    status: Literal["PASSED", "WARNING", "FAILED", "SKIPPED"]
    confidence: float
    message: str
    details: dict = field(default_factory=dict)


@dataclass
class VerificationEngineOutcome:
    decision: Literal["VERIFIED", "VERIFIED_WITH_REVIEW", "NEEDS_ADDITIONAL_VERIFICATION", "SUSPICIOUS", "REJECTED"]
    confidence_score: float  # 0.0 to 100.0
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    reasons: list[str]
    warnings: list[str]
    matched_identity: IdentityRecord | None
    checks: list[VerificationCheckResult]


def evaluate_identity_verification(
    db: Session,
    submitted_name: str,
    submitted_dob: str | None = None,
    submitted_id_type: str | None = None,
    submitted_id_number: str | None = None,
    submitted_phone: str | None = None,
    submitted_email: str | None = None,
    submitted_address: str | None = None,
) -> VerificationEngineOutcome:
    checks: list[VerificationCheckResult] = []
    reasons: list[str] = []
    warnings: list[str] = []

    # Step 1: Input Validation Check
    if not submitted_name or len(submitted_name.strip()) < 2:
        checks.append(VerificationCheckResult(
            check_name="Input Validation",
            check_category="input_validation",
            status="FAILED",
            confidence=0.0,
            message="Full name is invalid or missing.",
        ))
        return VerificationEngineOutcome(
            decision="REJECTED",
            confidence_score=0.0,
            risk_level="CRITICAL",
            reasons=["Required identity field 'full_name' is missing or invalid."],
            warnings=["Input validation failed."],
            matched_identity=None,
            checks=checks,
        )

    checks.append(VerificationCheckResult(
        check_name="Input Validation",
        check_category="input_validation",
        status="PASSED",
        confidence=1.0,
        message="Required identity fields validated successfully.",
    ))

    # Step 2: Database Candidate Search
    submitted_hash = hash_identifier(submitted_id_number)
    candidates: list[IdentityRecord] = []

    if submitted_hash:
        candidates = db.query(IdentityRecord).filter(IdentityRecord.id_number_hash == submitted_hash).all()

    if not candidates and submitted_email:
        candidates = db.query(IdentityRecord).filter(IdentityRecord.email == submitted_email.lower().strip()).all()

    if not candidates and submitted_phone:
        candidates = db.query(IdentityRecord).filter(IdentityRecord.phone == submitted_phone.strip()).all()

    if not candidates:
        # Fallback candidate search by normalized name prefix
        all_records = db.query(IdentityRecord).limit(200).all()
        norm_sub = normalize_string(submitted_name)
        candidates = [rec for rec in all_records if calculate_name_similarity(norm_sub, rec.full_name) > 0.6]

    if not candidates:
        checks.append(VerificationCheckResult(
            check_name="Database Record Lookup",
            check_category="exact_matching",
            status="WARNING",
            confidence=0.5,
            message="No matching prior identity record found in authoritative database.",
        ))
        return VerificationEngineOutcome(
            decision="NEEDS_ADDITIONAL_VERIFICATION",
            confidence_score=55.0,
            risk_level="MEDIUM",
            reasons=["No matching prior identity record located in system repository."],
            warnings=["New identity submission requires initial record creation and document validation."],
            matched_identity=None,
            checks=checks,
        )

    # Step 3: Match Evaluation against Best Candidate
    best_candidate: IdentityRecord | None = None
    best_score = -1.0

    for cand in candidates:
        name_sim = calculate_name_similarity(submitted_name, cand.full_name)
        score = name_sim
        if submitted_hash and cand.id_number_hash == submitted_hash:
            score += 0.5
        if score > best_score:
            best_score = score
            best_candidate = cand

    cand = best_candidate
    assert cand is not None

    # Exact Identifier Token Check
    id_match = bool(submitted_hash and cand.id_number_hash == submitted_hash)
    if id_match:
        checks.append(VerificationCheckResult(
            check_name="Identifier Token Verification",
            check_category="exact_matching",
            status="PASSED",
            confidence=1.0,
            message=f"Identifier token ({cand.id_type.upper()}: {cand.id_number_masked}) matched database record exactly.",
        ))
    elif submitted_id_number:
        checks.append(VerificationCheckResult(
            check_name="Identifier Token Verification",
            check_category="exact_matching",
            status="FAILED",
            confidence=0.0,
            message="Submitted identifier number does not match stored token.",
        ))
        warnings.append("Identifier number mismatch detected.")
    else:
        checks.append(VerificationCheckResult(
            check_name="Identifier Token Verification",
            check_category="exact_matching",
            status="SKIPPED",
            confidence=0.5,
            message="No identifier number was provided for token comparison.",
        ))

    # Fuzzy Name Match
    name_sim = calculate_name_similarity(submitted_name, cand.full_name)
    if name_sim >= 0.95:
        name_status = "PASSED"
        name_msg = f"Full name matched stored record '{cand.full_name}' exactly ({int(name_sim*100)}%)."
    elif name_sim >= 0.75:
        name_status = "WARNING"
        name_msg = f"Full name shows minor variance from stored '{cand.full_name}' ({int(name_sim*100)}% match)."
        warnings.append(f"Minor name variation detected: '{submitted_name}' vs '{cand.full_name}'.")
    else:
        name_status = "FAILED"
        name_msg = f"Full name mismatch: '{submitted_name}' vs stored '{cand.full_name}' ({int(name_sim*100)}% match)."
        reasons.append("Significant name mismatch with candidate identity record.")

    checks.append(VerificationCheckResult(
        check_name="Fuzzy Name Comparison",
        check_category="fuzzy_matching",
        status=name_status,
        confidence=round(name_sim, 2),
        message=name_msg,
    ))

    # Date of Birth Comparison
    if submitted_dob and cand.dob:
        if submitted_dob.strip() == cand.dob.strip():
            dob_status = "PASSED"
            dob_msg = f"Date of birth ({submitted_dob}) matched stored record exactly."
            dob_conf = 1.0
        else:
            dob_status = "FAILED"
            dob_msg = f"Date of birth mismatch: submitted '{submitted_dob}' vs stored '{cand.dob}'."
            dob_conf = 0.0
            reasons.append(f"Date of birth mismatch ({submitted_dob} vs {cand.dob}).")
        checks.append(VerificationCheckResult(
            check_name="Date of Birth Consistency",
            check_category="exact_matching",
            status=dob_status,
            confidence=dob_conf,
            message=dob_msg,
        ))
    else:
        checks.append(VerificationCheckResult(
            check_name="Date of Birth Consistency",
            check_category="exact_matching",
            status="SKIPPED",
            confidence=0.5,
            message="Date of birth not available for comparison.",
        ))

    # Address Similarity Check
    if submitted_address and (cand.address_line1 or cand.city):
        combined_stored = f"{cand.address_line1 or ''} {cand.city or ''} {cand.state or ''} {cand.postal_code or ''}".strip()
        addr_sim = calculate_address_similarity(submitted_address, combined_stored)
        if addr_sim >= 0.70:
            addr_status = "PASSED"
            addr_msg = f"Address similarity verified ({int(addr_sim*100)}% match)."
        else:
            addr_status = "WARNING"
            addr_msg = f"Address variation detected ({int(addr_sim*100)}% match)."
            warnings.append("Address variation from registered record.")
        checks.append(VerificationCheckResult(
            check_name="Address Consistency",
            check_category="fuzzy_matching",
            status=addr_status,
            confidence=round(addr_sim, 2),
            message=addr_msg,
        ))

    # Duplicate & Anomaly Check
    if submitted_hash:
        duplicate_conflicts = db.query(IdentityRecord).filter(
            IdentityRecord.id_number_hash == submitted_hash,
            IdentityRecord.id != cand.id
        ).all()
        if duplicate_conflicts:
            checks.append(VerificationCheckResult(
                check_name="Duplicate Identifier Anomaly",
                check_category="duplicate_detection",
                status="FAILED",
                confidence=0.0,
                message=f"CRITICAL: Identifier token is linked to {len(duplicate_conflicts) + 1} conflicting identity records!",
            ))
            reasons.append("Duplicate identifier token anomaly detected across multiple identities.")

    # Step 4: Aggregate Confidence & Decision
    # Weights: ID match (35%), Name sim (35%), DOB match (15%), Address (15%)
    id_factor = 1.0 if id_match else (0.3 if submitted_id_number else 0.5)
    dob_factor = 1.0 if (submitted_dob and cand.dob and submitted_dob.strip() == cand.dob.strip()) else (0.2 if submitted_dob and cand.dob else 0.5)
    
    total_score = (id_factor * 35.0) + (name_sim * 35.0) + (dob_factor * 15.0) + 15.0
    total_score = round(min(100.0, max(0.0, total_score)), 1)

    if total_score >= 85.0 and not reasons:
        decision = "VERIFIED"
        risk_level = "LOW"
    elif total_score >= 70.0 and len(reasons) <= 1:
        decision = "VERIFIED_WITH_REVIEW"
        risk_level = "LOW"
    elif total_score >= 50.0:
        decision = "NEEDS_ADDITIONAL_VERIFICATION"
        risk_level = "MEDIUM"
    elif total_score >= 30.0:
        decision = "SUSPICIOUS"
        risk_level = "HIGH"
    else:
        decision = "REJECTED"
        risk_level = "CRITICAL"

    return VerificationEngineOutcome(
        decision=decision,
        confidence_score=total_score,
        risk_level=risk_level,
        reasons=reasons,
        warnings=warnings,
        matched_identity=cand,
        checks=checks,
    )
