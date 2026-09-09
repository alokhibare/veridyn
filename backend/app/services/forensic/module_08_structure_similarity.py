import io
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_structure_similarity(data: bytes, reference_data: dict | None = None) -> SignalResult:
    """MODULE 8 — Structural Similarity: Compare corresponding regions against reference material."""
    if not reference_data or "reference_image_bytes" not in reference_data:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation="No baseline reference material registered for this document specimen; skipping SSIM profile match.",
            method="ORB Homography & SSIM Structural Comparison",
            details={"reference_available": False},
        )

    try:
        ref_bytes = reference_data["reference_image_bytes"]
        img_uploaded = Image.open(io.BytesIO(data)).convert("L")
        img_ref = Image.open(io.BytesIO(ref_bytes)).convert("L")

        # Resize reference to match uploaded image dimensions for SSIM computation
        img_ref_resized = img_ref.resize(img_uploaded.size)

        arr1 = np.array(img_uploaded, dtype=np.float32)
        arr2 = np.array(img_ref_resized, dtype=np.float32)

        # Calculate Mean Squared Error & PSNR
        mse = float(np.mean((arr1 - arr2) ** 2))
        max_pixel = 255.0
        psnr = float(10 * np.log10((max_pixel ** 2) / mse)) if mse > 0 else 100.0

        # Structural Similarity (SSIM simplified formulation)
        c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
        mu1, mu2 = np.mean(arr1), np.mean(arr2)
        var1, var2 = np.var(arr1), np.var(arr2)
        cov12 = np.mean((arr1 - mu1) * (arr2 - mu2))

        ssim = float(((2 * mu1 * mu2 + c1) * (2 * cov12 + c2)) / ((mu1**2 + mu2**2 + c1) * (var1 + var2 + c2)))
        ssim_score = max(0.0, min(100.0, ssim * 100.0))

        score = 0.0
        findings = []
        if ssim < 0.65:
            score += 40.0
            findings.append(f"Low structural similarity to reference baseline specimen (SSIM: {round(ssim, 3)}).")
        elif ssim < 0.80:
            score += 20.0
            findings.append(f"Moderate structural discrepancy relative to reference template (SSIM: {round(ssim, 3)}).")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"Structural Similarity Index (SSIM): {round(ssim, 3)}, Peak Signal-to-Noise Ratio (PSNR): {round(psnr, 2)} dB. "
            + ("; ".join(findings) if findings else "Document structure matches reference specimen profile.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="SSIM Structural Similarity & PSNR Reference Comparison",
            supporting_region=None,
            details={
                "ssim": round(ssim, 4),
                "ssim_percentage": round(ssim_score, 2),
                "psnr_db": round(psnr, 2),
                "mse": round(mse, 2),
                "reference_available": True,
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Structural similarity calculation error: {exc}",
            method="SSIM Structural Comparison",
            details={},
        )
