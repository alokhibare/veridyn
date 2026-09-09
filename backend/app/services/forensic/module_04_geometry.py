import io
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_geometry(data: bytes) -> SignalResult:
    """MODULE 4 — Geometry: Margins, alignment, bounding box positioning, layout consistency."""
    try:
        img = Image.open(io.BytesIO(data)).convert("L")
        arr = np.array(img)
        h, w = arr.shape

        # Compute document margins (top, bottom, left, right padding)
        non_zero_rows = np.where(np.std(arr, axis=1) > 5)[0]
        non_zero_cols = np.where(np.std(arr, axis=0) > 5)[0]

        if len(non_zero_rows) > 0 and len(non_zero_cols) > 0:
            top_margin = float(non_zero_rows[0]) / h * 100
            bottom_margin = float(h - non_zero_rows[-1]) / h * 100
            left_margin = float(non_zero_cols[0]) / w * 100
            right_margin = float(w - non_zero_cols[-1]) / w * 100
        else:
            top_margin = bottom_margin = left_margin = right_margin = 0.0

        # Margin symmetry & alignment evaluation
        lr_diff = abs(left_margin - right_margin)
        tb_diff = abs(top_margin - bottom_margin)

        score = 0.0
        findings = []

        if left_margin < 2.0 or right_margin < 2.0 or top_margin < 2.0 or bottom_margin < 2.0:
            score += 25.0
            findings.append("Document content extends uncomfortably close to page boundary (potential cropping/tampering).")

        if lr_diff > 15.0:
            score += 20.0
            findings.append(f"Asymmetric horizontal margin distribution (Left: {round(left_margin,1)}%, Right: {round(right_margin,1)}%).")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"Margins: Left {round(left_margin, 1)}%, Right {round(right_margin, 1)}%, Top {round(top_margin, 1)}%, Bottom {round(bottom_margin, 1)}%. "
            + ("; ".join(findings) if findings else "Document layout geometry and margin alignment are consistent.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="Bounding Box Geometry & Structural Margin Analysis",
            supporting_region=None,
            details={
                "margins_pct": {
                    "top": round(top_margin, 2),
                    "bottom": round(bottom_margin, 2),
                    "left": round(left_margin, 2),
                    "right": round(right_margin, 2),
                },
                "lr_asymmetry_pct": round(lr_diff, 2),
                "tb_asymmetry_pct": round(tb_diff, 2),
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Geometry analysis error: {exc}",
            method="Bounding Box Geometry Analysis",
            details={},
        )
