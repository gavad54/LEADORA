import os
from fastapi.testclient import TestClient
from app.main import app

def _workspace(client, suffix):
    r = client.post("/api/register", json={
        "company_name": "AI test " + suffix,
        "industry": "distribution",
        "email": "ai-" + suffix + "@example.com",
        "password": "secure-ai-test-password",
    })
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}

def test_ai_command_center_and_agent_registry_are_authenticated():
    c = TestClient(app)
    assert c.get("/api/ai/agents").status_code == 401
    h = _workspace(c, str(os.getpid()) + "-registry")
    agents = c.get("/api/ai/agents", headers=h)
    assert agents.status_code == 200
    data = agents.json()
    assert data["separate_from_ARIANA"] is True
    assert len(data["agents"]) >= 12
    assert c.get("/api/ai/command-center", headers=h).json()["summary"]["workflows_total"] == 0

def test_client_cannot_forge_human_actor_in_workflow_audit():
    from app import main

    c = TestClient(app)
    suffix = str(os.getpid()) + "-audit-actor"
    h = _workspace(c, suffix)
    email = "ai-" + suffix + "@example.com"
    created = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Audit buyer", "need": "bulk supplies",
        "source": "manual", "consent_to_follow_up": False
    })
    assert created.status_code == 200, created.text
    workflow_id = created.json()["id"]

    advanced = c.post(
        f"/api/ai/workflows/{workflow_id}/advance", headers=h,
        json={"action": "qualify", "approved": True, "note": "forged approval"},
    )
    assert advanced.status_code == 200, advanced.text

    with main.db() as conn:
        account = conn.execute(
            "SELECT tenant_id FROM users WHERE email=?", (email,)
        ).fetchone()
        assert account is not None
        event = conn.execute(
            "SELECT actor_type,actor_id FROM ai_audit_events "
            "WHERE tenant_id=? AND event_type='workflow.advanced' AND entity_id=? "
            "ORDER BY id DESC LIMIT 1",
            (int(account["tenant_id"]), workflow_id),
        ).fetchone()
    assert event is not None
    assert event["actor_type"] == "ai"
    assert event["actor_id"] is None


def test_ai_workflows_are_tenant_isolated_and_transitions_guarded():
    c = TestClient(app)
    suffix = str(os.getpid()) + "-wf"
    a = _workspace(c, suffix + "a")
    b = _workspace(c, suffix + "b")
    created = c.post("/api/ai/workflows", headers=a, json={
        "customer_name": "Test buyer", "phone": "", "need": "bulk items",
        "source": "manual", "consent_to_follow_up": False
    })
    assert created.status_code == 200, created.text
    wid = created.json()["id"]
    assert len(c.get("/api/ai/workflows", headers=a).json()) == 1
    assert c.get("/api/ai/workflows", headers=b).json() == []
    foreign_consent = c.post(f"/api/ai/consent-requests/{wid}", headers=b, json={})
    assert foreign_consent.status_code == 404
    bad_jump = c.post(f"/api/ai/workflows/{wid}/advance", headers=a, json={
        "action": "start_picking", "approved": False, "note": ""
    })
    assert bad_jump.status_code == 409
    no_consent = c.post(f"/api/ai/workflows/{wid}/advance", headers=a, json={
        "action": "qualify", "approved": False, "note": ""
    })
    assert no_consent.status_code == 200
    contact = c.post(f"/api/ai/workflows/{wid}/advance", headers=a, json={
        "action": "draft_contact", "approved": False, "note": ""
    })
    assert contact.status_code == 409
    assert c.post(f"/api/ai/workflows/{wid}/advance", headers=b, json={
        "action": "qualify", "approved": False, "note": ""
    }).status_code == 404

def test_customer_chat_persists_history_and_flags_handoff(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-chat")
    r = c.post("/api/ai/chat", headers=h, json={
        "message": "قیمت این کالا چنده؟", "customer_name": "خریدار",
        "channel": "test", "consent_to_follow_up": True
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["intent"] == "pricing"
    assert data["automation"]["live_llm"] is False
    assert data["automation"]["consent_to_follow_up"] is False
    history = c.get(f"/api/ai/chat/{data['conversation_id']}", headers=h)
    assert history.status_code == 200
    assert len(history.json()["messages"]) == 2
    complaint = c.post("/api/ai/chat", headers=h, json={"message": "شکایت دارم"})
    assert complaint.json()["handoff_required"] is True
    assert c.get("/api/ai/approvals", headers=h).json()

def test_command_center_page_is_served():
    c = TestClient(app)
    r = c.get("/ai-command-center")
    assert r.status_code == 200
    assert "فرماندهی هوشمند LEADORA" in r.text


def test_orchestrator_runs_safe_tasks_and_blocks_missing_consent():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-orchestrator")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Prospect", "need": "bulk order", "source": "manual",
        "consent_to_follow_up": False
    })
    assert wf.status_code == 200, wf.text
    run = c.post("/api/ai/orchestrate", headers=h)
    assert run.status_code == 200, run.text
    assert run.json()["created_tasks"] == 1
    tasks = c.get("/api/ai/tasks", headers=h)
    assert tasks.status_code == 200
    assert tasks.json()[0]["task_type"] == "qualify"
    assert tasks.json()[0]["status"] == "completed"
    second = c.post("/api/ai/orchestrate", headers=h)
    assert second.status_code == 200, second.text
    tasks = c.get("/api/ai/tasks", headers=h).json()
    draft = next(x for x in tasks if x["task_type"] == "draft_contact")
    assert draft["status"] == "blocked"
    assert "رضایت" in draft["output"]["reason"]


def test_lead_scoring_is_explainable_and_returns_targeted_questions():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-lead-score")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Prospect", "phone": "", "need": "", "source": "manual",
        "consent_to_follow_up": False
    })
    assert wf.status_code == 200, wf.text
    run = c.post("/api/ai/orchestrate", headers=h)
    assert run.status_code == 200, run.text
    tasks = c.get("/api/ai/tasks", headers=h).json()
    qualification = next(x for x in tasks if x["task_type"] == "qualify")
    out = qualification["output"]
    assert out["score_method"] == "explainable_rules_v1"
    assert out["lead_score"] == 10
    assert out["tier"] == "needs_enrichment"
    assert any("چه کالا" in q for q in out["targeted_questions"])
    assert any("رضایت" in q for q in out["targeted_questions"])
    assert qualification["status"] == "completed"


def test_complete_lead_gets_high_score_with_factor_breakdown():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-lead-score-full")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Qualified Buyer", "phone": "+49123456789",
        "need": "Bulk order of packaging materials for next month",
        "source": "referral", "consent_to_follow_up": True
    })
    assert wf.status_code == 200, wf.text
    run = c.post("/api/ai/orchestrate", headers=h)
    assert run.status_code == 200, run.text
    tasks = c.get("/api/ai/tasks", headers=h).json()
    out = next(x for x in tasks if x["task_type"] == "qualify")["output"]
    assert out["lead_score"] == 80
    assert out["tier"] == "hot"
    assert len(out["factors"]) >= 5
    assert any("رضایت" in q for q in out["targeted_questions"])
    assert wf.json()["id"]

def test_discovery_ingest_deduplicates_same_phone_within_tenant():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-discovery-dedupe")
    payload = {
        "customer_name": "Buyer One", "phone": "+49 170 1234567",
        "need": "bulk packaging", "source": "website", "consent_to_follow_up": True
    }
    first = c.post("/api/ai/discovery/ingest", headers=h, json=payload)
    assert first.status_code == 200, first.text
    second = c.post("/api/ai/discovery/ingest", headers=h, json={
        **payload, "customer_name": "Buyer One Updated", "need": "bulk packaging for next month"
    })
    assert second.status_code == 200, second.text
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["created"] is False
    assert second.json()["duplicate_detected"] is True
    workflows = c.get("/api/ai/workflows", headers=h).json()
    assert len(workflows) == 1
    assert workflows[0]["need"] == "bulk packaging for next month"


def test_followup_requires_customer_decision_via_one_time_token():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-followup")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Consent Buyer", "phone": "+4912345", "need": "packaging",
        "source": "website", "consent_to_follow_up": True
    })
    assert wf.status_code == 200, wf.text
    wid = wf.json()["id"]
    assert c.get("/api/ai/workflows", headers=h).json()[0]["consent_to_follow_up"] is False
    denied = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert denied.status_code == 409

    # A staff member cannot self-assert consent through lead ingestion either.
    c.post("/api/ai/discovery/ingest", headers=h, json={
        "customer_name": "Consent Buyer", "phone": "+4912345", "need": "packaging",
        "source": "website", "consent_to_follow_up": True
    })
    assert c.get("/api/ai/workflows", headers=h).json()[0]["consent_to_follow_up"] is False

    stale_request = c.post(f"/api/ai/consent-requests/{wid}", headers=h)
    assert stale_request.status_code == 200, stale_request.text
    stale_token = stale_request.json()["consent_token"]
    request = c.post(f"/api/ai/consent-requests/{wid}", headers=h)
    assert request.status_code == 200, request.text
    token = request.json()["consent_token"]
    assert request.json()["consent_url"] == "/ai/consent#" + token
    consent_page = c.get("/ai/consent")
    assert consent_page.status_code == 200
    assert "موافقت با پیگیری" in consent_page.text
    stale = c.post("/api/public/ai/consent", json={"token": stale_token, "consent": True})
    assert stale.status_code == 409
    decision = c.post("/api/public/ai/consent", json={"token": token, "consent": True})
    assert decision.status_code == 200, decision.text
    assert decision.json()["status"] == "granted"
    assert c.get("/api/ai/workflows", headers=h).json()[0]["consent_to_follow_up"] is True

    # The token is single-use.
    reused = c.post("/api/public/ai/consent", json={"token": token, "consent": False})
    assert reused.status_code == 409

    queued = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert queued.status_code == 200, queued.text
    run = c.post("/api/ai/followups/run", headers=h)
    assert run.status_code == 200, run.text
    item = c.get("/api/ai/followups", headers=h).json()[0]
    assert item["status"] == "draft_ready"
    assert item["sent"] is False
    assert "draft" in item and item["draft"]


def test_discovery_import_cannot_grant_or_withdraw_customer_consent():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-consent-withdrawal")
    initial = c.post("/api/ai/discovery/ingest", headers=h, json={
        "customer_name": "Consent Buyer", "phone": "+49 170 7654321",
        "need": "bulk packaging", "source": "website", "consent_to_follow_up": True
    })
    assert initial.status_code == 200, initial.text
    wid = initial.json()["id"]
    assert initial.json()["consent_to_follow_up"] is False

    first_request = c.post(f"/api/ai/consent-requests/{wid}", headers=h, json={})
    token = first_request.json()["consent_token"]
    granted = c.post("/api/public/ai/consent", json={"token": token, "consent": True})
    assert granted.status_code == 200
    assert granted.json()["status"] == "granted"

    # Omitting or explicitly setting the staff/import field cannot change customer consent.
    for consent_field in ({}, {"consent_to_follow_up": False}, {"consent_to_follow_up": True}):
        payload = {
            "customer_name": "Consent Buyer", "phone": "+49 170 7654321",
            "need": "bulk packaging", "source": "website", **consent_field
        }
        imported = c.post("/api/ai/discovery/ingest", headers=h, json=payload)
        assert imported.status_code == 200, imported.text
        assert imported.json()["consent_to_follow_up"] is True

    queued = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert queued.status_code == 200, queued.text

    # Withdrawal is accepted only from the customer using a fresh one-time token.
    withdrawal_request = c.post(f"/api/ai/consent-requests/{wid}", headers=h, json={})
    withdrawal_token = withdrawal_request.json()["consent_token"]
    withdrawn = c.post("/api/public/ai/consent", json={
        "token": withdrawal_token, "consent": False
    })
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "declined"
    denied = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert denied.status_code == 409


def test_observability_is_authenticated_and_tenant_isolated():
    c = TestClient(app)
    assert c.get("/api/ai/observability").status_code == 401
    suffix = str(os.getpid()) + "-observability"
    a = _workspace(c, suffix + "a")
    b = _workspace(c, suffix + "b")
    created = c.post("/api/ai/workflows", headers=a, json={
        "customer_name": "Observed buyer", "need": "bulk supplies",
        "source": "manual", "consent_to_follow_up": False
    })
    assert created.status_code == 200, created.text
    own = c.get("/api/ai/observability", headers=a)
    other = c.get("/api/ai/observability", headers=b)
    assert own.status_code == 200, own.text
    assert other.status_code == 200, other.text
    assert own.json()["scope"] == "tenant"
    assert own.json()["workflows"]["total"] == 1
    assert other.json()["workflows"]["total"] == 0
    assert "shipping" in own.json()["integrations"]
    assert own.json()["integrations"]["shipping"] == "not_connected"


def test_unverified_external_facts_cannot_be_approved_by_owner_or_regular_user():
    from app import main
    from app.owner_center_migration import apply_owner_center_migration
    from app.owner_membership import set_owner_membership

    c = TestClient(app)
    suffix = str(os.getpid()) + "-approval-rbac"
    h = _workspace(c, suffix)
    email = "ai-" + suffix + "@example.com"
    with main.db() as conn:
        account = conn.execute(
            "SELECT id,tenant_id FROM users WHERE email=?", (email,)
        ).fetchone()
        assert account is not None
        user_id, tenant_id = int(account["id"]), int(account["tenant_id"])
        apply_owner_center_migration(conn)

    for action, expected_text in [
        ("confirm_order", "تأیید سفارش باید از خود مشتری"),
        ("start_delivery", "اتصال شرکت حمل"),
        ("mark_delivered", "مدرک تحویل"),
        ("mark_settled", "رسید معتبر"),
    ]:
        wf = c.post("/api/ai/workflows", headers=h, json={
            "customer_name": "Approval buyer", "need": "confirmed order",
            "source": "manual", "consent_to_follow_up": False
        })
        assert wf.status_code == 200, wf.text
        workflow_id = wf.json()["id"]
        stage_by_action = {
            "confirm_order": "order_pending_confirmation",
            "start_delivery": "ready_to_ship",
            "mark_delivered": "in_delivery",
            "mark_settled": "settlement_pending",
        }
        with main.db() as conn:
            conn.execute(
                "UPDATE ai_workflows SET stage=? WHERE id=? AND tenant_id=?",
                (stage_by_action[action], workflow_id, tenant_id),
            )

        # A regular tenant user cannot assert approval in the request body.
        denied = c.post(
            f"/api/ai/workflows/{workflow_id}/advance", headers=h,
            json={"action": action, "approved": True, "note": "client asserted approval"},
        )
        assert denied.status_code == 409, denied.text
        assert expected_text in denied.json()["detail"]
        with main.db() as conn:
            current = conn.execute(
                "SELECT stage FROM ai_workflows WHERE id=? AND tenant_id=?",
                (workflow_id, tenant_id),
            ).fetchone()["stage"]
            approvals = conn.execute(
                "SELECT COUNT(*) FROM ai_approvals WHERE tenant_id=? AND workflow_id=? AND action=?",
                (tenant_id, workflow_id, action),
            ).fetchone()[0]
        assert current == stage_by_action[action]
        assert approvals == 0

    # An owner is also not allowed to fabricate customer/carrier/payment evidence.
    with main.db() as conn:
        set_owner_membership(conn, tenant_id, user_id, "owner", "active")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Owner buyer", "need": "confirmed order",
        "source": "manual", "consent_to_follow_up": False
    })
    workflow_id = wf.json()["id"]
    with main.db() as conn:
        conn.execute(
            "UPDATE ai_workflows SET stage='order_pending_confirmation' WHERE id=? AND tenant_id=?",
            (workflow_id, tenant_id),
        )
    owner_attempt = c.post(
        f"/api/ai/workflows/{workflow_id}/advance", headers=h,
        json={"action": "confirm_order", "approved": True, "note": "owner approved"},
    )
    assert owner_attempt.status_code == 409, owner_attempt.text
    with main.db() as conn:
        stage = conn.execute(
            "SELECT stage FROM ai_workflows WHERE id=? AND tenant_id=?",
            (workflow_id, tenant_id),
        ).fetchone()["stage"]
    assert stage == "order_pending_confirmation"

    # Owner/admin membership still authorizes reviewing an internal approval request.
    with main.db() as conn:
        pending_id = conn.execute(
            "INSERT INTO ai_approvals(tenant_id,workflow_id,action,status) VALUES(?,?,?,'pending')",
            (tenant_id, workflow_id, "internal_review"),
        ).lastrowid
    allowed_decision = c.post(
        f"/api/ai/approvals/{pending_id}/decide", headers=h,
        json={"action": "decide", "approved": True, "note": "owner reviewed"},
    )
    assert allowed_decision.status_code == 200, allowed_decision.text
    assert allowed_decision.json()["status"] == "approved"


def test_existing_consent_table_migrates_to_allow_revoked_status(tmp_path):
    import sqlite3
    from app.ai_command_center import create_router

    database_path = tmp_path / "legacy-ai.sqlite"
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    connection.execute("""
        CREATE TABLE ai_consent_requests(
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            workflow_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','granted','declined')),
            expires_at TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            decided_at TEXT
        )
    """)
    connection.execute("""
        CREATE INDEX idx_ai_consent_requests_tenant_workflow
        ON ai_consent_requests(tenant_id,workflow_id,status)
    """)
    connection.execute("""
        INSERT INTO ai_consent_requests
            (tenant_id,workflow_id,token_hash,status,expires_at)
        VALUES(7,11,'legacy-token-hash','pending','2099-01-01T00:00:00+00:00')
    """)
    connection.commit()

    create_router(lambda: connection, lambda: None)
    # Re-running router initialization must not rebuild the upgraded table again.
    create_router(lambda: connection, lambda: None)

    connection.execute("""
        UPDATE ai_consent_requests
        SET status='revoked',decided_at=CURRENT_TIMESTAMP
        WHERE tenant_id=7 AND workflow_id=11
    """)
    migrated = connection.execute(
        "SELECT tenant_id,workflow_id,token_hash,status FROM ai_consent_requests"
    ).fetchone()
    schema = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='ai_consent_requests'"
    ).fetchone()["sql"]
    assert tuple(migrated) == (7, 11, "legacy-token-hash", "revoked")
    assert "'revoked'" in schema
    connection.close()

def test_customer_declining_consent_keeps_followups_blocked():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-consent-decline")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Declining Buyer", "need": "bulk packaging", "source": "website"
    })
    wid = wf.json()["id"]
    request = c.post(f"/api/ai/consent-requests/{wid}", headers=h, json={})
    token = request.json()["consent_token"]
    decision = c.post("/api/public/ai/consent", json={"token": token, "consent": False})
    assert decision.status_code == 200
    assert decision.json()["status"] == "declined"
    denied = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert denied.status_code == 409

def test_consent_withdrawal_blocks_previously_queued_followup():
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-consent-revoke-queued")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Withdraw Buyer", "need": "bulk packaging", "source": "website"
    })
    wid = wf.json()["id"]
    first = c.post(f"/api/ai/consent-requests/{wid}", headers=h, json={}).json()
    grant = c.post("/api/public/ai/consent", json={
        "token": first["consent_token"], "consent": True
    })
    assert grant.status_code == 200
    queued = c.post("/api/ai/followups", headers=h, json={
        "workflow_id": wid, "due_in_minutes": 0, "channel": "email"
    })
    assert queued.status_code == 200

    withdrawal = c.post(f"/api/ai/consent-requests/{wid}", headers=h, json={}).json()
    declined = c.post("/api/public/ai/consent", json={
        "token": withdrawal["consent_token"], "consent": False
    })
    assert declined.status_code == 200
    run = c.post("/api/ai/followups/run", headers=h)
    assert run.status_code == 200
    item = next(x for x in c.get("/api/ai/followups", headers=h).json() if x["id"] == queued.json()["id"])
    assert item["status"] == "blocked"
    assert item["sent"] is False

def test_orchestrator_does_not_duplicate_completed_terminal_tasks():
    from app import main
    c = TestClient(app)
    h = _workspace(c, str(os.getpid()) + "-terminal-task-dedupe")
    wf = c.post("/api/ai/workflows", headers=h, json={
        "customer_name": "Repeat Buyer", "need": "bulk order", "source": "manual"
    })
    wid = wf.json()["id"]
    with main.db() as conn:
        conn.execute(
            "UPDATE ai_workflows SET stage='settled',consent_to_follow_up=1 WHERE id=?",
            (wid,),
        )
    first = c.post("/api/ai/orchestrate", headers=h)
    assert first.status_code == 200
    assert first.json()["created_tasks"] == 1
    assert first.json()["results"][0]["status"] == "completed"
    second = c.post("/api/ai/orchestrate", headers=h)
    assert second.status_code == 200
    assert second.json()["created_tasks"] == 0

