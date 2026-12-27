"""Versioned, tenant-scoped event contracts for LEADORA operations.

This module is deliberately infrastructure-free: it validates event envelopes and
derives deterministic event identifiers without performing I/O or side effects.
"""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from typing import Any, Mapping


SCHEMA_VERSION = 1
_ALLOWED_EVENT_TYPES = frozenset(
    {
        "sales.order_created",
        "sales.order_updated",
        "sales.offer_created",
        "sales.offer_accepted",
        "customer.followup_scheduled",
        "customer.followup_completed",
        "supplier.observation_recorded",
        "aftersales.case_opened",
        "aftersales.case_updated",
        "production.work_order_created",
        "documents.metadata_registered",
    }
)


def _require_non_empty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _validate_timestamp(value: Any) -> str:
    timestamp = _require_non_empty_string(value, "occurred_at")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("occurred_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("occurred_at must include a timezone")
    return timestamp


def validate_operation_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize an event envelope; reject unknown/out-of-domain data."""
    if not isinstance(event, Mapping):
        raise TypeError("event must be a mapping")

    required = {
        "schema_version",
        "tenant_id",
        "event_type",
        "event_id",
        "occurred_at",
        "source_ref",
        "payload",
        "idempotency_key",
    }
    missing = required.difference(event)
    if missing:
        raise ValueError(f"missing event fields: {', '.join(sorted(missing))}")

    if type(event["schema_version"]) is not int or event["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported schema_version")
    if type(event["tenant_id"]) is not int or event["tenant_id"] <= 0:
        raise ValueError("tenant_id must be a positive integer")

    event_type = _require_non_empty_string(event["event_type"], "event_type")
    if event_type not in _ALLOWED_EVENT_TYPES:
        raise ValueError("event_type is not allowed in LEADORA operations")

    event_id = _require_non_empty_string(event["event_id"], "event_id")
    source_ref = _require_non_empty_string(event["source_ref"], "source_ref")
    idempotency_key = _require_non_empty_string(event["idempotency_key"], "idempotency_key")
    occurred_at = _validate_timestamp(event["occurred_at"])

    payload = event["payload"]
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be an object")
    # JSON round-trip rejects non-serializable values and non-finite numbers.
    try:
        normalized_payload = json.loads(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("payload must contain finite JSON-compatible values") from exc

    return {
        "schema_version": SCHEMA_VERSION,
        "tenant_id": event["tenant_id"],
        "event_type": event_type,
        "event_id": event_id,
        "occurred_at": occurred_at,
        "source_ref": source_ref,
        "payload": normalized_payload,
        "idempotency_key": idempotency_key,
    }


def operation_event_envelope(
    *,
    tenant_id: int,
    event_type: str,
    source_ref: str,
    payload: Mapping[str, Any],
    idempotency_key: str,
    occurred_at: str,
) -> dict[str, Any]:
    """Build a stable event envelope; identical retries within a tenant share an ID."""
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("tenant_id must be a positive integer")
    event_type = _require_non_empty_string(event_type, "event_type")
    source_ref = _require_non_empty_string(source_ref, "source_ref")
    idempotency_key = _require_non_empty_string(idempotency_key, "idempotency_key")
    occurred_at = _validate_timestamp(occurred_at)
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be an object")

    identity = json.dumps(
        {
            "tenant_id": tenant_id,
            "event_type": event_type,
            "source_ref": source_ref,
            "idempotency_key": idempotency_key,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    event_id = "evt_" + sha256(identity.encode("utf-8")).hexdigest()
    candidate = {
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "event_type": event_type,
        "event_id": event_id,
        "occurred_at": occurred_at,
        "source_ref": source_ref,
        "payload": dict(payload),
        "idempotency_key": idempotency_key,
    }
    return validate_operation_event(candidate)
