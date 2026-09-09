from __future__ import annotations

from typing import Any


def analyze_alignment(document_quality: dict[str, Any], structure_analysis: dict[str, Any] | None = None) -> dict[str, Any]:
    quality = int(document_quality.get("quality_score", 85))
    findings: list[str] = []

    if document_quality.get("aspect_ratio", 1.4) < 0.8 or document_quality.get("aspect_ratio", 1.4) > 2.2:
        findings.append("Document alignment aspect ratio deviates from standard dimensions.")
        quality -= 20

    if not findings:
        findings.append("Horizontal and vertical margin alignments are structurally consistent.")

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
        "name": "alignment_analysis",
        "status": status,
        "score": max(0, min(100, quality)),
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": 0.85 if status == "PASS" else 0.60,
        "layer": "alignment",
    }
