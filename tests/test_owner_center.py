import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def owner_client(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "leadora-owner-test.db"))
    main.init_db()
    with main.db() as conn:
        conn.execute("INSERT INTO tenants(id,name,industry) VALUES(1,'Tenant One','general')")
        conn.execute("INSERT INTO tenants(id,name,industry) VALUES(2,'Tenant Two','general')")
        conn.executescript(main.OWNER_CENTER_SCHEMA)

    monkeypatch.setenv("LEADORA_OWNER_USER_IDS", "9001")
    user = {"id": 9001, "tenant_id": 1}
    main.app.dependency_overrides[main.user_from_header] = lambda: user
    client = TestClient(main.app)
    yield client, main, user
    main.app.dependency_overrides.clear()


def test_owner_profile_requires_allowlisted_owner(owner_client, monkeypatch):
    client, main, user = owner_client
    response = client.get("/api/owner-center/profile")
    assert response.status_code == 200
    assert response.json()["product"] == "LEADORA"
    assert response.json()["tenant_id"] == 1

    monkeypatch.setenv("LEADORA_OWNER_USER_IDS", "9002")
    denied = client.get("/api/owner-center/profile")
    assert denied.status_code == 403


def test_module_is_draft_and_activation_requires_explicit_approval(owner_client):
    client, _, _ = owner_client
    created = client.post("/api/owner-center/modules", json={
        "module_key": "reports-center",
        "name": "مرکز گزارش",
        "description": "گزارش‌های عملیاتی",
        "category": "analytics",
        "dependencies": []
    })
    assert created.status_code == 200
    assert created.json()["module"]["status"] == "draft"

    denied = client.patch("/api/owner-center/modules/reports-center", json={"status": "enabled"})
    assert denied.status_code == 409

    approved = client.patch("/api/owner-center/modules/reports-center", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert approved.status_code == 200
    assert approved.json()["module"]["status"] == "enabled"


def test_revenue_engine_rejects_missing_module_link(owner_client):
    client, _, _ = owner_client
    response = client.post("/api/owner-center/revenue-engines", json={
        "engine_key": "annual-support",
        "name": "پشتیبانی سالانه",
        "revenue_model": "subscription",
        "pricing_unit": "year",
        "linked_modules": ["missing-module"]
    })
    assert response.status_code == 422


def test_owner_data_is_tenant_scoped(owner_client):
    client, main, user = owner_client
    created = client.post("/api/owner-center/modules", json={
        "module_key": "tenant-report",
        "name": "گزارش مستأجر اول",
        "description": "آزمون جداسازی",
        "dependencies": []
    })
    assert created.status_code == 200
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9001, "tenant_id": 2}
    other_tenant = client.get("/api/owner-center/modules")
    assert other_tenant.status_code == 200
    assert other_tenant.json()["modules"] == []


def test_ai_analysis_records_dependency_findings_without_production_changes(owner_client):
    client, _, _ = owner_client
    created = client.post("/api/owner-center/modules", json={
        "module_key": "dependent-module",
        "name": "ماژول وابسته",
        "description": "برای آزمون تحلیل وابستگی",
        "dependencies": ["missing-module"]
    })
    assert created.status_code == 200
    result = client.post("/api/ai-command-center/analyze", json={})
    assert result.status_code == 200
    payload = result.json()
    assert payload["analyzed"] is True
    assert payload["findings_created"] == 1
    assert payload["autonomous_production_changes"] is False
    history = client.get("/api/ai-command-center/findings")
    assert history.status_code == 200
    assert len(history.json()["findings"]) == 1
    assert history.json()["findings"][0]["target_key"] == "dependent-module"


def test_owner_dashboard_route_is_served(owner_client):
    client, _, _ = owner_client
    response = client.get("/owner-center")
    assert response.status_code == 200
    assert 'id="setModuleStatus"' in response.text
    assert 'id="setEngineStatus"' in response.text
