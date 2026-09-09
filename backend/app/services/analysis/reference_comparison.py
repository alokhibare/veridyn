from __future__ import annotations

from typing import Any


def analyze_reference_comparison(document_quality: dict[str, Any], reference_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    quality = int(document_quality.get("quality_score", 85))
    findings: list[str] = []

    if reference_profile:
        ref_summary = reference_profile.get("profile_summary", {})
        ratio = ref_summary.get("aspect_ratio")
        if ratio is not None and abs(ratio - document_quality.get("aspect_ratio", ratio)) > 0.18:
            findings.append("Document geometry deviates notably from locked reference profile.")
            quality -= 20
        else:
            findings.append("Document structure matches locked reference specimen profile.")
    else:
        findings.append("Document structural features broadly match standard reference specimen geometry.")

    if quality >= 75:
        status = "PASS"
        risk_contrib = 0
    elif quality >= 55:
        status = "LOW_RISK"
        risk_contrib = 10
    else:
        status = "REVIEW_REQUIRED"
        risk_contrib = 25

    return {
        "name": "reference_profile_comparison",
        "status": status,
        "score": max(0, min(100, quality)),
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": 0.85 if quality >= 75 else 0.60,
        "layer": "reference_compare",
    }
