#!/usr/bin/env python3
"""Validate a structured learning-gate evidence record."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


PASSING_EVIDENCE = {"independent-standard", "independent-transfer"}
ALLOWED_EVIDENCE = PASSING_EVIDENCE | {"scaffolded", "agent-supplied", "missing"}
ALLOWED_RESULTS = {"pass", "partial", "fail", "taught-not-verified"}
ALLOWED_OVERALL = {"pass", "recheck-required"}


class InvalidRecord(ValueError):
    """Raised when a gate record is malformed or internally inconsistent."""


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidRecord(f"{field} must be a non-empty string")
    return value.strip()


def evaluate(record: dict[str, Any]) -> tuple[str, list[str]]:
    _required_text(record.get("gate_id"), "gate_id")
    gate_kind = _required_text(record.get("gate_kind"), "gate_kind")
    declared = record.get("overall")
    if declared not in ALLOWED_OVERALL:
        raise InvalidRecord("overall must be 'pass' or 'recheck-required'")

    criteria = record.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise InvalidRecord("criteria must be a non-empty list")

    blockers: list[str] = []
    seen_ids: set[str] = set()
    required_count = 0

    for index, criterion in enumerate(criteria):
        prefix = f"criteria[{index}]"
        if not isinstance(criterion, dict):
            raise InvalidRecord(f"{prefix} must be an object")

        criterion_id = _required_text(criterion.get("id"), f"{prefix}.id")
        if criterion_id in seen_ids:
            raise InvalidRecord(f"duplicate criterion id: {criterion_id}")
        seen_ids.add(criterion_id)

        required = criterion.get("required")
        if not isinstance(required, bool):
            raise InvalidRecord(f"{prefix}.required must be boolean")

        result = criterion.get("result")
        evidence = criterion.get("evidence")
        if result not in ALLOWED_RESULTS:
            raise InvalidRecord(f"{prefix}.result is invalid")
        if evidence not in ALLOWED_EVIDENCE:
            raise InvalidRecord(f"{prefix}.evidence is invalid")

        learner_quote = criterion.get("learner_quote", "")
        if result == "pass":
            _required_text(learner_quote, f"{prefix}.learner_quote")
            if evidence not in PASSING_EVIDENCE:
                raise InvalidRecord(
                    f"{criterion_id}: pass cannot be supported by {evidence} evidence"
                )

        if required:
            required_count += 1
            if result != "pass":
                blockers.append(f"{criterion_id}={result}")

    if required_count == 0:
        raise InvalidRecord("at least one criterion must be required")

    transfer = record.get("transfer_check")
    transfer_required = gate_kind == "project-start"
    if transfer is not None:
        if not isinstance(transfer, dict):
            raise InvalidRecord("transfer_check must be an object")
        required_value = transfer.get("required")
        if not isinstance(required_value, bool):
            raise InvalidRecord("transfer_check.required must be boolean")
        transfer_required = transfer_required or required_value

        transfer_result = transfer.get("result")
        transfer_evidence = transfer.get("evidence")
        if transfer_result not in ALLOWED_RESULTS:
            raise InvalidRecord("transfer_check.result is invalid")
        if transfer_evidence not in ALLOWED_EVIDENCE:
            raise InvalidRecord("transfer_check.evidence is invalid")

        if transfer_result == "pass":
            _required_text(transfer.get("learner_quote"), "transfer_check.learner_quote")
            if transfer_evidence != "independent-transfer":
                raise InvalidRecord(
                    "a passing transfer check requires independent-transfer evidence"
                )

        if transfer_required and transfer_result != "pass":
            blockers.append(f"transfer={transfer_result}")
    elif transfer_required:
        blockers.append("transfer=missing")

    computed = "recheck-required" if blockers else "pass"
    if declared != computed:
        raise InvalidRecord(
            f"declared overall '{declared}' conflicts with computed '{computed}'"
        )
    return computed, blockers


def _self_test() -> None:
    passing = {
        "gate_id": "demo.project",
        "gate_kind": "project-start",
        "criteria": [
            {
                "id": "input",
                "required": True,
                "learner_quote": "The input selects the target.",
                "result": "pass",
                "evidence": "independent-standard",
            }
        ],
        "transfer_check": {
            "required": True,
            "learner_quote": "In a new case, this value selects the other target.",
            "result": "pass",
            "evidence": "independent-transfer",
        },
        "overall": "pass",
    }
    assert evaluate(passing)[0] == "pass"

    mixed = {
        "gate_id": "demo.project",
        "gate_kind": "project-start",
        "criteria": [
            {
                "id": "input",
                "required": True,
                "learner_quote": "The direction is right but the port is wrong.",
                "result": "partial",
                "evidence": "independent-standard",
            }
        ],
        "transfer_check": {
            "required": True,
            "learner_quote": "",
            "result": "taught-not-verified",
            "evidence": "agent-supplied",
        },
        "overall": "recheck-required",
    }
    verdict, blockers = evaluate(mixed)
    assert verdict == "recheck-required" and blockers

    false_pass = dict(mixed)
    false_pass["overall"] = "pass"
    try:
        evaluate(false_pass)
    except InvalidRecord:
        pass
    else:
        raise AssertionError("false pass was not rejected")

    scaffolded_pass = {
        "gate_id": "demo.mastery",
        "gate_kind": "mastery",
        "criteria": [
            {
                "id": "rule",
                "required": True,
                "learner_quote": "I repeated the supplied answer.",
                "result": "pass",
                "evidence": "agent-supplied",
            }
        ],
        "overall": "pass",
    }
    try:
        evaluate(scaffolded_pass)
    except InvalidRecord:
        pass
    else:
        raise AssertionError("agent-supplied pass was not rejected")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("record", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        _self_test()
        print("self-test: pass")
        return 0
    if args.record is None:
        parser.error("record is required unless --self-test is used")

    try:
        raw = json.loads(args.record.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise InvalidRecord("record root must be an object")
        verdict, blockers = evaluate(raw)
    except (OSError, json.JSONDecodeError, InvalidRecord) as exc:
        print(f"invalid: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"verdict": verdict, "blockers": blockers}, ensure_ascii=False))
    return 0 if verdict == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
