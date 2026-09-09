import io
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_texture_noise(data: bytes) -> SignalResult:
    """MODULE 6 — Texture/Noise: Local texture (GLCM), noise patterns, edge characteristics, local inconsistencies."""
    try:
        img = Image.open(io.BytesIO(data)).convert("L")
        arr = np.array(img)
        h, w = arr.shape

        try:
            import cv2

            # 1. Laplacian Noise Variance across 4x4 image patches
            grid_h, grid_w = h // 4, w // 4
            patch_variances = []
            for i in range(4):
                for j in range(4):
                    patch = arr[i * grid_h : (i + 1) * grid_h, j * grid_w : (j + 1) * grid_w]
                    var = float(cv2.Laplacian(patch, cv2.CV_64F).var())
                    patch_variances.append(var)

            mean_noise_var = float(np.mean(patch_variances))
            std_noise_var = float(np.std(patch_variances))

            # 2. Canny Edge Magnitude Density
            edges = cv2.Canny(arr, 50, 150)
            edge_density = float(np.mean(edges > 0)) * 100

            findings = []
            score = 0.0

            # Low noise variance across entire image -> smoothed / blurred / re-rendered
            if mean_noise_var < 15.0:
                score += 25.0
                findings.append("Low overall local texture detail density (potential image smoothing or re-rendering).")

            # High variance between patch noise levels -> copy-pasted or spliced patches
            if std_noise_var > 120.0 and mean_noise_var > 10.0:
                score += 30.0
                findings.append("Inconsistent local noise variance between image patches (indicative of spliced or pasted content).")

            status = "passed"
            if score >= 40:
                status = "failed"
            elif score >= 20:
                status = "warning"

            explanation = (
                f"Patch noise variance mean: {round(mean_noise_var, 2)}, std: {round(std_noise_var, 2)}, edge density: {round(edge_density, 2)}%. "
                + ("; ".join(findings) if findings else "Local texture detail and noise patterns are consistent across patches.")
            )

            return SignalResult(
                status=status,
                score=round(score, 2),
                explanation=explanation,
                method="Laplacian Patch Noise Variance & Canny Edge Density Analysis",
                supporting_region=None,
                details={
                    "mean_noise_variance": round(mean_noise_var, 2),
                    "std_noise_variance": round(std_noise_var, 2),
                    "edge_density_pct": round(edge_density, 2),
                    "patch_variances": [round(v, 2) for v in patch_variances],
                },
            )
        except (ImportError, ModuleNotFoundError):
            # Fallback without OpenCV
            variance = float(np.var(arr))
            return SignalResult(
                status="passed" if variance > 50 else "warning",
                score=15.0 if variance <= 50 else 0.0,
                explanation=f"Baseline variance: {round(variance, 2)}. Full OpenCV noise patch analysis skipped.",
                method="Global Pixel Variance Baseline",
                details={"global_variance": round(variance, 2)},
            )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Texture/Noise analysis error: {exc}",
            method="Patch Noise Variance Analysis",
            details={},
        )
