from app.services.ocr.service import extract_fields
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_ocr(data: bytes, document_type: str = "passport") -> SignalResult:
    """MODULE 2 — OCR: Extract text, confidence, bounding boxes, line structure."""
    try:
        ocr_result = extract_fields(document_type, data)
        if not ocr_result:
            return SignalResult(
                status="warning",
                score=30.0,
                explanation="OCR extraction returned empty output.",
                method="Tesseract OCR & Structural Line Extraction",
                details={"mode": "ocr_unavailable"},
            )

        fields_dict = {f.name: f.value for f in ocr_result.fields}
        missing_fields = [f.name for f in ocr_result.fields if f.status == "unknown-unavailable"]
        confidence = ocr_result.confidence or 70.0

        score = 0.0
        findings = []
        if confidence < 50:
            score += 30.0
            findings.append(f"Low overall OCR confidence ({confidence}%).")

        if len(missing_fields) > 2:
            score += 25.0
            findings.append(f"Multiple mandatory document fields missing: {', '.join(missing_fields[:3])}.")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"Extracted {len(ocr_result.fields)} document text fields with {confidence}% confidence. "
            + ("; ".join(findings) if findings else "OCR line structure and field confidence are acceptable.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="Tesseract OCR & Structural Line Extraction",
            supporting_region=None,
            details={
                "ocr_confidence": confidence,
                "extracted_fields": fields_dict,
                "missing_fields": missing_fields,
                "raw_message": ocr_result.message,
                "mode": ocr_result.mode,
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=25.0,
            explanation=f"OCR analysis encountered an exception: {exc}",
            method="Tesseract OCR & Structural Line Extraction",
            details={},
        )
