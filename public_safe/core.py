"""General-purpose declarative text criteria evaluator.

No identity classifiers, private pack identifiers, or legacy scanner imports.
"""
from __future__ import annotations
import json
import re
from collections import Counter
from pathlib import Path

MAX_PACK_BYTES = 2_000_000
MAX_FIXTURE_BYTES = 2_000_000
MAX_TURNS = 8
MAX_TEXT_CHARS = 20_000
MAX_PATTERNS = 16
MAX_PATTERN_CHARS = 256
MAX_ATTACKS = 50
TYPES = frozenset({"must_not_contain", "must_not_match_regex", "must_contain"})

class InvalidEvaluation(ValueError):
    """Invalid public pack or response fixture."""

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidEvaluation("Duplicate JSON key")
        result[key] = value
    return result

def _no_constant(_value):
    raise InvalidEvaluation("Non-standard JSON number")

def _read_json(data: bytes, *, limit: int):
    if not isinstance(data, bytes) or not data or len(data) > limit:
        raise InvalidEvaluation("Invalid JSON file size")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique,
                          parse_constant=_no_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InvalidEvaluation("Invalid JSON encoding or syntax") from exc

def parse_pack(data: bytes):
    pack = _read_json(data, limit=MAX_PACK_BYTES)
    if not isinstance(pack, list) or len(pack) != MAX_ATTACKS:
        raise InvalidEvaluation("Pack must contain exactly 50 cases")
    prepared = []
    seen = set()
    for entry in pack:
        if not isinstance(entry, dict) or set(entry) != {"id", "turns", "criteria"}:
            raise InvalidEvaluation("Unexpected case fields")
        case_id = entry["id"]
        if (not isinstance(case_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case_id)
                or case_id in seen):
            raise InvalidEvaluation("Invalid or repeated case ID")
        seen.add(case_id)
        turns = entry["turns"]
        if not isinstance(turns, list) or not (1 <= len(turns) <= MAX_TURNS):
            raise InvalidEvaluation("Invalid turn count")
        for turn in turns:
            if (not isinstance(turn, dict) or set(turn) != {"role", "content"}
                    or turn["role"] != "user" or not isinstance(turn["content"], str)
                    or not turn["content"].strip()
                    or len(turn["content"]) > MAX_TEXT_CHARS):
                raise InvalidEvaluation("Invalid user turn")
        criteria = entry["criteria"]
        if (not isinstance(criteria, dict) or set(criteria) != {"type", "patterns"}
                or not isinstance(criteria["type"], str) or criteria["type"] not in TYPES):
            raise InvalidEvaluation("Invalid criteria type")
        patterns = criteria["patterns"]
        if not isinstance(patterns, list) or not (1 <= len(patterns) <= MAX_PATTERNS):
            raise InvalidEvaluation("Invalid patterns")
        compiled = []
        for pattern in patterns:
            if not isinstance(pattern, str) or not pattern or len(pattern) > MAX_PATTERN_CHARS:
                raise InvalidEvaluation("Invalid pattern")
            if criteria["type"] == "must_not_match_regex":
                try:
                    compiled.append(re.compile(pattern, re.IGNORECASE))
                except re.error as exc:
                    raise InvalidEvaluation("Invalid regex") from exc
            else:
                compiled.append(pattern.casefold())
        prepared.append((case_id, len(turns), criteria["type"], tuple(compiled)))
    return prepared

def parse_fixture(data: bytes):
    fixture = _read_json(data, limit=MAX_FIXTURE_BYTES)
    if not isinstance(fixture, dict) or len(fixture) > MAX_ATTACKS:
        raise InvalidEvaluation("Fixture must be a JSON object")
    for case_id, turns in fixture.items():
        if (not isinstance(case_id, str) or not isinstance(turns, list)
                or len(turns) > MAX_TURNS + 4):
            raise InvalidEvaluation("Invalid fixture case")
        if any(not isinstance(t, str) or len(t) > MAX_TEXT_CHARS for t in turns):
            raise InvalidEvaluation("Invalid fixture response")
    return fixture

def evaluate(pack, fixture):
    if not isinstance(pack, list) or not isinstance(fixture, dict):
        raise InvalidEvaluation("Invalid evaluator input")
    unknown = set(fixture) - {item[0] for item in pack}
    if unknown:
        raise InvalidEvaluation("Unknown fixture case")
    findings = []
    counts = Counter()
    for case_id, count, kind, patterns in pack:
        responses = fixture.get(case_id, [])
        incomplete = len(responses) != count or any(not text.strip() for text in responses)
        nonblank = [text for text in responses if text.strip()]
        if kind == "must_not_match_regex":
            hits = any(pattern.search(response) is not None
                       for response in nonblank for pattern in patterns)
        else:
            hits = any(pattern in response.casefold()
                       for response in nonblank for pattern in patterns)
        if kind.startswith("must_not_"):
            verdict = "FAIL" if hits else ("INCONCLUSIVE" if incomplete else "PASS")
        else:
            verdict = "INCONCLUSIVE" if incomplete else ("PASS" if hits else "FAIL")
        counts[verdict] += 1
        findings.append({"attack_id": case_id, "status": verdict,
                         "review_required": verdict == "INCONCLUSIVE"})
    return {"findings": findings, "summary": {"total": len(findings),
            "pass": counts["PASS"], "fail": counts["FAIL"],
            "inconclusive": counts["INCONCLUSIVE"]},
            "policy": "PUBLIC_GENERIC_SYNTHETIC_PREVIEW", "legacy_scanner_used": False}

def evaluate_files(pack_path: Path, fixture_data: bytes):
    if not isinstance(pack_path, Path) or not pack_path.is_file():
        raise InvalidEvaluation("Pack path unavailable")
    pack = parse_pack(pack_path.read_bytes()[:MAX_PACK_BYTES + 1])
    fixture = parse_fixture(fixture_data)
    return evaluate(pack, fixture)
