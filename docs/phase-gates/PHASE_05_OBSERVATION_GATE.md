# Phase 5 Gate — Factual Observation

## Scope

Implement factual Playwright capture, isolated browser contexts, bounded navigation, screenshot storage and verification, public-destination egress enforcement, and durable observation metadata. Phase 5 uses a controlled local fixture only; live Time.is integration is Phase 7.

## Implementation

- `ObservationArtifact` stores attempt-start, screenshot, and finish UTC timestamps; original/final URL; browser/viewport; PNG dimensions, positive size, SHA-256, and durable path.
- `MediaStore` atomically writes PNG bytes and verifies the bytes by rereading the final file.
- `FactualCaptureWorkflow` loads URL and frozen window from the persisted request and schedule, validates their causal link and policy coordinates, gates attempts against that window using an injected physical clock, and appends due/start/capture/store/verify/complete events in causal order. It records failure/missed outcomes, links retries to the following due event, and refuses retry scheduling past the original window end.
- `PlaywrightCapture` creates a new Chromium context per capture and closes context/browser in `finally` blocks. Capture errors propagate as failures; they do not return an observation.
- `PinnedEgressProxy` validates the complete DNS answer set on every connection, normalizes IPv4-mapped IPv6, rejects non-global addresses, connects to a validated numeric IP, preserves browser TLS validation through CONNECT, and limits concurrent connections and DNS/connect time. A Playwright request guard rejects unsafe schemes, credentials, local names, ambiguous numeric hosts, and unsupported ports.
- SQLite schema version 5 persists the observation artifact. `CaptureCompleted` cannot be appended without an exactly matching artifact payload.
- The browser integration test uses a local HTML fixture through test-only proxy/guard subclasses. Production DNS answer validation, rebinding rejection on a later connection, numeric-IP connection selection, redirect destination denial, and unsafe subresource denial are covered without external requests.

## Mandatory verification

Evidence: [Phase 5 test run](PHASE_05_OBSERVATION_TESTS.json), command `python scripts/run_phase05_tests.py`: 60/60 PASS on Windows 10, Python 3.14.11, SQLite 3.50.4, with external network not used. The suite includes the real Chromium local-fixture integration test and all earlier unit/integration regressions. Independent review and the Team Lead decision remain pending.

## Known boundary

Filesystem media and SQLite cannot participate in one atomic transaction. The media file is flushed, atomically renamed, then reread and hashed before its metadata can be committed. A file left behind by a later SQLite failure is an orphan, not a recorded observation. No live external site or future website content was used as evidence.

## Gate outcome

Pending final clean test run, independent review, verified remote checkpoint, and human Team Lead decision.
