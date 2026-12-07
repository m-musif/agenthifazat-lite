# AgentHifazat Lite — Public-Safe Evaluator Candidate

**Preview only. Not approved for GitHub publication, merge, or production.**

This is a completely separate, generic, standard-library Python evaluator. It does **not** import the private integration modules or include pack-specific identity rules or original case identifiers. Only invented `DEMO_CASE_*` fixtures are supplied. It is **not behaviorally equivalent** to the private evaluator and is not evidence of real-world defensive performance.

## Requirements

Python 3.10+ (no third-party dependencies). From the folder that contains `public_safe`, `fixtures`, and `tests`:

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

## Publication and scope

This is a standalone, generic public-source **candidate** with synthetic fixtures and an independently initialized local Git history. The MIT license is included, but public repository publication, security clearance and production deployment have **not** been approved. This package is not a substitute for manual confidentiality and third-party-rights review. Keep private integration artifacts and Git history separate. Do not publish this candidate until explicit approval is recorded.
