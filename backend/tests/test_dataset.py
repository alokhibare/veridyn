import io
import json
from PIL import Image
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine
from app.main import app
from app.services.auth import create_access_token, user_store

settings = get_settings()
if len(settings.jwt_secret_key) < 32:
    settings.jwt_secret_key = "test-only-secret-key-with-sufficient-length"

Base.metadata.create_all(bind=engine)


def get_client() -> TestClient:
    return TestClient(app)


def get_admin_headers():
    admin_user = user_store.get("demo.admin")
    if not admin_user:
        admin_user = user_store.add_user("demo.admin", "AdminPass123!", "ADMIN")
    token, _ = create_access_token(admin_user)
    return {"Authorization": f"Bearer {token}"}


def get_officer_headers():
    officer_user = user_store.get("demo.officer")
    if not officer_user:
        officer_user = user_store.add_user("demo.officer", "OfficerPass123!", "OFFICER")
    token, _ = create_access_token(officer_user)
    return {"Authorization": f"Bearer {token}"}


import uuid
from PIL import Image, ImageDraw


def create_sample_png(color="white") -> io.BytesIO:
    buf = io.BytesIO()
    img = Image.new("RGB", (150, 150), color=color)
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), str(uuid.uuid4()), fill="black")
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_dataset_dashboard_endpoint() -> None:
    client = get_client()
    res = client.get("/api/v1/dataset/dashboard", headers=get_admin_headers())
    assert res.status_code == 200
    data = res.json()
    assert "total_samples" in data
    assert "genuine_samples" in data
    assert "manipulated_samples" in data
    assert "recent_uploads" in data


def test_upload_genuine_dataset_sample() -> None:
    client = get_client()
    file_buf = create_sample_png("blue")
    response = client.post(
        "/api/v1/dataset/samples",
        headers=get_admin_headers(),
        data={
            "document_type": "passport",
            "label": "Genuine",
            "severity": "None",
            "notes": "Original reference passport sample",
        },
        files={"file": ("passport_genuine.png", file_buf, "image/png")},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["label"] == "Genuine"
    assert payload["document_type"] == "passport"
    assert payload["document"]["file_name"] == "passport_genuine.png"
    assert payload["latest_analysis"] is not None


def test_upload_manipulated_sample_with_regions_and_categories() -> None:
    client = get_client()
    file_buf = create_sample_png("red")
    regions = [
        {"region_name": "Name field", "x": 10.0, "y": 20.0, "width": 30.0, "height": 15.0, "notes": "Font mismatch"}
    ]
    response = client.post(
        "/api/v1/dataset/samples",
        headers=get_admin_headers(),
        data={
            "document_type": "national_id",
            "label": "Manipulated",
            "severity": "High",
            "categories": json.dumps(["Text", "Font"]),
            "regions": json.dumps(regions),
            "notes": "Altered date of birth and name font",
        },
        files={"file": ("national_id_tampered.png", file_buf, "image/png")},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["label"] == "Manipulated"
    assert payload["severity"] == "High"
    assert "Text" in payload["categories"]
    assert "Font" in payload["categories"]
    assert len(payload["regions"]) == 1
    assert payload["regions"][0]["region_name"] == "Name field"


def test_duplicate_hash_prevention() -> None:
    client = get_client()
    file_buf1 = create_sample_png("green")
    content = file_buf1.getvalue()

    # First upload
    res1 = client.post(
        "/api/v1/dataset/samples",
        headers=get_admin_headers(),
        data={"document_type": "visa", "label": "Genuine", "severity": "None"},
        files={"file": ("dup_test.png", io.BytesIO(content), "image/png")},
    )
    assert res1.status_code == 201

    # Second upload with same content
    res2 = client.post(
        "/api/v1/dataset/samples",
        headers=get_admin_headers(),
        data={"document_type": "visa", "label": "Genuine", "severity": "None"},
        files={"file": ("dup_test.png", io.BytesIO(content), "image/png")},
    )
    assert res2.status_code == 409
    assert "hash" in res2.json()["detail"].lower()


def test_dataset_filtering_and_search() -> None:
    client = get_client()
    res = client.get(
        "/api/v1/dataset/samples?label=Manipulated&document_type=national_id",
        headers=get_admin_headers(),
    )
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    for item in data["items"]:
        assert item["label"] == "Manipulated"
        assert item["document_type"] == "national_id"


def test_non_admin_forbidden_on_dataset() -> None:
    client = get_client()
    file_buf = create_sample_png("yellow")
    res = client.post(
        "/api/v1/dataset/samples",
        headers=get_officer_headers(),
        data={"document_type": "passport", "label": "Genuine", "severity": "None"},
        files={"file": ("officer_test.png", file_buf, "image/png")},
    )
    assert res.status_code == 403


def test_delete_dataset_sample_authorization() -> None:
    client = get_client()
    file_buf = create_sample_png("purple")
    res = client.post(
        "/api/v1/dataset/samples",
        headers=get_admin_headers(),
        data={"document_type": "permit", "label": "Unknown", "severity": "Low"},
        files={"file": ("to_delete.png", file_buf, "image/png")},
    )
    assert res.status_code == 201
    sample_id = res.json()["id"]

    # Non-admin try delete
    del_officer = client.delete(f"/api/v1/dataset/samples/{sample_id}", headers=get_officer_headers())
    assert del_officer.status_code == 403

    # Admin delete
    del_admin = client.delete(f"/api/v1/dataset/samples/{sample_id}", headers=get_admin_headers())
    assert del_admin.status_code == 200
    assert del_admin.json()["status"] == "deleted"

    # Verify deleted
    get_res = client.get(f"/api/v1/dataset/samples/{sample_id}", headers=get_admin_headers())
    assert get_res.status_code == 404
