from app.operations_contracts import operation_event_envelope, validate_operation_event


def test_operation_event_envelope_is_versioned_tenant_scoped_and_idempotent():
    first = operation_event_envelope(
        tenant_id=7,
        event_type="sales.order_created",
        source_ref="ORDER-42",
        payload={"order_id": "ORDER-42"},
        idempotency_key="request-42",
        occurred_at="2026-12-27T00:00:00+00:00",
    )
    retry = operation_event_envelope(
        tenant_id=7,
        event_type="sales.order_created",
        source_ref="ORDER-42",
        payload={"order_id": "ORDER-42"},
        idempotency_key="request-42",
        occurred_at="2026-12-27T00:00:00+00:00",
    )
    other_tenant = operation_event_envelope(
        tenant_id=8,
        event_type="sales.order_created",
        source_ref="ORDER-42",
        payload={"order_id": "ORDER-42"},
        idempotency_key="request-42",
        occurred_at="2026-12-27T00:00:00+00:00",
    )

    assert first["schema_version"] == 1
    assert first["tenant_id"] == 7
    assert first["event_id"] == retry["event_id"]
    assert first == retry
    assert first["event_id"] != other_tenant["event_id"]


def test_operation_event_validation_rejects_unknown_events_and_invalid_envelopes():
    valid = {
        "schema_version": 1,
        "tenant_id": 7,
        "event_type": "sales.order_created",
        "event_id": "evt-1",
        "occurred_at": "2026-12-27T00:00:00+00:00",
        "source_ref": "ORDER-42",
        "payload": {"order_id": "ORDER-42"},
        "idempotency_key": "request-42",
    }
    assert validate_operation_event(valid) == valid

    invalid_cases = [
        {**valid, "event_type": "accounting.payment_due"},
        {**valid, "tenant_id": 0},
        {**valid, "schema_version": 99},
        {**valid, "payload": ["not", "an", "object"]},
        {**valid, "idempotency_key": ""},
    ]
    for candidate in invalid_cases:
        try:
            validate_operation_event(candidate)
        except (TypeError, ValueError):
            continue
        raise AssertionError(f"invalid event was accepted: {candidate!r}")
