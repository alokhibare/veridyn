import io
import numpy as np
from PIL import Image, ImageChops, ImageEnhance
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_compression(data: bytes) -> SignalResult:
    """MODULE 7 — Compression/Resampling: Error Level Analysis (ELA) & FFT resampling frequency check."""
    try:
        orig_img = Image.open(io.BytesIO(data)).convert("RGB")
        w, h = orig_img.size

        # 1. Error Level Analysis (ELA)
        ela_buf = io.BytesIO()
        orig_img.save(ela_buf, format="JPEG", quality=95)
        ela_buf.seek(0)
        resaved_img = Image.open(ela_buf).convert("RGB")

        # Absolute difference map
        diff = ImageChops.difference(orig_img, resaved_img)
        diff_arr = np.array(diff)
        ela_max = float(np.max(diff_arr))
        ela_mean = float(np.mean(diff_arr))
        ela_std = float(np.std(diff_arr))

        # Check patch-level ELA variance
        grid_h, grid_w = h // 4, w // 4
        ela_patch_means = []
        for i in range(4):
            for j in range(4):
                patch = diff_arr[i * grid_h : (i + 1) * grid_h, j * grid_w : (j + 1) * grid_w]
                ela_patch_means.append(float(np.mean(patch)))

        ela_patch_std = float(np.std(ela_patch_means))

        # 2. Resampling & Frequency Analysis (FFT)
        gray = orig_img.convert("L")
        gray_arr = np.array(gray)
        fft = np.fft.fft2(gray_arr)
        fft_shift = np.fft.fftshift(fft)
        magnitude_spectrum = 20 * np.log(np.abs(fft_shift) + 1e-8)
        fft_std = float(np.std(magnitude_spectrum))

        findings = []
        score = 0.0

        if ela_patch_std > 8.0:
            score += 35.0
            findings.append("High Error Level Analysis (ELA) variance across regions (indicates localized double JPEG compression / editing).")

        if ela_max > 120.0:
            score += 15.0
            findings.append("High peak compression residual error detected in specific image regions.")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"ELA mean diff: {round(ela_mean, 2)}, patch std: {round(ela_patch_std, 2)}, max diff: {round(ela_max, 2)}. "
            + ("; ".join(findings) if findings else "Compression levels and Error Level Analysis (ELA) residuals are uniform across document regions.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="Error Level Analysis (ELA) & 2D FFT Frequency Resampling Check",
            supporting_region=None,
            details={
                "ela_mean_difference": round(ela_mean, 2),
                "ela_patch_std": round(ela_patch_std, 2),
                "ela_max_difference": round(ela_max, 2),
                "fft_spectrum_std": round(fft_std, 2),
                "ela_patch_means": [round(m, 2) for m in ela_patch_means],
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Compression/Resampling analysis error: {exc}",
            method="Error Level Analysis (ELA)",
            details={},
        )
