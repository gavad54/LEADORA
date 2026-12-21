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
        conn.execute("INSERT INTO users(id,tenant_id,email,salt,password_hash) VALUES(9001,1,'owner-one@example.com','salt','hash')")
        conn.execute("INSERT INTO users(id,tenant_id,email,salt,password_hash) VALUES(9002,1,'auditor-one@example.com','salt','hash')")
        conn.execute("INSERT INTO users(id,tenant_id,email,salt,password_hash) VALUES(9003,2,'owner-two@example.com','salt','hash')")
    from app.owner_center_migration import apply_owner_center_migration
    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        apply_owner_center_migration(conn)
        set_owner_membership(conn, 1, 9001, "owner", "active")
    user = {"id": 9001, "tenant_id": 1}
    main.app.dependency_overrides[main.user_from_header] = lambda: user
    client = TestClient(main.app)
    yield client, main, user
    main.app.dependency_overrides.clear()


def test_owner_profile_requires_product_tenant_membership(owner_client, monkeypatch):
    client, main, user = owner_client
    response = client.get("/api/owner-center/profile")
    assert response.status_code == 200
    assert response.json()["product"] == "LEADORA"
    assert response.json()["tenant_id"] == 1

    monkeypatch.setenv("LEADORA_OWNER_USER_IDS", "9002")
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9002, "tenant_id": 1}
    globally_allowlisted = client.get("/api/owner-center/profile")
    assert globally_allowlisted.status_code == 403

    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9003, "tenant_id": 2}
    wrong_tenant = client.get("/api/owner-center/profile")
    assert wrong_tenant.status_code == 403


def test_auditor_role_is_read_only_in_owner_center(owner_client):
    client, main, _ = owner_client
    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        set_owner_membership(conn, 1, 9002, "auditor", "active")
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9002, "tenant_id": 1}

    profile = client.get("/api/owner-center/profile")
    assert profile.status_code == 200
    assert profile.json()["role"] == "auditor"
    assert "audit.read" in profile.json()["capabilities"]
    assert "modules.manage" not in profile.json()["capabilities"]

    assert client.get("/api/owner-center/modules").status_code == 200
    assert client.get("/api/owner-center/revenue-engines").status_code == 200
    assert client.get("/api/owner-center/audit").status_code == 200
    assert client.get("/api/ai-command-center/findings").status_code == 200

    create_module = client.post("/api/owner-center/modules", json={
        "module_key": "auditor-write-test",
        "name": "نباید ثبت شود",
        "dependencies": []
    })
    assert create_module.status_code == 403

    analysis = client.post("/api/ai-command-center/analyze", json={})
    assert analysis.status_code == 403


def test_suspended_owner_membership_is_denied(owner_client):
    client, main, _ = owner_client
    with main.db() as conn:
        conn.execute(
            "UPDATE owner_center_memberships SET status='suspended' WHERE tenant_id=1 AND user_id=9001"
        )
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


def test_module_activation_requires_all_dependencies_to_be_enabled(owner_client):
    client, _, _ = owner_client
    parent = client.post("/api/owner-center/modules", json={
        "module_key": "base-catalog",
        "name": "کاتالوگ پایه",
        "dependencies": []
    })
    child = client.post("/api/owner-center/modules", json={
        "module_key": "sales-dashboard",
        "name": "داشبورد فروش",
        "dependencies": ["base-catalog"]
    })
    assert parent.status_code == 200
    assert child.status_code == 200

    blocked = client.patch("/api/owner-center/modules/sales-dashboard", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert blocked.status_code == 409
    assert "فعال‌نشده" in blocked.json()["detail"]
    assert client.get("/api/owner-center/modules").json()["modules"][0]["status"] == "draft"

    parent_enabled = client.patch("/api/owner-center/modules/base-catalog", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert parent_enabled.status_code == 200
    child_enabled = client.patch("/api/owner-center/modules/sales-dashboard", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert child_enabled.status_code == 200
    assert child_enabled.json()["module"]["status"] == "enabled"


def test_revenue_engine_activation_requires_linked_modules_to_be_enabled(owner_client):
    client, _, _ = owner_client
    module = client.post("/api/owner-center/modules", json={
        "module_key": "customer-insights",
        "name": "بینش مشتری",
        "dependencies": []
    })
    assert module.status_code == 200
    engine = client.post("/api/owner-center/revenue-engines", json={
        "engine_key": "insights-subscription",
        "name": "اشتراک بینش مشتری",
        "revenue_model": "subscription",
        "pricing_unit": "month",
        "linked_modules": ["customer-insights"]
    })
    assert engine.status_code == 200

    blocked = client.patch("/api/owner-center/revenue-engines/insights-subscription", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert blocked.status_code == 409
    assert "فعال‌نشده" in blocked.json()["detail"]

    module_enabled = client.patch("/api/owner-center/modules/customer-insights", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert module_enabled.status_code == 200
    engine_enabled = client.patch("/api/owner-center/revenue-engines/insights-subscription", json={
        "status": "enabled",
        "owner_approved": True
    })
    assert engine_enabled.status_code == 200
    assert engine_enabled.json()["revenue_engine"]["status"] == "enabled"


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
    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        set_owner_membership(conn, 2, 9003, "owner", "active")
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9003, "tenant_id": 2}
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


def test_owner_dashboard_marks_mutation_controls_for_role_based_visibility(owner_client):
    client, _, _ = owner_client
    response = client.get("/owner-center")
    assert response.status_code == 200
    assert response.text.count("data-write-only") >= 8
    assert "دسترسی مشاهده‌گر فعال است" in response.text


def test_owner_dashboard_route_is_served(owner_client):
    client, _, _ = owner_client
    response = client.get("/owner-center")
    assert response.status_code == 200
    assert 'id="setModuleStatus"' in response.text
    assert 'id="setEngineStatus"' in response.text

def test_owner_audit_is_tenant_scoped_and_records_revenue_lifecycle(owner_client):
    client, main, _ = owner_client
    module = client.post("/api/owner-center/modules", json={
        "module_key": "sales-insights",
        "name": "تحلیل فروش",
        "description": "گزارش‌های فروش",
        "dependencies": []
    })
    assert module.status_code == 200

    engine = client.post("/api/owner-center/revenue-engines", json={
        "engine_key": "annual-insights",
        "name": "اشتراک تحلیل سالانه",
        "revenue_model": "subscription",
        "pricing_unit": "year",
        "linked_modules": ["sales-insights"]
    })
    assert engine.status_code == 200
    assert engine.json()["revenue_engine"]["status"] == "draft"

    events = client.get("/api/owner-center/audit")
    assert events.status_code == 200
    actions = [event["action"] for event in events.json()["events"]]
    assert "module.created" in actions
    assert "revenue.created" in actions

    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        set_owner_membership(conn, 2, 9003, "owner", "active")
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9003, "tenant_id": 2}
    other_tenant_events = client.get("/api/owner-center/audit")
    assert other_tenant_events.status_code == 200
    assert other_tenant_events.json()["events"] == []


def test_module_status_change_is_audited_and_missing_module_is_not_created(owner_client):
    client, _, _ = owner_client
    missing = client.patch("/api/owner-center/modules/not-present", json={
        "status": "suspended"
    })
    assert missing.status_code == 404

    created = client.post("/api/owner-center/modules", json={
        "module_key": "audit-target",
        "name": "هدف ممیزی",
        "dependencies": []
    })
    assert created.status_code == 200
    changed = client.patch("/api/owner-center/modules/audit-target", json={
        "status": "suspended"
    })
    assert changed.status_code == 200
    assert changed.json()["module"]["status"] == "suspended"

    events = client.get("/api/owner-center/audit").json()["events"]
    assert any(event["action"] == "module.suspended" and event["target_key"] == "audit-target" for event in events)



def test_owner_center_schema_requires_explicit_versioned_migration(tmp_path, monkeypatch):
    from app import main
    from app.owner_center_migration import apply_owner_center_migration

    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "migration-gate.db"))
    main.init_db()
    with main.db() as conn:
        before = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='owner_center_modules'").fetchone()
        assert before is None
        assert apply_owner_center_migration(conn) is True
        assert apply_owner_center_migration(conn) is False
        count = conn.execute("SELECT COUNT(*) FROM leadora_schema_migrations WHERE version='20261204_owner_center_v1'").fetchone()[0]
        assert count == 1
        after = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='owner_center_modules'").fetchone()
        assert after is not None


def test_owner_center_reuses_workspace_session_and_is_mobile_ready(owner_client):
    client, _, _ = owner_client
    response = client.get("/owner-center")
    assert response.status_code == 200
    assert "localStorage.getItem('leadora_token')" in response.text
    assert "href=\"/\"" in response.text
    assert "@media" in response.text


def test_workspace_links_to_owner_center_on_desktop_and_mobile(owner_client):
    client, _, _ = owner_client
    response = client.get("/")
    assert response.status_code == 200
    assert 'location.href=\'/owner-center\'' in response.text
    assert 'href=\'/owner-center\'' in response.text


def test_ai_analysis_reports_registered_but_inactive_dependencies(owner_client):
    client, _, _ = owner_client
    base = client.post("/api/owner-center/modules", json={
        "module_key": "inactive-base",
        "name": "ماژول پایه غیرفعال",
        "dependencies": []
    })
    dependent = client.post("/api/owner-center/modules", json={
        "module_key": "dependent-on-inactive",
        "name": "ماژول وابسته",
        "dependencies": ["inactive-base"]
    })
    engine = client.post("/api/owner-center/revenue-engines", json={
        "engine_key": "inactive-module-revenue",
        "name": "موتور متصل به ماژول غیرفعال",
        "revenue_model": "subscription",
        "pricing_unit": "month",
        "linked_modules": ["inactive-base"]
    })
    assert base.status_code == dependent.status_code == engine.status_code == 200

    analysis = client.post("/api/ai-command-center/analyze", json={})
    assert analysis.status_code == 200, analysis.text
    findings = analysis.json()["findings"]
    assert len(findings) == 2
    assert any(
        item["category"] == "dependency"
        and item["target"] == "dependent-on-inactive"
        and "فعال نیست" in item["root_cause"]
        for item in findings
    )
    assert any(
        item["category"] == "revenue_dependency"
        and item["target"] == "inactive-module-revenue"
        and "فعال نیست" in item["root_cause"]
        for item in findings
    )

def test_owner_center_migration_rolls_back_schema_and_ledger_on_failure(tmp_path, monkeypatch):
    import sqlite3
    from app import owner_center_migration

    migration_file = tmp_path / "broken.sql"
    migration_file.write_text(
        "CREATE TABLE migration_partial_artifact(id INTEGER PRIMARY KEY);\\n"
        "THIS IS NOT VALID SQL;\\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        owner_center_migration,
        "MIGRATIONS",
        (("test_broken_migration_v1", migration_file),),
    )
    connection = sqlite3.connect(":memory:")
    with pytest.raises(sqlite3.OperationalError):
        owner_center_migration.apply_owner_center_migration(connection)

    artifact = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='migration_partial_artifact'"
    ).fetchone()
    applied = connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version='test_broken_migration_v1'"
    ).fetchone()
    assert artifact is None
    assert applied is None
    connection.close()


def test_owner_center_migration_records_every_version_once(tmp_path, monkeypatch):
    import sqlite3
    from app.owner_center_migration import apply_owner_center_migration

    connection = sqlite3.connect(":memory:")
    assert apply_owner_center_migration(connection) is True
    assert apply_owner_center_migration(connection) is False
    versions = connection.execute(
        "SELECT version FROM leadora_schema_migrations ORDER BY version"
    ).fetchall()
    assert [row[0] for row in versions] == [
        "20261204_owner_center_v1",
        "20261204_owner_membership_v1",
    ]
    connection.close()

def test_owner_membership_rejects_user_from_different_tenant(owner_client):
    _, main, _ = owner_client
    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        with pytest.raises(ValueError, match="user_not_in_tenant"):
            set_owner_membership(conn, 2, 9001, "owner", "active")



def test_evaluation_profile_is_owner_configurable_tenant_scoped_and_audited(owner_client):
    client, main, _ = owner_client
    from app.ai_command_center_migration import apply_ai_command_center_migration
    with main.db() as conn:
        apply_ai_command_center_migration(conn)
    defaults = client.get("/api/ai/evaluations/profile")
    assert defaults.status_code == 200
    assert defaults.json()["configured"] is False
    assert defaults.json()["defaults_are_proposed"] is True
    assert sum(defaults.json()["weights"].values()) == 100

    weights = {
        "purchase_value_trend": 20,
        "loyalty": 15,
        "satisfaction_feedback": 15,
        "interaction": 10,
        "operational_cooperation": 15,
        "need_product_fit": 10,
        "development_opportunity": 15,
    }
    updated = client.put("/api/ai/evaluations/profile", json={
        "weights": weights, "band_thresholds": [92, 82, 72, 52]
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 1
    assert updated.json()["weights"] == weights

    reloaded = client.get("/api/ai/evaluations/profile")
    assert reloaded.status_code == 200
    assert reloaded.json()["configured"] is True
    assert reloaded.json()["version"] == 1
    assert reloaded.json()["band_thresholds"] == [92, 82, 72, 52]

    with main.db() as conn:
        event = conn.execute(
            "SELECT event_type,detail_json FROM ai_audit_events "
            "WHERE tenant_id=1 AND event_type='evaluation.profile.updated' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert event is not None
        assert '"version": 1' in event["detail_json"]

    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9003, "tenant_id": 2}
    foreign = client.get("/api/ai/evaluations/profile")
    assert foreign.status_code == 200
    assert foreign.json()["configured"] is False


def test_evaluation_profile_requires_owner_admin_and_valid_weights(owner_client):
    client, main, _ = owner_client
    from app.ai_command_center_migration import apply_ai_command_center_migration
    with main.db() as conn:
        apply_ai_command_center_migration(conn)
    from app.owner_membership import set_owner_membership
    with main.db() as conn:
        set_owner_membership(conn, 1, 9002, "auditor", "active")
    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9002, "tenant_id": 1}
    denied = client.put("/api/ai/evaluations/profile", json={
        "weights": {
            "purchase_value_trend": 20, "loyalty": 15, "satisfaction_feedback": 15,
            "interaction": 10, "operational_cooperation": 15, "need_product_fit": 10,
            "development_opportunity": 15
        }
    })
    assert denied.status_code == 403

    main.app.dependency_overrides[main.user_from_header] = lambda: {"id": 9001, "tenant_id": 1}
    invalid = client.put("/api/ai/evaluations/profile", json={
        "weights": {
            "purchase_value_trend": 20, "loyalty": 15, "satisfaction_feedback": 15,
            "interaction": 10, "operational_cooperation": 15, "need_product_fit": 10,
            "development_opportunity": 10
        }
    })
    assert invalid.status_code == 422
