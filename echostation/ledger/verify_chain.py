from __future__ import annotations

import json
from pathlib import Path

from .append_only import GENESIS_HASH, compute_hash, validate_event


def verify_chain(ledger_path: Path) -> tuple[bool, str, int]:
    if not ledger_path.exists():
        return True, "Ledger does not exist yet (empty chain).", 0

    expected_prev = GENESIS_HASH
    count = 0

    with ledger_path.open("r", encoding="utf-8") as ledger_file:
        for line_no, raw_line in enumerate(ledger_file, start=1):
            line = raw_line.strip()
            if not line:
                continue

            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                return False, f"Invalid JSON at line {line_no}: {exc}", count

            try:
                validate_event(event)
            except ValueError as exc:
                return False, f"Invalid event at line {line_no}: {exc}", count

            if event["prev_hash"] != expected_prev:
                return (
                    False,
                    f"Broken chain at line {line_no} (event_id={event['event_id']}).",
                    count,
                )

            event_copy = {key: value for key, value in event.items() if key != "hash"}
            try:
                recalculated = compute_hash(event_copy)
            except (TypeError, ValueError) as exc:
                return (
                    False,
                    f"Invalid event data at line {line_no}: {exc}",
                    count,
                )

            if event["hash"] != recalculated:
                return (
                    False,
                    f"Hash mismatch at line {line_no} (event_id={event['event_id']}).",
                    count,
                )

            expected_prev = event["hash"]
            count += 1

    return True, "Chain verified successfully.", count
