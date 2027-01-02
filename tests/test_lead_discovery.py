import uuid
from fastapi.testclient import TestClient
from app.main import app, db
from app.lead_discovery_migration import apply_lead_discovery_migration

def make_account():
    with db() as connection:
        apply_lead_discovery_migration(connection)
    c=TestClient(app); s=uuid.uuid4().hex[:10]
    r=c.post("/api/register",json={"company_name":"Prospect "+s,"industry":"distribution","email":"prospect-"+s+"@example.com","password":"test-password-2026"})
    assert r.status_code==200,r.text
    return c,{"Authorization":"Bearer "+r.json()["token"]}

def test_text_source_generates_customer_and_supplier_queries(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY",raising=False)
    c,h=make_account()
    r=c.post("/api/lead-discovery/run",headers=h,json={
        "sources":[{"kind":"text","label":"کاتالوگ","content":"We manufacture industrial pumps, valves and water treatment equipment for distributors."}],
        "goal":"both","industry":"industrial equipment","markets":["Germany","Turkey"],"keywords":["pump","valve"],"limit":10
    })
    assert r.status_code==200,r.text
    d=r.json()
    assert d["provider"]=="query_generation_only"
    assert d["search_configured"] is False
    assert d["result_count"]==0
    assert any(q["type"]=="customers" for q in d["queries"])
    assert any(q["type"]=="suppliers" for q in d["queries"])
    assert d["run_id"]>0

def test_discovered_leads_are_tenant_isolated(monkeypatch):
    import app.lead_discovery as discovery
    monkeypatch.setenv("TAVILY_API_KEY","test-key")
    monkeypatch.setattr(discovery,"_search_tavily",lambda query,limit:[{"name":"Example Wholesale","url":"https://example.org/business","summary":"Public business listing","source":"web_search","score":0.91}])
    c,a=make_account(); _,b=make_account()
    r=c.post("/api/lead-discovery/run",headers=a,json={
        "sources":[{"kind":"text","label":"profile","content":"Wholesale coffee beans and espresso machines"}],
        "goal":"customers","industry":"coffee wholesale","limit":5
    })
    assert r.status_code==200,r.text
    assert r.json()["result_count"]==1
    assert len(c.get("/api/lead-discovery/leads",headers=a).json())==1
    assert c.get("/api/lead-discovery/leads",headers=b).json()==[]
    lead_id=r.json()["results"][0]["id"]
    changed=c.patch(f"/api/lead-discovery/leads/{lead_id}",headers=a,json={"status":"qualified"})
    assert changed.status_code==200,changed.text
    shared=c.get("/api/prospecting/business-leads?status=qualified",headers=a).json()
    assert shared["total"]==1 and shared["items"][0]["website"]=="https://example.org/business"
    assert c.get("/api/prospecting/business-leads?status=qualified",headers=b).json()["total"]==0

def test_public_url_validation_rejects_private_hosts(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY",raising=False)
    c,h=make_account()
    r=c.post("/api/lead-discovery/run",headers=h,json={
        "sources":[{"kind":"website","url":"http://127.0.0.1/admin"}],"goal":"both"
    })
    assert r.status_code==422,r.text


def test_ideal_customer_profile_is_tenant_scoped_and_leads_are_explainably_scored(monkeypatch):
    import app.lead_discovery as discovery
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(discovery, "_search_tavily", lambda query, limit: [
        {"name": "Berlin Industrial Pump Distributor", "url": "https://berlin-pumps.example/business",
         "summary": "Wholesale industrial pumps and water treatment equipment for distributors in Germany.",
         "source": "web_search", "score": 0.91},
        {"name": "Pet Grooming Studio", "url": "https://pet-grooming.example/about",
         "summary": "Pet grooming and pet accessories for local customers.",
         "source": "web_search", "score": 0.77},
    ])
    client, owner = make_account()
    _, other_tenant = make_account()
    run = client.post("/api/lead-discovery/run", headers=owner, json={
        "sources": [{"kind": "text", "label": "company", "content": "Industrial pumps and water treatment equipment"}],
        "goal": "customers", "industry": "industrial equipment", "limit": 10
    })
    assert run.status_code == 200, run.text
    profile = client.put("/api/lead-discovery/profile", headers=owner, json={
        "industry": "industrial equipment",
        "markets": ["Germany"],
        "keywords": ["industrial pumps", "water treatment", "distributor"],
        "target_types": ["customers"]
    })
    assert profile.status_code == 200, profile.text
    assert profile.json()["version"] == 1

    score = client.post("/api/lead-discovery/score", headers=owner, json={})
    assert score.status_code == 200, score.text
    results = score.json()["results"]
    assert len(results) == 2
    assert results[0]["name"] == "Berlin Industrial Pump Distributor"
    assert results[0]["fit_score"] > results[1]["fit_score"]
    assert results[0]["score_band"] == "high"
    assert results[0]["explanation"]["matched_keywords"]
    assert results[0]["profile_version"] == 1

    own_profile = client.get("/api/lead-discovery/profile", headers=owner)
    other_profile = client.get("/api/lead-discovery/profile", headers=other_tenant)
    assert own_profile.json()["configured"] is True
    assert other_profile.json()["configured"] is False
    other_score = client.post("/api/lead-discovery/score", headers=other_tenant, json={})
    assert other_score.status_code == 409


def test_lead_scoring_requires_profile_and_rejects_empty_profile(monkeypatch):
    client, owner = make_account()
    missing = client.post("/api/lead-discovery/score", headers=owner, json={})
    assert missing.status_code == 409
    invalid = client.put("/api/lead-discovery/profile", headers=owner, json={
        "industry": "", "markets": [], "keywords": [], "target_types": []
    })
    assert invalid.status_code == 422


def test_normalize_match_text_preserves_unicode_words_and_separates_punctuation():
    from app.lead_discovery import _normalize_match_text

    assert _normalize_match_text("  Industrial-Pumps / آب  ") == "industrial pumps آب"


def test_lead_discovery_scoring_migration_is_versioned_and_idempotent(tmp_path):
    import sqlite3
    connection = sqlite3.connect(tmp_path / "migration.sqlite")
    connection.row_factory = sqlite3.Row
    assert apply_lead_discovery_migration(connection) is True
    assert apply_lead_discovery_migration(connection) is False
    versions = connection.execute(
        "SELECT version FROM leadora_schema_migrations WHERE version='20261211_lead_discovery_scoring_v1'"
    ).fetchall()
    assert len(versions) == 1
    assert connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lead_discovery_profiles'").fetchone()
    assert connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='discovered_lead_scores'").fetchone()
    connection.close()


def test_http_connection_uses_the_ip_that_was_validated(monkeypatch):
    import socket
    import app.lead_discovery as discovery

    calls = []
    class DummySocket:
        def close(self):
            pass

    def fake_create_connection(address, timeout=None, source_address=None):
        calls.append(address)
        return DummySocket()

    monkeypatch.setattr(discovery.socket, "create_connection", fake_create_connection)
    connection = discovery._PinnedHTTPConnection("example.org", 80, "93.184.216.34", timeout=3)
    connection.connect()
    assert calls == [("93.184.216.34", 80)]


def test_https_connection_uses_validated_ip_and_original_hostname_for_tls(monkeypatch):
    import app.lead_discovery as discovery

    calls = []
    class DummySocket:
        pass
    class DummyContext:
        def wrap_socket(self, sock, server_hostname):
            calls.append(("tls", server_hostname))
            return sock

    def fake_create_connection(address, timeout=None, source_address=None):
        calls.append(("tcp", address))
        return DummySocket()

    monkeypatch.setattr(discovery.socket, "create_connection", fake_create_connection)
    connection = discovery._PinnedHTTPSConnection(
        "example.org", 443, "93.184.216.34", timeout=3, context=DummyContext()
    )
    connection.connect()
    assert calls == [("tcp", ("93.184.216.34", 443)), ("tls", "example.org")]
