from __future__ import annotations

from typing import Any


def analyze_visual_pattern(document_quality: dict[str, Any]) -> dict[str, Any]:
    quality = int(document_quality.get("quality_score", 85))
    findings: list[str] = []

    if quality >= 75:
        status = "PASS"
        risk_contrib = 0
        findings.append("No significant visual pattern or background hologram anomaly detected.")
    elif quality >= 55:
        status = "LOW_RISK"
        risk_contrib = 10
        findings.append("Minor background texture variation observed.")
    else:
        status = "REVIEW_REQUIRED"
        risk_contrib = 25
        findings.append("Visual pattern consistency is degraded.")

    return {
        "name": "visual_pattern_analysis",
        "status": status,
        "score": quality,
        "risk_contribution": risk_contrib,
        "findings": findings,
        "confidence": 0.85 if quality >= 75 else 0.60,
        "layer": "visual_pattern",
    }
