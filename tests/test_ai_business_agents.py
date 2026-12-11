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
