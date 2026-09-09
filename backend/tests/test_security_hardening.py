from datetime import datetime, timedelta, timezone
import io
import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services.auth import user_store

client = TestClient(app)


def test_auth_login_and_logout_flow():
    # 1. Login success
    res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 200
    body = res.json()
    assert "access_token" in body
    token = body["access_token"]

    # 2. Access protected endpoint with token
    headers = {"Authorization": f"Bearer {token}", "X-Test-Bypass-Rate-Limit": "true"}
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "demo.officer"

    # 3. Logout
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert logout_res.json()["detail"] == "Successfully logged out."

    # 4. Access protected endpoint with revoked token should fail (401)
    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert "revoked" in me_after.json()["detail"].lower()


def test_auth_failed_login():
    res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "WrongPassword!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 401
    assert "Invalid username or password" in res.json()["detail"]


def test_expired_token_rejection():
    settings = get_settings()
    now = datetime.now(timezone.utc) - timedelta(minutes=60)
    expired_token = jwt.encode(
        {"sub": "test-user-id", "username": "demo.officer", "role": "OFFICER", "iat": now, "exp": now + timedelta(minutes=10)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    headers = {"Authorization": f"Bearer {expired_token}", "X-Test-Bypass-Rate-Limit": "true"}
    res = client.get("/api/v1/auth/me", headers=headers)
    assert res.status_code == 401
    assert "expired" in res.json()["detail"].lower()


def test_role_based_access_control():
    # Login as Officer
    res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    officer_token = res.json()["access_token"]
    officer_headers = {"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # Officer trying to access Admin-only route /api/v1/dataset/dashboard
    res_dash = client.get("/api/v1/dataset/dashboard", headers=officer_headers)
    assert res_dash.status_code == 403
    assert "permission" in res_dash.json()["detail"].lower()

    # Login as Admin
    res_admin = client.post("/api/v1/auth/login", json={"username": "demo.admin", "password": "AdminPass123!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    admin_token = res_admin.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # Admin accessing Admin-only route
    res_admin_dash = client.get("/api/v1/dataset/dashboard", headers=admin_headers)
    assert res_admin_dash.status_code == 200



def test_executable_upload_rejection():
    res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.json()['access_token']}", "X-Test-Bypass-Rate-Limit": "true"}

    # Attempt uploading file with .exe extension
    exe_file = ("malware.exe", b"MZ\x90\x00\x03\x00\x00\x00\x04\x00", "application/octet-stream")
    upload_res = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "passport"},
        files={"document": exe_file},
        headers=headers,
    )
    assert upload_res.status_code in (400, 415)
    assert ("forbidden" in upload_res.json()["detail"].lower() or "unsupported" in upload_res.json()["detail"].lower())


def test_path_traversal_prevention():
    res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"}, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.json()['access_token']}", "X-Test-Bypass-Rate-Limit": "true"}

    traversal_file = ("../../../../etc/passwd.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg")
    upload_res = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "passport"},
        files={"document": traversal_file},
        headers=headers,
    )
    assert upload_res.status_code == 400
    assert "traversal" in upload_res.json()["detail"].lower() or "invalid filename" in upload_res.json()["detail"].lower()



def test_security_headers_present():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    headers = res.headers
    assert headers.get("x-content-type-options") == "nosniff"
    assert headers.get("x-frame-options") == "DENY"
    assert "1; mode=block" in headers.get("x-xss-protection", "")
    assert headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in headers.get("content-security-policy", "")
