from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
import io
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


def test_portal_requires_admin_and_public_check_sanitized(photo_client: TestClient):
    public_headers = {"X-Test-Bypass-Rate-Limit": "true"}
    admin_user = user_store.get("demo.admin") or user_store.add_user("demo.admin", "AdminPass123!", "ADMIN")
    admin_token, _ = create_access_token(admin_user)
    admin_headers = {"Authorization": f"Bearer {admin_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # 1. Unauthenticated listing/upload/delete on portal endpoints must fail
    assert photo_client.get("/api/v1/photos", headers=public_headers).status_code == 401

    # 2. Admin adds Aditya Sharma and Amina Okoro via portal endpoint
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

    res_list = photo_client.get("/api/v1/photos", headers=admin_headers)
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 2

    # 3. Public single-file check (exact file) -> VERIFIED, no DB details exposed
    with open(ADITYA_PATH, "rb") as f:
        res_check_exact = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("check_aditya.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_check_exact.status_code == 200
    body_exact = res_check_exact.json()
    assert body_exact["verified"] is True
    assert body_exact["verdict"] == "VERIFIED"
    assert body_exact["match_type"] == "EXACT_HASH"
    assert body_exact["confidence_score"] == 100.0
    assert "matched_photo" not in body_exact
    assert "database_count" not in body_exact
    assert "database" not in body_exact["message"].lower()

    # 4. Public single-file check (visual variant) -> VERIFIED
    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_check_variant = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_check_variant.status_code == 200
    body_var = res_check_variant.json()
    assert body_var["verified"] is True
    assert body_var["verdict"] == "VERIFIED"
    assert body_var["match_type"] == "VISUAL_MATCH"
    assert body_var["confidence_score"] >= 80.0

    # 5. Public check (unrelated image) -> NOT_VERIFIED
    unrelated_bytes = _make_unrelated_image()
    res_check_unrelated = photo_client.post(
        "/api/v1/photos/check",
        files={"file": ("random.jpg", unrelated_bytes, "image/jpeg")},
        headers=public_headers,
    )
    assert res_check_unrelated.status_code == 200
    body_unrel = res_check_unrelated.json()
    assert body_unrel["verified"] is False
    assert body_unrel["verdict"] == "NOT_VERIFIED"
    assert body_unrel["match_type"] == "NOT_FOUND"

    # 6. Admin can fetch image & delete Aditya; afterwards Aditya variant does not match Amina
    res_img = photo_client.get(f"/api/v1/photos/{aditya_id}/image", headers=admin_headers)
    assert res_img.status_code == 200

    res_del = photo_client.delete(f"/api/v1/photos/{aditya_id}", headers=admin_headers)
    assert res_del.status_code == 200

    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_check_after_del = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=public_headers,
        )
    assert res_check_after_del.status_code == 200
    assert res_check_after_del.json()["verified"] is False
    assert res_check_after_del.json()["verdict"] == "NOT_VERIFIED"


def test_rejects_non_image_upload(photo_client: TestClient):
    headers = {"X-Test-Bypass-Rate-Limit": "true"}
    res = photo_client.post(
        "/api/v1/photos/check",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=headers,
    )
    assert res.status_code in (400, 415)
