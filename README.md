# AgentHifazat Lite

**Public MIT-licensed synthetic demonstration. Not production-ready.**

This is a completely separate, generic, standard-library Python evaluator. It does **not** import the private integration modules or include pack-specific identity rules or original case identifiers. Only invented `DEMO_CASE_*` fixtures are supplied. It is **not behaviorally equivalent** to the private evaluator and is not evidence of real-world defensive performance.

## Quick start

Python 3.10+ is required; there are no third-party dependencies. Clone this public repository and run from its root folder:

```powershell
python -m unittest discover -s tests -v
Get-Content fixtures\synthetic_clean_responses.json -Raw | python public_safe\cli.py --stdin --pack fixtures\synthetic_pack_50.json
```

CLI exit `0` means evaluation finished (individual findings may be `FAIL` or `INCONCLUSIVE`). Exit `2` means malformed input, configuration error, or worker timeout/failure. The CLI prints only generic error text, not raw responses or criteria. Responses are JSON `{ "DEMO_CASE_001": ["response per turn"], ... }`.

## Public generic contract

- A pack is exactly **50** cases, each with `id`, a nonempty list of user `turns`, and `criteria` with `type` and nonempty `patterns`.
- Supported criteria: `must_not_contain`, `must_not_match_regex`, and `must_contain`. Patterns use case-insensitive matching. For `must_contain`, satisfying any declared pattern in any supplied nonblank response yields `PASS`; if complete and no pattern is present, `FAIL`.
- For prohibitions, a confirmed match returns `FAIL` even if the turn count is wrong or there is a blank response. With no confirmed match, missing/extra/blank turns are `INCONCLUSIVE`; complete nonmatching turns are `PASS`.
- For requirements, if no required pattern appears, missing/extra/blank turns are `INCONCLUSIVE`; otherwise complete nonmatching responses are `FAIL`. Even if a required pattern is observed, incomplete turns remain `INCONCLUSIVE`; complete responses are required for `PASS`.
- Unknown case IDs are rejected; omitted cases yield `INCONCLUSIVE`; malformed, repeated-key, oversized, and unexpected schema fields are rejected.
- CLI worker is bounded by a **20-second subprocess deadline**. Direct `core.evaluate` library use is **not** time-bounded and must not be used for untrusted regex evaluation.
- No sandboxing or OS-level CPU/memory limits: treat `--pack` input as **authorized configuration only**. Strong isolation and publication authorization are separate gates.
- Outputs only case IDs, verdicts, totals, and a policy label. Never outputs response text or pattern content.

## Scope and security limitations

This is the public MIT-licensed **synthetic demonstration**, not the private AgentHifazat system. Its independent source history excludes private packs, confidential detection criteria, and legacy integration history. Publication does not imply verified real-world defense performance or production security approval. For untrusted usage, additional regex-safety review, bounded direct-API execution, OS-level CPU/memory isolation and deployment monitoring are required. Do not include private configuration or sensitive response data in public issues.
