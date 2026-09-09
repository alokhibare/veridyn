import datetime
from app.schemas.screening import FaceResult, MetadataResult, OcrResult, RiskResult, TamperResult, ValidationCheck


def assess_risk(
    validation: list[ValidationCheck],
    tampering: TamperResult,
    face: FaceResult,
    ocr: OcrResult | None = None,
    metadata: MetadataResult | None = None,
    deep_learning_analysis: dict | None = None,
    document_quality: dict | None = None,
    ocr_analysis: dict | None = None,
    structure_analysis: dict | None = None,
    alignment_analysis: dict | None = None,
    typography_analysis: dict | None = None,
    photo_region_analysis: dict | None = None,
    visual_pattern_analysis: dict | None = None,
    reference_profile_analysis: dict | None = None,
) -> RiskResult:
    score = 0
    reasons: list[str] = []

    # 1. Document Quality Signals
    if document_quality:
        q_status = document_quality.get("status", "")
        q_score = float(document_quality.get("quality_score", 100))
        if q_status == "POOR" or q_score < 50:
            score += 25
            reasons.append(f"Poor document image quality / severe blur detected (Score: {int(q_score)}/100)")
        elif q_status == "ACCEPTABLE" or q_score < 75:
            score += 10
            reasons.append("Acceptable but degraded document image quality")

    # 2. OCR Confidence & Field Extraction Signals
    if ocr:
        if ocr.confidence is not None:
            if ocr.confidence < 45:
                score += 30
                reasons.append(f"Low OCR text extraction confidence ({int(ocr.confidence)}%)")
            elif ocr.confidence < 70:
                score += 15
                reasons.append(f"Moderate OCR text extraction confidence ({int(ocr.confidence)}%)")

        missing_fields = [f.name for f in ocr.fields if f.status in ("unknown-unavailable", "missing")]
        if missing_fields:
            score += min(len(missing_fields) * 8, 25)
            reasons.append(f"Unreadable or missing document fields: {', '.join(missing_fields[:3])}")

        # Check for document expiration date if present
        for field_item in ocr.fields:
            if "expiry" in field_item.name.lower() and field_item.value:
                try:
                    # Parse standard YYYY-MM-DD or DD/MM/YYYY
                    exp_val = field_item.value.strip()
                    exp_date = None
                    if "-" in exp_val:
                        parts = exp_val.split("-")
                        if len(parts) == 3:
                            exp_date = datetime.date(int(parts[0]), int(parts[1]), int(parts[2]))
                    elif "/" in exp_val:
                        parts = exp_val.split("/")
                        if len(parts) == 3:
                            exp_date = datetime.date(int(parts[2]), int(parts[1]), int(parts[0]))
                    if exp_date and exp_date < datetime.date.today():
                        score += 35
                        reasons.append(f"Document expiration date has passed ({exp_val})")
                except Exception:
                    pass

    # 3. Document Validation & Checksum Signals
    failed_validations = [check for check in validation if check.status == "failed"]
    if failed_validations:
        score += min(len(failed_validations) * 20, 50)
        reasons.append(f"Document format validation failures: {', '.join([c.name for c in failed_validations[:2]])}")

    # 4. Tampering & Pixel Residual Signals
    if tampering.assessment == "suspicious":
        t_score = int(tampering.risk_score or 35)
        score += max(t_score, 30)
        reasons.append("Error Level Analysis (ELA) JPEG compression residual tampering detected")
    elif tampering.assessment == "unknown-unavailable":
        score += 10
        reasons.append("Tampering compression analysis unavailable")

    # 5. Micro-Typography & Baseline Signals
    if typography_analysis:
        ty_risk = int(typography_analysis.get("risk_contribution", 0) or 0)
        if ty_risk > 15:
            score += ty_risk
            reasons.append("Morphological font stroke width variance & baseline drift anomaly")

    # 6. Alignment & Geometry Signals
    if alignment_analysis:
        al_risk = int(alignment_analysis.get("risk_contribution", 0) or 0)
        if al_risk > 15:
            score += al_risk
            reasons.append("Bounding box geometry and margin alignment distortion")

    # 7. Photo Region & Biometric Integration Signals
    if photo_region_analysis:
        ph_risk = int(photo_region_analysis.get("risk_contribution", 0) or 0)
        if ph_risk > 15:
            score += ph_risk
            reasons.append("Portrait photo region boundary discontinuity detected")

    # 8. Reference Specimen Similarity Signals
    if reference_profile_analysis:
        ref_risk = int(reference_profile_analysis.get("risk_contribution", 0) or 0)
        if ref_risk > 15:
            score += ref_risk
            reasons.append("Structural similarity (SSIM) deviation from baseline template specimen")

    # 9. Deep Learning Feature Manifold Signals
    if deep_learning_analysis and deep_learning_analysis.get("status") == "completed":
        deep_risk = int(deep_learning_analysis.get("risk_contribution", 0) or 0)
        if deep_risk >= 30:
            score += deep_risk
            reasons.append("PyTorch ResNet deep feature embedding manifold anomaly")
        elif deep_risk > 0:
            score += deep_risk
            reasons.append("Visual neural feature vector differs from enrolled reference profile")

    # 10. EXIF / PDF Metadata Software Signals
    if metadata and "Editing software metadata present; review required" in metadata.findings:
        score += 15
        reasons.append("Digital manipulation software signature present in EXIF/PDF metadata")

    if not reasons:
        reasons.append("All multi-signal forensic checks passed with clean baseline scores")

    final_score = min(max(score, 0), 100)
    level = "high" if final_score >= 60 else "medium" if final_score >= 25 else "low"

    return RiskResult(level=level, score=final_score, reasons=reasons)