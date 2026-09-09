import io
import os
from PIL import Image, ImageDraw
from app.services.forensic.engine import FineGrainedAnalysisEngine
from app.services.forensic.schemas import AggregatedAnalysisResult


def create_test_image_bytes(color="white") -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (300, 200), color=color)
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "PASSPORT DOCUMENT SAMPLE", fill="black")
    draw.rectangle([50, 50, 150, 150], outline="black", fill="blue")
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_fine_grained_engine_execution() -> None:
    data = create_test_image_bytes()
    engine = FineGrainedAnalysisEngine()
    result = engine.run_pipeline(data, document_type="passport", content_type="image/png")

    assert isinstance(result, AggregatedAnalysisResult)
    assert result.assessment in {"AUTHENTIC", "REVIEW_REQUIRED", "SUSPECTED_MANIPULATION"}
    assert 0.0 <= result.confidence <= 1.0
    assert result.risk_level in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert result.recommended_action in {"ACCEPT", "HUMAN_REVIEW", "REJECT"}

    # Verify all 11 required signals are present
    expected_signals = [
        "file_analysis",
        "ocr",
        "typography",
        "geometry",
        "color",
        "texture",
        "compression",
        "structure",
        "portrait",
        "machine_readable",
        "deep_features",
    ]

    for sig_name in expected_signals:
        assert sig_name in result.signals
        sig = result.signals[sig_name]
        assert sig.status in {"passed", "failed", "warning", "inconclusive", "not_applicable"}
        assert sig.method != ""
        assert isinstance(sig.explanation, str)


def test_modular_enabling_disabling() -> None:
    data = create_test_image_bytes()
    # Disable color, texture, deep_features
    custom_config = {"color": False, "texture": False, "deep_features": False}
    engine = FineGrainedAnalysisEngine(module_config=custom_config)
    result = engine.run_pipeline(data, document_type="visa")

    assert "color" not in result.signals
    assert "texture" not in result.signals
    assert "deep_features" not in result.signals
    assert "file_analysis" in result.signals
    assert "ocr" in result.signals


def test_deep_learning_env_configuration() -> None:
    data = create_test_image_bytes()

    os.environ["DEEP_LEARNING_ENABLED"] = "false"
    os.environ["DEEP_MODEL_NAME"] = "custom-test-resnet"
    os.environ["DEEP_DEVICE"] = "cpu"

    engine = FineGrainedAnalysisEngine()
    result = engine.run_pipeline(data)

    deep_sig = result.signals["deep_features"]
    assert deep_sig.status == "not_applicable"
    assert "disabled" in deep_sig.explanation.lower()

    # Reset env
    os.environ["DEEP_LEARNING_ENABLED"] = "true"


def test_no_unsupported_claims() -> None:
    data = create_test_image_bytes()
    engine = FineGrainedAnalysisEngine()
    result = engine.run_pipeline(data)

    portrait_sig = result.signals["portrait"]
    assert "fake" not in portrait_sig.explanation.lower()
    if portrait_sig.details:
        assert portrait_sig.details.get("claim_disclaimer") is not None
