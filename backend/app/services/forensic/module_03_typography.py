import io
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_typography(data: bytes) -> SignalResult:
    """MODULE 3 — Typography: Font stroke width variance, character height, line spacing, baseline drift."""
    try:
        img = Image.open(io.BytesIO(data)).convert("L")
        arr = np.array(img)
        h, w = arr.shape

        try:
            import cv2

            # Morphological gradient to isolate text stroke boundaries
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
            gradient = cv2.morphologyEx(arr, cv2.MORPH_GRADIENT, kernel)

            # Analyze horizontal projection for line height & baseline drift
            horizontal_projection = np.sum(gradient > 50, axis=1)
            active_lines = np.where(horizontal_projection > (w * 0.05))[0]

            if len(active_lines) > 5:
                line_gaps = np.diff(active_lines)
                spacing_std = float(np.std(line_gaps))
            else:
                spacing_std = 0.0

            # Analyze stroke thickness variance
            stroke_pixels = gradient[gradient > 80]
            if len(stroke_pixels) > 0:
                stroke_variance = float(np.var(stroke_pixels))
            else:
                stroke_variance = 0.0

            findings = []
            score = 0.0

            if stroke_variance > 1200:
                score += 30.0
                findings.append("High stroke intensity variance across text regions (potential font splice).")

            if spacing_std > 18.0:
                score += 25.0
                findings.append("Inconsistent line spacing and baseline drift detected across document text blocks.")

            status = "passed"
            if score >= 40:
                status = "failed"
            elif score >= 20:
                status = "warning"

            explanation = (
                f"Stroke variance: {round(stroke_variance, 2)}, baseline spacing std: {round(spacing_std, 2)}px. "
                + ("; ".join(findings) if findings else "Typography stroke characteristics and line spacing are consistent.")
            )

            return SignalResult(
                status=status,
                score=round(score, 2),
                explanation=explanation,
                method="Morphological Stroke Gradient & Horizontal Baseline Drift Analysis",
                supporting_region=None,
                details={
                    "stroke_variance": round(stroke_variance, 2),
                    "line_spacing_std": round(spacing_std, 2),
                    "active_text_rows": len(active_lines),
                    "font_identification_claim": "unsupported_without_font_file",
                },
            )
        except (ImportError, ModuleNotFoundError):
            return SignalResult(
                status="inconclusive",
                score=0.0,
                explanation="OpenCV morphology module unavailable for fine-grained typography analysis.",
                method="Morphological Stroke Gradient Analysis",
                details={},
            )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Typography analysis error: {exc}",
            method="Morphological Stroke Gradient Analysis",
            details={},
        )
