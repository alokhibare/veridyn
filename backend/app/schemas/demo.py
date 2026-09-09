from pydantic import BaseModel


class DemoScenario(BaseModel):
    id: str
    name: str
    description: str
    document_type: str
    document_label: str


SCENARIOS = [
    DemoScenario(
        id="demo-clean",
        name="1. Clean Authentic Document",
        description="Fully matching synthetic baseline with clean fields.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - MATCHING BASELINE",
    ),
    DemoScenario(
        id="demo-name-mismatch",
        name="2. Name Mismatch",
        description="Claim name differs significantly from document OCR.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - NAME MISMATCH",
    ),
    DemoScenario(
        id="demo-dob-mismatch",
        name="3. Date of Birth Mismatch",
        description="Submitted date of birth conflicts with document field.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - DOB MISMATCH",
    ),
    DemoScenario(
        id="demo-id-mismatch",
        name="4. Identifier Token Mismatch",
        description="ID number token mismatch against reference database.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - ID MISMATCH",
    ),
    DemoScenario(
        id="demo-expired",
        name="5. Expired Document",
        description="Document expiration date has passed.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - EXPIRED DOCUMENT",
    ),
    DemoScenario(
        id="demo-poor-quality",
        name="6. Low Quality / Blurry Image",
        description="Resolution degradation and heavy motion blur.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - POOR QUALITY",
    ),
    DemoScenario(
        id="demo-ocr-error",
        name="7. OCR Unreadable / Low Confidence",
        description="Severe noise preventing confident text extraction.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - OCR ERROR",
    ),
    DemoScenario(
        id="demo-duplicate-token",
        name="8. Duplicate Identifier Anomaly",
        description="ID token registered across conflicting identity profiles.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - DUPLICATE TOKEN",
    ),
    DemoScenario(
        id="demo-missing-fields",
        name="9. Missing Mandatory Fields",
        description="Missing critical document fields.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - MISSING FIELDS",
    ),
    DemoScenario(
        id="demo-multi-conflict",
        name="10. Multiple Conflicting Signals",
        description="Combined ELA tampering, stroke variance, and ID mismatch.",
        document_type="passport",
        document_label="VERIDYN SYNTHETIC SPECIMEN - MULTIPLE CONFLICTS",
    ),
]
