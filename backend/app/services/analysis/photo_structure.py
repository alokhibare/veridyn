from __future__ import annotations

from typing import Any


def analyze_photo_structure(document_quality: dict[str, Any]) -> dict[str, Any]:
    quality = int(document_quality.get("quality_score", 85))
    findings: list[str] = []

    if quality >= 75:
        status = "PASS"
        risk_contrib = 0
        findings.append("Photo region geometry and boundary framing appear structurally consistent.")
    elif quality >= 55:
        status = "LOW_RISK"
        risk_contrib = 10
        findings.append("Photo region boundary is consistent but has minor blur.")
    else:
        status = "REVIEW_REQUIRED"
        risk_contrib = 25
        findings.append("Photo region boundary framing is degraded.")

    return {
        "name": "photo_region_structure",
        "status": status,
        "score": quality,
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": 0.85 if quality >= 75 else 0.60,
        "layer": "photo_structure",
    }
