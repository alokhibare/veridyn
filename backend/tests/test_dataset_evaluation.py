import io
import uuid
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.main import app
from app.services.auth import create_access_token, user_store
from app.services.evaluation import run_dataset_evaluation

settings = get_settings()
if len(settings.jwt_secret_key) < 32:
    settings.jwt_secret_key = "test-only-secret-key-with-sufficient-length"

Base.metadata.create_all(bind=engine)


def get_client() -> TestClient:
    return TestClient(app)


def get_admin_headers():
    admin_user = user_store.get("demo.admin") or user_store.add_user("demo.admin", "AdminPass123!", "ADMIN")
    token, _ = create_access_token(admin_user)
    return {"Authorization": f"Bearer {token}"}


def create_sample_png(text="TEST") -> io.BytesIO:
    buf = io.BytesIO()
    img = Image.new("RGB", (150, 150), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), f"{text}_{uuid.uuid4()}", fill="black")
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_dataset_evaluation_service() -> None:
    client = get_client()
    headers = get_admin_headers()

    # Upload 1 Genuine sample
    res1 = client.post(
        "/api/v1/dataset/samples",
        headers=headers,
        data={"document_type": "passport", "label": "Genuine", "severity": "None"},
        files={"file": ("genuine_eval.png", create_sample_png("GENUINE"), "image/png")},
    )
    assert res1.status_code == 201

    # Upload 1 Manipulated sample
    res2 = client.post(
        "/api/v1/dataset/samples",
        headers=headers,
        data={"document_type": "passport", "label": "Manipulated", "severity": "High"},
        files={"file": ("tampered_eval.png", create_sample_png("TAMPERED"), "image/png")},
    )
    assert res2.status_code == 201

    # Run evaluation service directly
    db = SessionLocal()
    try:
        eval_run = run_dataset_evaluation(db, run_name="Unit Test Evaluation")
        assert eval_run.sample_count >= 2
        assert eval_run.genuine_count >= 1
        assert eval_run.manipulated_count >= 1
        assert 0.0 <= eval_run.accuracy <= 1.0
        assert 0.0 <= eval_run.precision <= 1.0
        assert 0.0 <= eval_run.recall <= 1.0
        assert 0.0 <= eval_run.f1_score <= 1.0

        metrics = eval_run.metrics_json
        assert "confusion_matrix" in metrics
        assert "performance_by_document_type" in metrics
        assert "performance_by_category" in metrics
        assert "performance_by_module" in metrics
        assert "false_positives" in metrics
        assert "false_negatives" in metrics
    finally:
        db.close()


def test_evaluation_api_endpoints() -> None:
    client = get_client()
    headers = get_admin_headers()

    # Execute evaluation via POST API
    res_run = client.post(
        "/api/v1/dataset/evaluation/run",
        headers=headers,
        data={"run_name": "API Test Evaluation Run"},
    )
    assert res_run.status_code == 201
    data_run = res_run.json()
    assert "id" in data_run
    assert data_run["run_name"] == "API Test Evaluation Run"
    assert "metrics" in data_run

    run_id = data_run["id"]

    # List evaluation runs via GET API
    res_list = client.get("/api/v1/dataset/evaluation/runs", headers=headers)
    assert res_list.status_code == 200
    items = res_list.json()
    assert len(items) >= 1
    assert any(i["id"] == run_id for i in items)

    # Get specific evaluation run details via GET API
    res_detail = client.get(f"/api/v1/dataset/evaluation/runs/{run_id}", headers=headers)
    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["id"] == run_id
    assert "metrics" in detail
    assert "performance_by_module" in detail["metrics"]
