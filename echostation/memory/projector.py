from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..ledger.append_only import validate_event


def build_projection(ledger_path: Path, projection_path: Path) -> dict[str, Any]:
    state: dict[str, Any] = {
        "total_events": 0,
        "active_rules": {},
        "verdicts": {"allow": 0, "escalate": 0, "block": 0, "override": 0},
        "drift_alerts": [],
        "last_event_id": None,
    }

    if ledger_path.exists():
        with ledger_path.open("r", encoding="utf-8") as ledger_file:
            for line_no, line in enumerate(ledger_file, start=1):
                raw = line.strip()
                if not raw:
                    continue
                event = json.loads(raw)
                try:
                    validate_event(event)
                except ValueError as exc:
                    raise ValueError(f"Invalid event at line {line_no}: {exc}") from exc

                event_type = event["type"]
                data = event["data"]

                state["total_events"] += 1
                state["last_event_id"] = event["event_id"]

                if event_type in ("RULE_ADOPTED", "RULE_AMENDED"):
                    rule_id = data.get("rule_id")
                    if isinstance(rule_id, str) and rule_id:
                        previous_rule = state["active_rules"].get(rule_id, {})
                        amendments = previous_rule.get("amendments", 0)
                        if event_type == "RULE_AMENDED":
                            amendments += 1
                        state["active_rules"][rule_id] = {
                            "version": data.get("version", "1.0"),
                            "summary": data.get("summary", ""),
                            "reason": data.get("reason", ""),
                            "amendments": amendments,
                        }

                elif event_type == "ETHICS_VERDICT":
                    verdict = data.get("verdict")
                    if isinstance(verdict, str) and verdict in state["verdicts"]:
                        state["verdicts"][verdict] += 1

                elif event_type == "DRIFT_DETECTED":
                    state["drift_alerts"].append(
                        {
                            "event_id": event["event_id"],
                            "metric": data.get("metric"),
                            "note": data.get("note", ""),
                        }
                    )

    projection_path.parent.mkdir(parents=True, exist_ok=True)
    projection_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return state
