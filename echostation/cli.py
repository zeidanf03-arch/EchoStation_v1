from __future__ import annotations

import argparse
import json
from pathlib import Path

from .ledger.append_only import append_event
from .ledger.verify_chain import verify_chain
from .memory.projector import build_projection

DEFAULT_LEDGER = Path("ledger/events.jsonl")
DEFAULT_PROJECTION = Path("memory/projections/current_state.json")


def main() -> None:
    parser = argparse.ArgumentParser(prog="echostation")
    sub = parser.add_subparsers(dest="command", required=True)

    add_parser = sub.add_parser("record")
    add_parser.add_argument("--type", required=True)
    add_parser.add_argument("--data", required=True, help="JSON string payload")
    add_parser.add_argument("--actor", default="fadi")

    sub.add_parser("verify")
    sub.add_parser("project")

    args = parser.parse_args()

    if args.command == "record":
        try:
            data = json.loads(args.data)
        except json.JSONDecodeError as exc:
            parser.error(f"--data must be valid JSON: {exc}")

        try:
            event = append_event(
                DEFAULT_LEDGER,
                event_type=args.type,
                data=data,
                actor=args.actor,
            )
        except ValueError as exc:
            parser.error(f"Invalid event: {exc}")

        print(json.dumps(event, ensure_ascii=False, indent=2))
    elif args.command == "verify":
        ok, message, count = verify_chain(DEFAULT_LEDGER)
        print(f"[{'OK' if ok else 'FAIL'}] {message} (events={count})")
        raise SystemExit(0 if ok else 1)
    elif args.command == "project":
        try:
            state = build_projection(DEFAULT_LEDGER, DEFAULT_PROJECTION)
        except ValueError as exc:
            parser.error(f"Cannot build projection: {exc}")

        print(json.dumps(state, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
