import io
import json
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.db.base import Base
from app.db.session import engine

client = TestClient(app)


import uuid
import random

def create_test_image(seed_val: int = 1) -> bytes:
    r = random.randint(0, 255)
    g = random.randint(0, 255)
    b = random.randint(0, 255)
    img = Image.new("RGB", (400, 200), color=(r, g, b))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()




def test_complete_e2e_validation_workflow():
    bypass_headers = {"X-Test-Bypass-Rate-Limit": "true"}

    # 1. Database Initialization
    Base.metadata.create_all(bind=engine)

    # 2. Backend Health Check
    health_res = client.get("/api/v1/health", headers=bypass_headers)
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    # 4. Admin Login
    login_res = client.post("/api/v1/auth/login", json={"username": "demo.admin", "password": "AdminPass123!"}, headers=bypass_headers)
    assert login_res.status_code == 200
    admin_token = login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # 5 & 7. Upload Genuine Sample with Metadata
    genuine_bytes = create_test_image(1)
    gen_file = ("genuine_passport.jpg", genuine_bytes, "image/jpeg")
    gen_upload = client.post(
        "/api/v1/dataset/samples",
        data={
            "document_type": "passport",
            "label": "Genuine",
            "severity": "None",
            "categories": json.dumps(["None"]),
            "notes": "Authentic reference sample",
        },
        files={"file": gen_file},
        headers=admin_headers,
    )
    assert gen_upload.status_code == 201
    gen_sample = gen_upload.json()
    assert gen_sample["label"] == "Genuine"

    # 6 & 7. Upload Manipulated Sample with Metadata & Bounding Regions
    manip_bytes = create_test_image(2)
    manip_file = ("manipulated_passport.jpg", manip_bytes, "image/jpeg")
    regions_json = json.dumps([{"region_name": "MRZ Font Area", "x": 10.0, "y": 20.0, "width": 80.0, "height": 30.0}])
    manip_upload = client.post(
        "/api/v1/dataset/samples",
        data={
            "document_type": "passport",
            "label": "Manipulated",
            "severity": "High",
            "categories": json.dumps(["Text", "Font"]),
            "regions": regions_json,
            "notes": "Tampered MRZ text font mismatch",
        },
        files={"file": manip_file},
        headers=admin_headers,
    )
    assert manip_upload.status_code == 201
    manip_sample = manip_upload.json()
    assert manip_sample["label"] == "Manipulated"

    # 8. Verify Database Persistence
    list_res = client.get("/api/v1/dataset/samples", headers=admin_headers)
    assert list_res.status_code == 200
    samples_list = list_res.json()["items"]
    assert len(samples_list) >= 2

    # 9, 10, 11, 12, 13, 14. Run Fine-Grained Screening Analysis
    screen_bytes = create_test_image(3)
    screen_file = ("screening_test.jpg", screen_bytes, "image/jpeg")

    screen_res = client.post(
        "/api/v1/screening/analyze",
        data={"document_type": "passport"},
        files={"document": screen_file},
        headers=admin_headers,
    )
    assert screen_res.status_code == 201

    screen_data = screen_res.json()
    case_id = screen_data["case_id"]

    # Verify OCR, Bounding Regions, Evidence Scorecards, Risk
    assert "risk" in screen_data
    assert "score" in screen_data["risk"]
    assert "level" in screen_data["risk"]
    assert "ocr" in screen_data
    assert "tampering" in screen_data
    assert "suspicious_regions" in screen_data["tampering"]


    # 15. Perform Human Review
    review_res = client.post(
        f"/api/v1/cases/{case_id}/review",
        json={"decision": "REJECTED", "notes": "Confirmed font tampering in MRZ area."},
        headers=admin_headers,
    )
    assert review_res.status_code == 200
    assert review_res.json()["status"] == "updated"

    # 16. Generate PDF Report
    report_res = client.get(f"/api/v1/cases/{case_id}/report", headers=admin_headers)
    assert report_res.status_code == 200
    assert report_res.headers["content-type"] == "application/pdf"
    assert len(report_res.content) > 500


    # 17. Verify Audit Log Ledger
    case_res = client.get(f"/api/v1/cases/{case_id}", headers=admin_headers)
    assert case_res.status_code == 200
    case_detail = case_res.json()
    events = [e["event_type"] for e in case_detail["audit_events"]]
    assert "SCREENING_STARTED" in events
    assert "HUMAN_REVIEW_SUBMITTED" in events


    # 18 & 19. Run Dataset Evaluation & Verify Metrics
    eval_res = client.post(
        "/api/v1/dataset/evaluation/run",
        json={"run_name": "E2E Validation Evaluation Run"},
        headers=admin_headers,
    )
    assert eval_res.status_code == 201

    eval_data = eval_res.json()
    assert eval_data["sample_count"] >= 2
    assert "accuracy" in eval_data
    assert "precision" in eval_data
    assert "recall" in eval_data
    assert "f1_score" in eval_data

    # 20. Test Invalid Upload
    exe_file = ("malware.exe", b"MZ\x90\x00\x03\x00\x00\x00", "application/octet-stream")
    invalid_res = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "passport"},
        files={"document": exe_file},
        headers=admin_headers,
    )
    assert invalid_res.status_code in (400, 415)

    # 21. Test Unauthorized Access (Officer accessing Admin route)
    officer_login = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"}, headers=bypass_headers)
    officer_headers = {"Authorization": f"Bearer {officer_login.json()['access_token']}", "X-Test-Bypass-Rate-Limit": "true"}
    unauth_res = client.get("/api/v1/dataset/dashboard", headers=officer_headers)
    assert unauth_res.status_code == 403

    # 22. Test Logout
    logout_res = client.post("/api/v1/auth/logout", headers=admin_headers)
    assert logout_res.status_code == 200

    revoked_res = client.get("/api/v1/auth/me", headers=admin_headers)
    assert revoked_res.status_code == 401
