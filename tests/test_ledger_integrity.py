from __future__ import annotations

import json

import pytest

from echostation.ledger.append_only import append_event
from echostation.ledger.verify_chain import verify_chain


def test_empty_ledger_is_valid(tmp_path):
    ledger = tmp_path / "events.jsonl"

    ok, message, count = verify_chain(ledger)

    assert ok is True
    assert count == 0
    assert "empty" in message.lower()


def test_appended_events_form_a_valid_hash_chain(tmp_path):
    ledger = tmp_path / "ledger" / "events.jsonl"

    append_event(
        ledger,
        "RULE_ADOPTED",
        {"rule_id": "transparency-01", "version": "1.0"},
    )
    append_event(
        ledger,
        "ETHICS_VERDICT",
        {"verdict": "allow", "rule_id": "transparency-01"},
    )

    assert verify_chain(ledger) == (True, "Chain verified successfully.", 2)


def test_tampering_with_an_earlier_event_is_detected(tmp_path):
    ledger = tmp_path / "events.jsonl"
    append_event(ledger, "RULE_ADOPTED", {"rule_id": "rule-1"})
    append_event(ledger, "ETHICS_VERDICT", {"verdict": "allow"})

    lines = ledger.read_text(encoding="utf-8").splitlines()
    first_event = json.loads(lines[0])
    first_event["data"]["rule_id"] = "tampered"
    lines[0] = json.dumps(first_event, ensure_ascii=False)
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ok, message, count = verify_chain(ledger)

    assert not ok
    assert message.startswith("Hash mismatch at line 1")
    assert count == 0


def test_detects_broken_prev_hash_chain(tmp_path):
    ledger = tmp_path / "events.jsonl"
    append_event(ledger, "RULE_ADOPTED", {"rule_id": "r-1", "version": "1.0"})
    append_event(ledger, "ETHICS_VERDICT", {"verdict": "allow"})

    lines = ledger.read_text(encoding="utf-8").splitlines()
    second_event = json.loads(lines[1])
    second_event["prev_hash"] = "f" * 64
    lines[1] = json.dumps(second_event, ensure_ascii=False)
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ok, message, _ = verify_chain(ledger)

    assert ok is False
    assert "broken chain" in message.lower()


def test_invalid_event_is_quarantined_and_never_appended(tmp_path):
    ledger = tmp_path / "ledger" / "events.jsonl"
    quarantine_dir = tmp_path / "ledger" / "quarantined"

    def strict_validator(event):
        if "rule_id" not in event.get("data", {}):
            raise ValueError("Missing rule_id")

    with pytest.raises(ValueError, match="Missing rule_id"):
        append_event(
            ledger,
            "RULE_ADOPTED",
            {"version": "1.0"},
            validator=strict_validator,
            quarantine_dir=quarantine_dir,
        )

    assert not ledger.exists()
    quarantined_files = list(quarantine_dir.glob("*.json"))
    assert len(quarantined_files) == 1
    record = json.loads(quarantined_files[0].read_text(encoding="utf-8"))
    assert "Missing rule_id" in record["reason"]


def test_non_string_event_type_is_rejected_without_type_error(tmp_path):
    ledger = tmp_path / "events.jsonl"

    with pytest.raises(ValueError, match="Unsupported event type"):
        append_event(ledger, ["not", "a", "string"], {})

    assert not ledger.exists()
    quarantine_dir = tmp_path / "quarantined"
    assert len(list(quarantine_dir.glob("*.json"))) == 1
