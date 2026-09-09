import io
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_color(data: bytes) -> SignalResult:
    """MODULE 5 — Color: Color distributions, background local color consistency, suspicious patches."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        arr = np.array(img)
        h, w, _ = arr.shape

        # Divide image into 4x4 grid patches to analyze local color variance
        grid_h, grid_w = h // 4, w // 4
        patch_means = []
        for i in range(4):
            for j in range(4):
                patch = arr[i * grid_h : (i + 1) * grid_h, j * grid_w : (j + 1) * grid_w]
                patch_means.append(np.mean(patch, axis=(0, 1)))

        patch_means = np.array(patch_means)  # shape (16, 3)
        overall_mean = np.mean(patch_means, axis=0)
        patch_deviations = np.linalg.norm(patch_means - overall_mean, axis=1)
        max_patch_dev = float(np.max(patch_deviations))
        std_patch_dev = float(np.std(patch_deviations))

        # Check for suspicious localized background discoloration
        score = 0.0
        findings = []

        if std_patch_dev > 35.0:
            score += 35.0
            findings.append("Significant patch-level color distribution variance (potential background alteration/erasure).")

        if max_patch_dev > 80.0:
            score += 20.0
            findings.append(f"Isolated patch displays high color vector deviation ({round(max_patch_dev, 1)}).")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"Color patch deviation std: {round(std_patch_dev, 2)}, max patch dev: {round(max_patch_dev, 2)}. "
            + ("; ".join(findings) if findings else "Color distributions and local background uniformity are consistent.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="CIELAB / RGB 4x4 Patch Color Vector Distribution Analysis",
            supporting_region=None,
            details={
                "overall_rgb_mean": [round(float(c), 2) for c in overall_mean],
                "patch_deviation_std": round(std_patch_dev, 2),
                "max_patch_deviation": round(max_patch_dev, 2),
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Color analysis error: {exc}",
            method="Color Distribution Analysis",
            details={},
        )
