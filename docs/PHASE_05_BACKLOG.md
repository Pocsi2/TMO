# Phase 5 — Factual Observation Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P5-01 | Immutable factual observation artifact | Attempt start, actual screenshot UTC, capture finish, original/final URL, browser/viewport, PNG dimensions, byte size, SHA-256, durable path | PASS |
| P5-02 | Atomic durable media storage | Temp write, flush, atomic rename, read-back size/hash validation | PASS |
| P5-03 | Window-aware isolated Playwright capture | Injected physical UTC clock and frozen window check, one worker, bounded pending capacity, isolated context per attempt, bounded navigation/load/screenshot, close context/browser | PASS |
| P5-04 | Fail-closed browser egress | Loopback proxy, public DNS validation and numeric pinning, HTTPS CONNECT, route guard, only HTTP(S) ports 80/443 | PASS |
| P5-05 | Durable observation persistence | Workflow records due/start/captured/stored/verified/completed in order; failure/missed/retry events; retry causality and original-window bound; schema 5 exact artifact binding | PASS |
| P5-06 | Controlled browser and safety regression | Real Chromium capture fixture flows through the event store; production DNS resolution and pinned-IP path, unsafe route, credentials, ports, private/mixed DNS and mapped IPv6 covered | PASS |
| P5-07 | Full regression and attributable evidence | Phase 5 test runner; 60/60 PASS with actual environment and no external network | PASS |
| P5-08 | Independent review and corrections | Independent reviewer validates proxy, observation persistence, test scope and evidence at final pushed SHA | PASS |
| P5-09 | Gate decision and remote checkpoint | Mandatory tests PASS, independent review and human Team Lead APPROVED; final remote checkpoint verified | PASS |

Test fixture overrides are defined only in `tests/integration/test_playwright_capture.py`. Production defaults reject local destinations and allow only public HTTP/HTTPS destinations on ports 80 and 443. No external website was contacted during this phase.
