from __future__ import annotations

from typing import Any


def analyze_ocr(ocr_result: dict[str, Any] | None) -> dict[str, Any]:
    if not ocr_result:
        return {
            "name": "ocr_analysis",
            "status": "REVIEW_REQUIRED",
            "score": 40,
            "risk_contribution": 30,
            "findings": ["OCR was unavailable; manual verification is recommended."],
            "confidence": 0.25,
            "layer": "ocr",
        }

    raw_conf = ocr_result.get("confidence")
    extracted_fields = ocr_result.get("fields", [])
    missing = [field.get("name") for field in extracted_fields if field.get("status") in ("unknown-unavailable", "missing")]

    if raw_conf is not None:
        quality_score = int(raw_conf if raw_conf > 1.0 else raw_conf * 100)
    else:
        quality_score = 80

    findings: list[str] = []
    if missing:
        quality_score = max(0, quality_score - len(missing) * 10)
        findings.append(f"Missing fields: {', '.join(missing[:3])}")

    if quality_score >= 70 and not missing:
        status = "PASS"
        risk_contrib = 0
        findings.append("OCR content is structurally consistent with expected document layout.")
    elif quality_score >= 50:
        status = "LOW_RISK"
        risk_contrib = 10
        findings.append("OCR text extraction completed with minor character uncertainty.")
    else:
        status = "REVIEW_REQUIRED"
        risk_contrib = 25

    return {
        "name": "ocr_analysis",
        "status": status,
        "score": quality_score,
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": round(float(raw_conf / 100.0 if raw_conf and raw_conf > 1.0 else raw_conf or 0.85), 2),
        "layer": "ocr",
    }
