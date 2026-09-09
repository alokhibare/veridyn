import logging
from typing import Any

from app.services.forensic.module_01_file_analysis import analyze_file
from app.services.forensic.module_02_ocr import analyze_ocr
from app.services.forensic.module_03_typography import analyze_typography
from app.services.forensic.module_04_geometry import analyze_geometry
from app.services.forensic.module_05_color import analyze_color
from app.services.forensic.module_06_texture_noise import analyze_texture_noise
from app.services.forensic.module_07_compression import analyze_compression
from app.services.forensic.module_08_structure_similarity import analyze_structure_similarity
from app.services.forensic.module_09_portrait import analyze_portrait_region
from app.services.forensic.module_10_machine_readable import analyze_machine_readable
from app.services.forensic.module_11_deep_features import analyze_deep_features
from app.services.forensic.module_12_aggregation import aggregate_evidence
from app.services.forensic.schemas import AggregatedAnalysisResult, SignalResult

logger = logging.getLogger(__name__)


class FineGrainedAnalysisEngine:
    """HexNova Multi-Signal Document Analysis Pipeline Orchestrator.

    Executes 12 independent analysis modules:
      1. File Analysis
      2. OCR Analysis
      3. Typography Analysis
      4. Geometry & Layout
      5. Color Distribution
      6. Texture & Noise
      7. Compression & Resampling (ELA / FFT)
      8. Structural Similarity (SSIM / PSNR vs Reference)
      9. Portrait / Photo Region Integration
      10. Machine-Readable (QR / Barcode / MRZ)
      11. Deep-Learning Feature Embedding
      12. Evidence Aggregation & Risk Assessment

    Modules can be selectively enabled or disabled via module_config dict.
    """

    def __init__(self, module_config: dict[str, bool] | None = None) -> None:
        self.enabled_modules = {
            "file_analysis": True,
            "ocr": True,
            "typography": True,
            "geometry": True,
            "color": True,
            "texture": True,
            "compression": True,
            "structure": True,
            "portrait": True,
            "machine_readable": True,
            "deep_features": True,
        }
        if module_config:
            self.enabled_modules.update(module_config)

    def run_pipeline(
        self,
        data: bytes,
        document_type: str = "passport",
        content_type: str = "image/png",
        reference_data: dict[str, Any] | None = None,
    ) -> AggregatedAnalysisResult:
        """Executes enabled fine-grained analysis modules and aggregates evidence."""
        signals: dict[str, SignalResult] = {}

        # MODULE 1: File Analysis
        if self.enabled_modules.get("file_analysis", True):
            signals["file_analysis"] = analyze_file(data, content_type=content_type)

        # MODULE 2: OCR Analysis
        ocr_extracted_fields = None
        if self.enabled_modules.get("ocr", True):
            sig_ocr = analyze_ocr(data, document_type=document_type)
            signals["ocr"] = sig_ocr
            if sig_ocr.details and "extracted_fields" in sig_ocr.details:
                ocr_extracted_fields = sig_ocr.details["extracted_fields"]

        # MODULE 3: Typography Analysis
        if self.enabled_modules.get("typography", True):
            signals["typography"] = analyze_typography(data)

        # MODULE 4: Geometry & Layout
        if self.enabled_modules.get("geometry", True):
            signals["geometry"] = analyze_geometry(data)

        # MODULE 5: Color Distribution
        if self.enabled_modules.get("color", True):
            signals["color"] = analyze_color(data)

        # MODULE 6: Texture & Noise Analysis
        if self.enabled_modules.get("texture", True):
            signals["texture"] = analyze_texture_noise(data)

        # MODULE 7: Compression & Resampling
        if self.enabled_modules.get("compression", True):
            signals["compression"] = analyze_compression(data)

        # MODULE 8: Structural Similarity
        if self.enabled_modules.get("structure", True):
            signals["structure"] = analyze_structure_similarity(data, reference_data=reference_data)

        # MODULE 9: Portrait / Photo Region
        if self.enabled_modules.get("portrait", True):
            signals["portrait"] = analyze_portrait_region(data, document_type=document_type)

        # MODULE 10: Machine-Readable Regions
        if self.enabled_modules.get("machine_readable", True):
            signals["machine_readable"] = analyze_machine_readable(data, ocr_fields=ocr_extracted_fields)

        # MODULE 11: Deep-Learning Features
        if self.enabled_modules.get("deep_features", True):
            signals["deep_features"] = analyze_deep_features(data, document_type=document_type)

        # MODULE 12: Evidence Aggregation & Risk Assessment
        return aggregate_evidence(signals)
