# Phase 12.9.2.2 — Durable supervisor and GUI isolation

Gate scope: independent worker supervision and GUI lifecycle isolation
(following the claim/idempotency gate). PHASE STATUS: PASS for the tested
local Windows source and isolated packaged startup. IMPLEMENTATION REVIEW:
APPROVED by a separate AI reviewer. Product Owner authorized this next gate.

## Implementation

Source 3b0d7b0; tests 03bf5e5. The GUI submits and reads durable state.
A detached supervisor starts and monitors the worker. The worker holds the
legacy workspace lock while running both reconstruction and observation,
so legacy GUI/browser work cannot overlap through that lock. Browser work
also uses a shared workspace guard. A GUI submit, authorization, retry or
revalidation checks worker readiness. The worker drains both executors
before releasing ownership. The supervisor uses bounded restart attempts;
an explicit stop preserves durable requests.

The initial review rejected GUI-side browser execution because a worker
crash could allow a legacy GUI to acquire the workspace lock mid-render.
Moving both browser operations into the locked worker resolved that issue.
A later correction closes log handlers before releasing locks on Windows.

## Verification

Windows / Python 3.14, QT_QPA_PLATFORM=offscreen, PYTHONPATH=src:
python -m unittest discover -s tests
377 tests passed in 418.830 seconds on final source.

PYTHONPATH=src;tests:
python -m unittest integration.test_observation_supervisor
3 tests passed in 53.889 seconds. Isolated loopback Chromium tests exercise
actual offscreen GUI exit, projection then factual capture with PNG/hash
checks, and restart of a killed test-owned worker. The test-only loopback
adapter is not enabled in production. Tests do not use the live workspace.

An isolated PyInstaller onedir/windowed build of source 3b0d7b0 was made
with the same Playwright headless-shell data layout as the Windows build
script, using temporary work, spec and dist directories. The packaged
--observation-supervisor mode started its worker, both acquired locks,
and explicit shutdown returned 0. Packaged --smoke passed with Chromium
145.0.7632.6. Executable SHA-256
29448118cd8b7ac644f73953d123b8e3ebe28c12190c50eb9b68a37cd385087c.
This temporary build is evidence, not a published release.

## Review and limits

Esteban independently inspected the source diff. Initial rejection was
corrected; final verdict APPROVED for this scope. The review was AI-based
and did not independently execute the full suite.

No Windows logon task was installed. Actual reboot/logon recovery, packaged
end-to-end factual capture and orphaned browser cleanup after a forced
Windows process kill remain unverified. Without an authorized startup task,
a machine restart requires launching TMO again. Windows must be awake and
the target window open for a physical observation. The existing El Universal
capture and process were not modified or restarted. No external capture
was launched.

Stop at this gate. Further startup/reboot acceptance requires owner
authorization.
