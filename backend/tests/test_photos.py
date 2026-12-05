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


def test_add_photos_and_check_presence(photo_client: TestClient):
    headers = {"X-Test-Bypass-Rate-Limit": "true"}

    # 1. Initially empty
    res_list = photo_client.get("/api/v1/photos", headers=headers)
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 0

    # 2. Add Aditya Sharma and Amina Okoro to database
    with open(ADITYA_PATH, "rb") as f:
        res_add_1 = photo_client.post(
            "/api/v1/photos",
            data={"label": "Aditya Sharma", "reference_code": "A7401B2C", "category": "Identity Card"},
            files=[("files", ("aditya_sharma.jpg", f, "image/jpeg"))],
            headers=headers,
        )
    assert res_add_1.status_code == 201
    aditya_id = res_add_1.json()["added"][0]["id"]

    with open(AMINA_PATH, "rb") as f:
        res_add_2 = photo_client.post(
            "/api/v1/photos",
            data={"label": "Amina Okoro", "reference_code": "K9382D4F", "category": "Identity Card"},
            files=[("files", ("amina_okoro.jpg", f, "image/jpeg"))],
            headers=headers,
        )
    assert res_add_2.status_code == 201

    res_list_2 = photo_client.get("/api/v1/photos", headers=headers)
    assert res_list_2.status_code == 200
    assert res_list_2.json()["total"] == 2

    # 3. Check exact file (Aditya) -> PRESENT (EXACT_HASH, 100%)
    with open(ADITYA_PATH, "rb") as f:
        res_check_exact = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("check_aditya.jpg", f, "image/jpeg")},
            headers=headers,
        )
    assert res_check_exact.status_code == 200
    body_exact = res_check_exact.json()
    assert body_exact["present_in_database"] is True
    assert body_exact["verdict"] == "PRESENT"
    assert body_exact["match_type"] == "EXACT_HASH"
    assert body_exact["confidence_score"] == 100.0
    assert body_exact["matched_photo"]["label"] == "Aditya Sharma"

    # 4. Check slightly modified/cropped variant of Aditya -> PRESENT (VISUAL_MATCH)
    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_check_variant = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=headers,
        )
    assert res_check_variant.status_code == 200
    body_var = res_check_variant.json()
    assert body_var["present_in_database"] is True
    assert body_var["verdict"] == "PRESENT"
    assert body_var["match_type"] == "VISUAL_MATCH"
    assert body_var["confidence_score"] >= 80.0
    assert body_var["matched_photo"]["label"] == "Aditya Sharma"

    # 5. Check unrelated image -> NOT_PRESENT
    unrelated_bytes = _make_unrelated_image()
    res_check_unrelated = photo_client.post(
        "/api/v1/photos/check",
        files={"file": ("random.jpg", unrelated_bytes, "image/jpeg")},
        headers=headers,
    )
    assert res_check_unrelated.status_code == 200
    body_unrel = res_check_unrelated.json()
    assert body_unrel["present_in_database"] is False
    assert body_unrel["verdict"] == "NOT_PRESENT"
    assert body_unrel["match_type"] == "NOT_FOUND"
    assert body_unrel["matched_photo"] is None

    # 6. Fetch image preview & delete Aditya -> then check variant -> NOT_PRESENT (or no match with Amina!)
    res_img = photo_client.get(f"/api/v1/photos/{aditya_id}/image", headers=headers)
    assert res_img.status_code == 200
    assert res_img.headers["content-type"].startswith("image/")

    res_del = photo_client.delete(f"/api/v1/photos/{aditya_id}", headers=headers)
    assert res_del.status_code == 200

    # Variant of Aditya must NOT falsely match Amina Okoro even though both share the same card template!
    with open(ADITYA_VARIANT_PATH, "rb") as f:
        res_check_after_del = photo_client.post(
            "/api/v1/photos/check",
            files={"file": ("aditya_variant.jpg", f, "image/jpeg")},
            headers=headers,
        )
    assert res_check_after_del.status_code == 200
    assert res_check_after_del.json()["present_in_database"] is False
    assert res_check_after_del.json()["verdict"] == "NOT_PRESENT"


def test_rejects_non_image_upload(photo_client: TestClient):
    headers = {"X-Test-Bypass-Rate-Limit": "true"}
    res = photo_client.post(
        "/api/v1/photos/check",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=headers,
    )
    assert res.status_code in (400, 415)
