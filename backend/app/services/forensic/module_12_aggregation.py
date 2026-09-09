from app.services.forensic.schemas import (
    AggregatedAnalysisResult,
    FlaggedRegion,
    SignalResult,
    SupportingRegion,
)


def aggregate_evidence(signals: dict[str, SignalResult]) -> AggregatedAnalysisResult:
    """MODULE 12 — Evidence Aggregation: Aggregates signals into structured JSON assessment.

    Note: Does NOT pretend confidence represents real-world probability unless calibrated using evaluation data.
    Confidence score is an uncalibrated composite evidence density score.
    """
    total_weighted_score = 0.0
    total_weight = 0.0

    # Weights for individual signal modules
    weights = {
        "file_analysis": 1.0,
        "ocr": 1.0,
        "typography": 1.2,
        "geometry": 1.0,
        "color": 1.1,
        "texture": 1.2,
        "compression": 1.5,
        "structure": 1.5,
        "portrait": 1.1,
        "machine_readable": 1.4,
        "deep_features": 1.0,
    }

    explanations: list[str] = []
    regions: list[FlaggedRegion] = []

    for name, sig in signals.items():
        w = weights.get(name, 1.0)
        if sig.status in {"failed", "warning"}:
            score_val = sig.score or 30.0
            total_weighted_score += score_val * w
            total_weight += w
            if sig.explanation:
                explanations.append(f"[{name.upper()}] {sig.explanation}")

            # Extract supporting region if present
            if sig.supporting_region:
                supp = sig.supporting_region
                if isinstance(supp, SupportingRegion):
                    regions.append(
                        FlaggedRegion(
                            region_name=supp.region_name or f"{name.title()} Region",
                            x=supp.x,
                            y=supp.y,
                            width=supp.width,
                            height=supp.height,
                            anomaly_type=f"{name}_anomaly",
                            severity="HIGH" if (sig.score or 0) >= 40 else "MEDIUM",
                            description=sig.explanation,
                            source_module=name,
                        )
                    )
                elif isinstance(supp, dict):
                    regions.append(
                        FlaggedRegion(
                            region_name=supp.get("region_name") or f"{name.title()} Region",
                            x=float(supp.get("x", 0.0)),
                            y=float(supp.get("y", 0.0)),
                            width=float(supp.get("width", 0.0)),
                            height=float(supp.get("height", 0.0)),
                            anomaly_type=f"{name}_anomaly",
                            severity="HIGH" if (sig.score or 0) >= 40 else "MEDIUM",
                            description=sig.explanation,
                            source_module=name,
                        )
                    )
        elif sig.status == "passed":
            total_weight += w

    aggregated_risk_score = round(total_weighted_score / total_weight, 2) if total_weight > 0 else 0.0
    aggregated_risk_score = min(100.0, max(0.0, aggregated_risk_score))

    # Determine risk level
    if aggregated_risk_score >= 60.0:
        risk_level = "HIGH"
        assessment = "SUSPECTED_MANIPULATION"
        recommended_action = "REJECT"
    elif aggregated_risk_score >= 25.0:
        risk_level = "MEDIUM"
        assessment = "REVIEW_REQUIRED"
        recommended_action = "HUMAN_REVIEW"
    elif aggregated_risk_score >= 10.0:
        risk_level = "LOW"
        assessment = "REVIEW_REQUIRED"
        recommended_action = "HUMAN_REVIEW"
    else:
        risk_level = "LOW"
        assessment = "AUTHENTIC"
        recommended_action = "ACCEPT"

    # Uncalibrated composite confidence indicator based on signal agreement density
    active_signals_count = sum(1 for s in signals.values() if s.status != "not_applicable")
    if active_signals_count > 0:
        uncalibrated_confidence = round(0.50 + (active_signals_count / 11.0) * 0.45, 2)
    else:
        uncalibrated_confidence = 0.50

    if not explanations:
        explanations.append("All active fine-grained forensic signal modules evaluated within acceptable baseline thresholds.")

    return AggregatedAnalysisResult(
        assessment=assessment,
        confidence=uncalibrated_confidence,
        risk_level=risk_level,
        risk_score=aggregated_risk_score,
        signals=signals,
        regions=regions,
        explanations=explanations,
        recommended_action=recommended_action,
    )
