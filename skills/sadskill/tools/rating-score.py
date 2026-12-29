#!/usr/bin/env python3
"""Compute a transparent Sadskill /100 rating from user-supplied evidence.

No network, tests, writes, or inferred findings: this calculates the rubric
only. The caller still must verify the supplied evidence and scope.
"""
import argparse
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys

WEIGHTS = {
    "product": 12, "visual": 10, "ux": 10, "responsive": 8, "motion": 5,
    "accessibility": 8, "performance": 10, "reliability": 10,
    "security": 10, "backend": 7, "architecture": 5, "operations": 5,
}
GRADES = {0, 25, 50, 75, 100}
MAX_INPUT = 1024 * 1024


def _round(value):
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value.strip()


def score(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a rating object")
    scope = _text(data.get("scope"), "scope")
    categories = data.get("categories")
    if not isinstance(categories, dict) or set(categories) != set(WEIGHTS):
        raise ValueError("Provide every fixed rubric category; use UNKNOWN or N/A explicitly")
    blockers = data.get("blockers")
    if not isinstance(blockers, list):
        raise ValueError("blockers must be a list (empty if none identified)")
    blockers = [_text(b, "blocker") for b in blockers]
    rows = {}
    applicable_weight = known_weight = weighted_points = Decimal(0)
    for category, weight in WEIGHTS.items():
        checks = categories[category]
        if not isinstance(checks, list) or not checks:
            raise ValueError(f"{category}: supply a nonempty planned check list")
        ids = set()
        scores = []
        confidence_counts = {"high": 0, "medium": 0, "low": 0}
        unknown = na = 0
        for check in checks:
            if not isinstance(check, dict):
                raise ValueError(f"{category}: check must be an object")
            cid = _text(check.get("id"), f"{category} check id")
            if cid in ids:
                raise ValueError(f"{category}: duplicate check {cid}")
            ids.add(cid)
            grade = check.get("score")
            if grade == "UNKNOWN":
                _text(check.get("reason"), f"{category}/{cid} unknown reason")
                unknown += 1
            elif grade == "N/A":
                _text(check.get("reason"), f"{category}/{cid} N/A reason")
                na += 1
            elif type(grade) is int and grade in GRADES:
                _text(check.get("evidence"), f"{category}/{cid} evidence")
                confidence = check.get("confidence")
                if confidence not in ("high", "medium", "low"):
                    raise ValueError(f"{category}/{cid}: confidence must be high, medium or low")
                confidence_counts[confidence] += 1
                scores.append(grade)
            else:
                raise ValueError(f"{category}/{cid}: invalid grade")
        applicable = len(scores) + unknown
        if not applicable:
            rows[category] = {"weight": weight, "status": "N/A", "n_a": na}
            continue
        applicable_weight += Decimal(weight)
        effective = Decimal(weight) * len(scores) / applicable
        known_weight += effective
        points = Decimal(weight) * sum(scores) / applicable
        weighted_points += points
        rows[category] = {"weight": weight, "verified": len(scores),
                          "unknown": unknown, "n_a": na, "confidence_counts": confidence_counts,
                          "coverage_pct": _round(Decimal(100) * len(scores) / applicable),
                          "observed_score": _round(Decimal(sum(scores)) / len(scores)) if scores else None}
    if not applicable_weight:
        raise ValueError("No applicable categories; cannot calculate a score")
    lower = weighted_points / applicable_weight
    upper = (weighted_points + (applicable_weight-known_weight)*100) / applicable_weight
    # Exact integer counts, not rounded percentages, determine completeness.
    complete = all(row.get("unknown", 0) == 0 for row in rows.values())
    observed_score = _round(weighted_points / known_weight) if known_weight else None
    return {"scope": scope, "status": "FULL_SCOPED_COVERAGE" if complete else "PROVISIONAL",
            "observed_score": observed_score,
            "overall_score": observed_score if complete else None,
            "coverage_pct": _round(known_weight * 100 / applicable_weight),
            "lower_bound": _round(lower), "upper_bound": _round(upper),
            "categories": rows, "blockers": blockers,
            "release_status": "NOT_RELEASE_READY" if blockers else "NOT_INDEPENDENTLY_DETERMINED",
            "note": "Arithmetic over supplied evidence only; no evidence, confidence or release readiness was independently verified."}


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Duplicate JSON key: {name}")
        result[name] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="JSON rating ledger; default stdin")
    args = parser.parse_args()
    try:
        if args.input:
            with Path(args.input).open("rb") as stream:
                raw = stream.read(MAX_INPUT + 1)
        else:
            raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError("Rating ledger too large")
        result = score(json.loads(raw, object_pairs_hook=_unique_object))
    except (ValueError, OSError, TypeError, UnicodeError) as exc:
        print(f"Rating refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
