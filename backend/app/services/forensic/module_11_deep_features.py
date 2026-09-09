import os
from app.core.config import get_settings
from app.services.deep_learning.service import analyze_deep_learning_document
from app.services.forensic.schemas import SignalResult


def analyze_deep_features(data: bytes, document_type: str = "passport") -> SignalResult:
    """MODULE 11 — Deep-Learning Features: Configurable PyTorch feature extractor & anomaly scoring.

    Environment variables:
      - DEEP_LEARNING_ENABLED
      - DEEP_MODEL_NAME
      - DEEP_DEVICE

    Note: Additional signal only. Does NOT serve as single decision maker.
    """
    settings = get_settings()
    dl_settings = settings.deep_learning_settings

    enabled = os.getenv("DEEP_LEARNING_ENABLED", str(dl_settings["enabled"])).lower() in {"1", "true", "yes", "on"}
    model_name = os.getenv("DEEP_MODEL_NAME") or str(dl_settings["model_name"])
    device = os.getenv("DEEP_DEVICE") or str(dl_settings["device"])

    if not enabled:
        return SignalResult(
            status="not_applicable",
            score=0.0,
            explanation="Deep learning feature extraction module is disabled via DEEP_LEARNING_ENABLED configuration.",
            method="PyTorch ResNet Feature Extractor (Disabled)",
            details={"enabled": False, "model_name": model_name, "device": device},
        )

    try:
        deep_res = analyze_deep_learning_document(data, document_type=document_type)

        score = float(deep_res.get("anomaly_score", 0.0) * 100.0)
        mode = deep_res.get("mode", "deep_features")
        findings = []

        if score > 60.0:
            findings.append(f"Deep neural embedding displays anomaly deviation score ({round(score, 1)}).")

        status = "passed"
        if score >= 60.0:
            status = "failed"
        elif score >= 40.0:
            status = "warning"

        explanation = (
            f"Model: {model_name} on {device}. Deep feature anomaly score: {round(score, 1)}/100. "
            + ("; ".join(findings) if findings else "Deep neural embeddings are consistent with document manifold.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method=f"PyTorch Deep Neural Extractor ({model_name} on {device})",
            supporting_region=None,
            details={
                "enabled": True,
                "model_name": model_name,
                "device": device,
                "anomaly_score": round(score / 100.0, 4),
                "deep_learning_raw": deep_res,
                "is_sole_decision_maker": False,
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Deep learning feature extraction encountered an error: {exc}",
            method=f"PyTorch Deep Neural Extractor ({model_name})",
            details={"enabled": True, "model_name": model_name, "device": device},
        )
