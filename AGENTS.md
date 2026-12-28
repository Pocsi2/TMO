# TMO Repository Working Rules

1. Read `README.md`, `docs/TMO_HARNESS.md`, `docs/TMO_Devguide.md`, and the latest gate report before work.
2. Preserve existing user and Git history. Never force-push, rewrite published commits, or discard unreviewed changes.
3. Follow phase gates in `docs/PHASE_GATE_REGISTER.md`. Do not implement the next phase before the current phase is PASS with a real Team Lead approval.
4. Do not fabricate tests, external observations, screenshots, approval, timestamps, or successful pushes.
5. Keep TestClock only in automated test code. Never create simulated product media or future page content.
6. Keep secrets, user browsing data, local databases, media, and logs out of Git.
7. Make each task small and verifiable. Update backlog, gate evidence, decisions, handoff, and test reports as work changes.
8. A reviewer must be distinct from the implementation author; record role and evidence honestly.
9. Phase 6.2 and Phase 6.3 PASS with recorded independent APPROVED decisions are prerequisites for Phase 7. Follow the single authoritative `docs/TMO_HARNESS.md` and `docs/phase-gates/PHASE_6_2_GATE.md`. Record each required review before advancing.
10. Keep Time.is failure evidence unchanged. Timeanddate live capture remains blocked until permission for automated access and retention is documented. Do not bypass restrictions or start Phase 7 execution during Phase 6.2.
11. Phase 8 remains gated until Phase 7 has PASS and APPROVED. Run `python scripts/check_phase_6_2_harness.py` when changing Phase 6.2 governance.

12. Project Owner authorized Phase 10 packaging with Phase 9 interactive acceptance deferred, and subsequently waived the four Phase 9 manual keyboard, Narrator, display and dialog-focus checks. Preserve historical NOT_RUN results. Phase 9 independent review and owner closure remain required. Phase 11 does not require the waived checks.

13. Phase 10 Project Owner scope exception waives clean Windows VM acceptance and checks specific to that environment. Record technical execution as NOT_RUN and the requirement as WAIVED. Local privacy, target resource evidence and distinct technical review remain required.
