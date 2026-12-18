from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, NoReturn

GENESIS_HASH = "0" * 64
EVENT_TYPES = frozenset(
    {
        "RULE_ADOPTED",
        "RULE_AMENDED",
        "INTERACTION_RECORDED",
        "ETHICS_VERDICT",
        "DRIFT_DETECTED",
        "CHECKPOINT_CREATED",
    }
)
HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
TIMESTAMP_PATTERN = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})"
)
EVENT_FIELDS = frozenset(
    {"event_id", "timestamp", "type", "actor", "prev_hash", "hash", "data"}
)


def compute_hash(event_without_hash: dict[str, Any]) -> str:
    canonical = json.dumps(
        event_without_hash,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_event(event: Any) -> None:
    if not isinstance(event, dict):
        raise ValueError("Event must be an object")

    if set(event) != EVENT_FIELDS:
        missing = EVENT_FIELDS - set(event)
        extra = set(event) - EVENT_FIELDS
        raise ValueError(f"Invalid event fields; missing={missing}, extra={extra}")

    if not isinstance(event["event_id"], str) or len(event["event_id"]) < 8:
        raise ValueError("event_id must be a string of at least 8 characters")

    timestamp = event["timestamp"]
    if not isinstance(timestamp, str) or not TIMESTAMP_PATTERN.fullmatch(timestamp):
        raise ValueError("timestamp must be an RFC 3339 date-time")
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be a valid date-time") from exc

    event_type = event["type"]
    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        raise ValueError(f"Unsupported event type: {event_type!r}")

    if not isinstance(event["actor"], str) or not event["actor"]:
        raise ValueError("actor must be a non-empty string")

    for field in ("prev_hash", "hash"):
        value = event[field]
        if not isinstance(value, str) or not HASH_PATTERN.fullmatch(value):
            raise ValueError(f"{field} must be 64 lowercase hexadecimal characters")

    if not isinstance(event["data"], dict):
        raise ValueError("data must be an object")


def get_last_hash(ledger_path: Path) -> str:
    if not ledger_path.exists() or ledger_path.stat().st_size == 0:
        return GENESIS_HASH

    last_line = ""
    with ledger_path.open("r", encoding="utf-8") as ledger_file:
        for line in ledger_file:
            stripped = line.strip()
            if stripped:
                last_line = stripped

    if not last_line:
        return GENESIS_HASH

    return json.loads(last_line)["hash"]


def _quarantine_event(
    ledger_path: Path,
    event: dict[str, Any],
    reason: str,
    quarantine_dir: Path | None = None,
) -> Path:
    directory = quarantine_dir or ledger_path.parent / "quarantined"
    quarantine_path = directory / f"{event['event_id']}.json"
    quarantine_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "rejected_at": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "event": event,
    }
    with quarantine_path.open("x", encoding="utf-8") as quarantine_file:
        json.dump(record, quarantine_file, ensure_ascii=False, default=repr)
        quarantine_file.write("\n")
    return quarantine_path


def _reject_event(
    ledger_path: Path,
    event: dict[str, Any],
    reason: str,
    quarantine_dir: Path | None = None,
) -> NoReturn:
    quarantine_path = _quarantine_event(ledger_path, event, reason, quarantine_dir)
    raise ValueError(f"{reason}; quarantined at {quarantine_path}")


def append_event(
    ledger_path: Path,
    event_type: str,
    data: dict[str, Any],
    actor: str = "system",
    *,
    validator: Callable[[dict[str, Any]], None] | None = None,
    quarantine_dir: Path | None = None,
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        "actor": actor,
        "prev_hash": get_last_hash(ledger_path),
        "hash": GENESIS_HASH,
        "data": data,
    }

    try:
        validate_event(event)
    except ValueError as exc:
        _reject_event(ledger_path, event, str(exc), quarantine_dir)

    event_without_hash = {key: value for key, value in event.items() if key != "hash"}
    try:
        event["hash"] = compute_hash(event_without_hash)
    except (TypeError, ValueError) as exc:
        _reject_event(
            ledger_path,
            event,
            f"Event data is not valid JSON: {exc}",
            quarantine_dir,
        )

    try:
        validate_event(event)
    except ValueError as exc:
        _reject_event(ledger_path, event, str(exc), quarantine_dir)

    if validator is not None:
        try:
            validator(event)
        except ValueError as exc:
            _reject_event(ledger_path, event, str(exc), quarantine_dir)

    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as ledger_file:
        ledger_file.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")

    return event
