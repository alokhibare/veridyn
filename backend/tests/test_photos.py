import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import photo_db
from app.services.auth import create_access_token, user_store

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "demo" / "sample_photos"
ADITYA_PATH = SAMPLE_DIR / "aditya_sharma_A7401B2C.jpg"
AMINA_PATH = SAMPLE_DIR / "amina_okoro_K9382D4F.jpg"
ADITYA_VARIANT_PATH = SAMPLE_DIR / "aditya_sharma_variant_test.jpg"


@pytest.fixture()
def photo_client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_photos.db"
    storage_dir = tmp_path / "photo_storage"
    monkeypatch.setattr(photo_db, "PHOTO_STORAGE_DIR", storage_dir)

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def _make_unrelated_image() -> bytes:
    img = Image.new("RGB", (640, 400), color=(35, 85, 140))
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 40, 260, 260), fill=(240, 190, 60))
    draw.ellipse((340, 80, 560, 300), fill=(220, 70, 90))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def test_forensic_verification_review_and_pdf_export(photo_client: TestClient):
    public_headers = {"X-Test-Bypass-Rate-Limit": "true"}
    admin_user = user_store.get("demo.admin") or user_store.add_user("demo.admin", "AdminPass123!", "ADMIN")
    admin_token, _ = create_access_token(admin_user)
    admin_headers = {"Authorization": f"Bearer {admin_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # 1. Unauthenticated listing on portal endpoints must fail
    assert photo_client.get("/api/v1/photos", headers=public_headers).status_code == 401

    # 2. Admin stores Aditya Sharma and Amina Okoro via portal
    with open(ADITYA_PATH, "rb") as f:
        res_add_1 = photo_client.post(
            "/api/v1/photos",
            data={"label": "Aditya Sharma", "reference_code": "A7401B2C", "category": "Identity Card"},
            files=[("files", ("aditya_sharma.jpg", f, "image/jpeg"))],
            headers=admin_headers,
        )
    assert res_add_1.status_code == 201
    aditya_id = res_add_1.json()["added"][0]["id"]

    with open(AMINA_PATH, "rb") as f:
        res_add_2 = photo_client.post(
            "/api/v1/photos",
            data={"label": "Amina Okoro", "reference_code": "K9382D4F", "category": "Identity Card"},
            files=[("files", ("amina_okoro.jpg", f, "image/jpeg"))],
            headers=admin_headers,
        )
    assert res_add_2.status_code == 201

    # 3. Public check (exact Aditya) -> VERIFIED, low risk, full forensic signals, zero DB mentions
    with open(ADITYA_PATH, "rb") as f:
        res_verified = photo_client.post(
            "/api/v1/photos/check",
            data={"document_type": "national_id"},
            files={"file": ("check_aditya.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_verified.status_code == 200
    body_ver = res_verified.json()
    assert body_ver["verified"] is True
    assert body_ver["verdict"] == "VERIFIED"
    assert body_ver["risk"]["level"] == "low"
    assert body_ver["risk"]["score"] < 25.0
    assert "ocr" in body_ver["signals"]
    assert "structure" in body_ver["signals"]
    assert "compression" in body_ver["signals"]
    assert "database" not in body_ver["message"].lower()

    # 4. Public check (variant Aditya) -> VERIFIED
    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_var = photo_client.post(
            "/api/v1/photos/check",
            data={"document_type": "national_id"},
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_var.status_code == 200
    assert res_var.json()["verified"] is True
    assert res_var.json()["verdict"] == "VERIFIED"

    # 5. Public check (unrelated image) -> HIGH_RISK (risky document, no database mention)
    unrelated_bytes = _make_unrelated_image()
    res_risky = photo_client.post(
        "/api/v1/photos/check",
        data={"document_type": "national_id"},
        files={"file": ("random.jpg", unrelated_bytes, "image/jpeg")},
        headers=public_headers,
    )
    assert res_risky.status_code == 200
    body_risk = res_risky.json()
    assert body_risk["verified"] is False
    assert body_risk["verdict"] == "HIGH_RISK"
    assert body_risk["risk"]["level"] == "high"
    assert body_risk["risk"]["score"] >= 70.0
    assert "database" not in body_risk["message"].lower()
    assert all("database" not in r.lower() for r in body_risk["risk"]["reasons"])

    # 6. Human Officer Review + PDF Export on risky case
    case_id = body_risk["case_id"]
    res_review = photo_client.post(
        f"/api/v1/photos/cases/{case_id}/review",
        json={"decision": "REJECTED", "notes": "Flagged after manual forensic check."},
        headers=public_headers,
    )
    assert res_review.status_code == 200
    assert res_review.json()["decision"] == "REJECTED"

    res_pdf = photo_client.get(f"/api/v1/photos/cases/{case_id}/report", headers=public_headers)
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF-")
    assert b"database" not in res_pdf.content.lower()

    # 7. Admin delete Aditya -> variant is now flagged HIGH_RISK (does not falsely verify against Amina)
    assert photo_client.delete(f"/api/v1/photos/{aditya_id}", headers=admin_headers).status_code == 200
    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_after = photo_client.post(
            "/api/v1/photos/check",
            data={"document_type": "national_id"},
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_after.status_code == 200
    assert res_after.json()["verified"] is False
    assert res_after.json()["verdict"] == "HIGH_RISK"


def test_rejects_non_image_upload(photo_client: TestClient):
    headers = {"X-Test-Bypass-Rate-Limit": "true"}
    res = photo_client.post(
        "/api/v1/photos/check",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=headers,
    )
    assert res.status_code in (400, 415)
