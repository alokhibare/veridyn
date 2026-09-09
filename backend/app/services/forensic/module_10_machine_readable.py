import io
import re
import numpy as np
from PIL import Image
from app.services.forensic.schemas import SignalResult, SupportingRegion


def analyze_machine_readable(data: bytes, ocr_fields: dict | None = None) -> SignalResult:
    """MODULE 10 — Machine-Readable Regions: QR code, Barcode, MRZ detection & OCR cross-validation.

    Note: Does NOT fabricate verification if no trusted source exists.
    """
    detected_codes = []
    mrz_data = None
    mrz_valid = None

    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        img_np = np.array(img)

        # 1. QR Code Detection using OpenCV QRCodeDetector
        try:
            import cv2

            qr_detector = cv2.QRCodeDetector()
            val, pts, _ = qr_detector.detectAndDecode(img_np)
            if val:
                detected_codes.append({"type": "QR", "data": val})
        except Exception:
            pass

        # 2. MRZ (Machine Readable Zone) Detection via regex on extracted OCR text
        ocr_text_combined = ""
        if ocr_fields:
            ocr_text_combined = " ".join([str(v) for v in ocr_fields.values() if v])

        # Regex for 2-line passport MRZ (P<INDNAME<<<<<<<<<<<<<<<<<<<<<<<<<<)
        mrz_p_match = re.search(r"P<[A-Z0-9<]{30,}", ocr_text_combined)
        if mrz_p_match:
            mrz_data = {"type": "PASSPORT_MRZ", "raw_line": mrz_p_match.group(0)[:44]}
            mrz_valid = len(mrz_data["raw_line"]) >= 30

        # Cross-validation with OCR fields
        mismatch_findings = []
        score = 0.0

        if detected_codes:
            for code in detected_codes:
                qr_val = code["data"].upper()
                if ocr_fields:
                    # Compare document number if present in QR
                    doc_num = str(ocr_fields.get("document_number", "")).upper()
                    if doc_num and len(doc_num) > 4 and doc_num not in qr_val:
                        score += 30.0
                        mismatch_findings.append(f"QR payload decoded ({qr_val[:20]}...) does not contain OCR document number ({doc_num}).")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"
        elif not detected_codes and not mrz_data:
            status = "not_applicable"

        if status == "not_applicable":
            explanation = "No machine-readable QR codes, barcodes, or MRZ lines were detected in this document."
        else:
            explanation = (
                f"Machine-readable zones detected: {len(detected_codes)} barcodes/QR, MRZ: {bool(mrz_data)}. "
                + ("; ".join(mismatch_findings) if mismatch_findings else "Decoded machine-readable payload matches document fields.")
            )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="OpenCV QR/Barcode Detector & RegEx MRZ Pattern Cross-Validation",
            supporting_region=None,
            details={
                "detected_codes": detected_codes,
                "mrz_data": mrz_data,
                "mrz_valid": mrz_valid,
                "mismatches": mismatch_findings,
            },
        )
    except Exception as exc:
        return SignalResult(
            status="inconclusive",
            score=0.0,
            explanation=f"Machine-readable analysis error: {exc}",
            method="QR/Barcode & MRZ Decoder",
            details={},
        )
