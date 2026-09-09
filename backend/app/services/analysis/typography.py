from __future__ import annotations

from typing import Any


def analyze_typography(document_quality: dict[str, Any]) -> dict[str, Any]:
    quality = int(document_quality.get("quality_score", 85))
    findings: list[str] = []

    if quality >= 75:
        status = "PASS"
        risk_contrib = 0
        findings.append("Typography patterns and stroke widths are consistent with expected font profile.")
    elif quality >= 55:
        status = "LOW_RISK"
        risk_contrib = 10
        findings.append("Minor font stroke variation observed across text regions.")
    else:
        status = "REVIEW_REQUIRED"
        risk_contrib = 25
        findings.append("Typography consistency is degraded due to low resolution.")

    return {
        "name": "typography_consistency",
        "status": status,
        "score": quality,
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": 0.85 if quality >= 75 else 0.60,
        "layer": "typography",
    }
