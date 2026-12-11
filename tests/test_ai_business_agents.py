import os
import uuid

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def account(label):
    suffix = f"{os.getpid()}-{label}-{uuid.uuid4().hex[:8]}"
    response = client.post("/api/register", json={
        "company_name": "BI " + suffix,
        "industry": "distribution",
        "email": "bi-" + suffix + "@example.com",
        "password": "secure-business-agent-test-password",
    })
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_business_agent_registry_exposes_specialist_agents_and_safety_contract():
    headers = account("registry")
    response = client.get("/api/ai/agents", headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    by_id = {agent["id"]: agent for agent in payload["agents"]}
    expected = {
        "retention",
        "procurement_intelligence",
        "demand_forecasting",
        "supplier_intelligence",
        "sales_growth",
        "customer_segmentation",
        "pricing_intelligence",
        "campaign_optimization",
        "returns_analysis",
        "discovery",
        "qualification",
        "outreach",
        "offer",
        "market_intelligence",
        "lead_enrichment",
        "campaign_strategy",
        "content_studio",
        "channel_orchestrator",
        "marketing_attribution",
    }
    assert expected <= set(by_id)
    assert payload["separate_from_ARIANA"] is True
    assert payload["external_side_effects_require_integrations"] is True
    for agent_id in expected:
        assert by_id[agent_id]["inputs"]
        assert by_id[agent_id]["outputs"]
        assert by_id[agent_id]["autonomy"]


def test_agent_evaluations_are_tenant_scoped_and_auditable():
    owner, other = account("evaluation-owner"), account("evaluation-other")
    payload = {
        "agent_id": "demand_forecasting",
        "metric": "forecast_error",
        "expected_value": "100",
        "observed_value": "112",
        "score": 0.88,
        "notes": "evaluation fixture",
    }
    created = client.post("/api/ai/agent-evaluations", headers=owner, json=payload)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["agent_id"] == "demand_forecasting"
    assert item["score"] == 0.88
    assert item["training_data"] is False

    own = client.get("/api/ai/agent-evaluations", headers=owner)
    foreign = client.get("/api/ai/agent-evaluations", headers=other)
    assert own.status_code == 200
    assert len(own.json()["items"]) == 1
    assert foreign.status_code == 200
    assert foreign.json()["items"] == []


def test_agent_evaluation_rejects_unknown_agents_and_invalid_scores():
    headers = account("evaluation-validation")
    unknown = client.post("/api/ai/agent-evaluations", headers=headers, json={
        "agent_id": "unknown_agent",
        "metric": "quality",
        "expected_value": "x",
        "observed_value": "y",
        "score": 0.5,
    })
    assert unknown.status_code == 422

    invalid_score = client.post("/api/ai/agent-evaluations", headers=headers, json={
        "agent_id": "retention",
        "metric": "quality",
        "expected_value": "x",
        "observed_value": "y",
        "score": 1.5,
    })
    assert invalid_score.status_code == 422


def test_lead_generation_and_marketing_agents_are_specialized_and_consent_gated():
    headers = account("lead-marketing")
    response = client.get("/api/ai/agents", headers=headers)
    assert response.status_code == 200, response.text
    by_id = {agent["id"]: agent for agent in response.json()["agents"]}

    # Preserve the original lead-to-sale agents; upgrades must not replace their IDs.
    for agent_id in ("discovery", "qualification", "outreach", "offer"):
        assert agent_id in by_id
        assert by_id[agent_id]["inputs"]
        assert by_id[agent_id]["outputs"]

    assert "consent_and_channel_preferences" in by_id["outreach"]["inputs"]
    assert "consent_and_opt_out_enforced_before_every_send" == by_id["outreach"]["data_policy"]
    assert "campaign_activation" in by_id["campaign_strategy"]["approval_required"]
    assert "bulk_send" in by_id["channel_orchestrator"]["approval_required"]
    assert "public_or_licensed_sources_only" == by_id["market_intelligence"]["data_policy"]
    assert "no_revenue_attribution_without_verified_order_and_method_disclosure" == by_id["marketing_attribution"]["data_policy"]
