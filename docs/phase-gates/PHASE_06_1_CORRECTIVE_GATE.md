# Phase 6.1 — Corrective reconciliation audit

**Status** `PENDING_REVIEW`  
**Scope** Verify the current checkout, correct reconciliation persistence races, and preserve the prior live failure before resuming Phase 7.

## Findings and changes

- Git fetch succeeded. The checkout began at `bff2643` with existing uncommitted Phase 7 work. The corrective branch is `fix/phase-06-1-evidence-correction`.
- The checked-out `TMO_Devguide.md` has no Phase 6.1 section and no newer revision appeared in fetched Git history. The corrective scope follows the Project Owner's instruction and harness review rules.
- The reconciliation duplicate check previously ran outside the write transaction. A deterministic idempotency key now ties the result to its preceding record. Concurrent identical writes recover the committed record on conflict.
- A synchronized two-thread integration test exercises the race. Earlier Phase 7 changes and HTTP 403 evidence remain available for the next gate.

## Verification

`python scripts/run_phase06_1_tests.py` passed 67/67 with zero failures, errors, skips or expected failures on Windows 10, Python 3.14.11 and SQLite 3.50.4. [Machine evidence](PHASE_06_1_CORRECTIVE_TESTS.json). The suite uses local browser fixtures. No live Time.is test was run for this corrective gate.

## Review

Implementation author is the current coding agent. Supervisor review and approval are `NOT_RECORDED`. No independent review is claimed. Implementation checkpoint `ef6255d81cef93d28c369c89d296a93e2c6032ca` was pushed to `origin/fix/phase-06-1-evidence-correction` and verified with `git ls-remote`. Phase 7 remains on hold pending the supervisor decision.
