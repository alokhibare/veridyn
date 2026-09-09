import json
from fastapi.testclient import TestClient
from app.main import app

def run_verification():
    print("=== PHASE 1 SYSTEM VERIFICATION ===")
    client = TestClient(app)
    
    # 1. Health Check
    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200, f"Health check failed: {health_res.text}"
    print(f"[OK] Health Check: {health_res.json()}")
    
    # 2. Authentication Login (demo.officer)
    login_res = client.post("/api/v1/auth/login", json={"username": "demo.officer", "password": "OfficerPass123!"})
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    auth_data = login_res.json()
    token = auth_data["access_token"]
    print(f"[OK] Auth Login: Token received for user '{auth_data['user']['username']}' (role: {auth_data['user']['role']})")
    
    # 3. Authenticated Route (/auth/me)
    headers = {"Authorization": f"Bearer {token}"}
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200, f"Get me failed: {me_res.text}"
    print(f"[OK] Authenticated Route /auth/me: {me_res.json()}")
    
    # 4. Demo Scenarios List
    scenarios_res = client.get("/api/v1/demo/scenarios", headers=headers)
    assert scenarios_res.status_code == 200
    scenarios = scenarios_res.json()
    print(f"[OK] Demo Scenarios API: {len(scenarios)} scenarios loaded ({', '.join(s['id'] for s in scenarios)})")
    
    # 5. Execute Demo Screening Pipeline Scenario
    run_demo_res = client.post(f"/api/v1/demo/scenarios/{scenarios[0]['id']}/run", headers=headers)
    assert run_demo_res.status_code == 201, f"Run demo failed: {run_demo_res.text}"
    screening_payload = run_demo_res.json()
    print(f"[OK] Screening Analysis Pipeline: Case ID={screening_payload['case_id']}, Risk Level={screening_payload['risk']['level']}, Score={screening_payload['risk']['score']}")
    
    # 6. Audit Trail Case Retrieval
    case_res = client.get(f"/api/v1/cases/{screening_payload['case_id']}", headers=headers)
    assert case_res.status_code == 200
    case_data = case_res.json()
    print(f"[OK] Case History & Audit Trail: {len(case_data['audit_events'])} audit events recorded")
    
    # 7. PDF Report Generation
    report_res = client.get(f"/api/v1/cases/{screening_payload['case_id']}/report", headers=headers)
    assert report_res.status_code == 200
    assert report_res.headers["content-type"] == "application/pdf"
    print(f"[OK] Report Generation API: Generated {len(report_res.content)} bytes PDF report")
    
    print("\nALL PHASE 1 BACKEND VERIFICATIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_verification()
