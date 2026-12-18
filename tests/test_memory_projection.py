from __future__ import annotations

import json

from echostation.ledger.append_only import append_event
from echostation.memory.projector import build_projection


def test_projection_on_missing_ledger_returns_empty_state(tmp_path):
    ledger = tmp_path / "missing_events.jsonl"
    projection = tmp_path / "state.json"

    state = build_projection(ledger, projection)

    assert state["total_events"] == 0
    assert state["active_rules"] == {}
    assert state["drift_alerts"] == []
    assert projection.exists()


def test_projection_rebuild_is_deterministic(tmp_path):
    ledger = tmp_path / "events.jsonl"
    projection_a = tmp_path / "projections" / "state_a.json"
    projection_b = tmp_path / "projections" / "state_b.json"
    append_event(
        ledger,
        "RULE_ADOPTED",
        {
            "rule_id": "transparency-01",
            "version": "1.0",
            "summary": "كل قرار يُفسَّر بمصدره",
        },
    )
    append_event(
        ledger,
        "RULE_AMENDED",
        {
            "rule_id": "transparency-01",
            "version": "1.1",
            "summary": "النسخة المحدّثة",
            "reason": "تحسين الوضوح",
        },
    )
    append_event(ledger, "ETHICS_VERDICT", {"verdict": "block"})
    append_event(
        ledger,
        "DRIFT_DETECTED",
        {"metric": "tone_consistency", "note": "ارتفاع التباين في الجلسة"},
    )

    state_a = build_projection(ledger, projection_a)
    state_b = build_projection(ledger, projection_b)

    assert state_a == state_b
    assert state_a["total_events"] == 4
    assert state_a["active_rules"]["transparency-01"]["amendments"] == 1
    assert state_a["active_rules"]["transparency-01"]["version"] == "1.1"
    assert state_a["verdicts"]["block"] == 1
    assert len(state_a["drift_alerts"]) == 1
    assert json.loads(projection_a.read_text(encoding="utf-8")) == state_a
