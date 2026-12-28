

## Current Phase 9 scope — Project Owner decision

The Project Owner requested removal of the four outstanding interactive checks from mandatory acceptance. Full manual keyboard traversal, Windows Narrator speech verification, actual Windows display scaling changes, and dialog focus restoration are WAIVED as acceptance requirements. Their historical execution remains NOT_RUN. No successful manual test is claimed.

Existing automated Qt keyboard, scale and Windows UI Automation evidence remains valid within its tested scope. Independent technical review and separate Project Owner closure remain required for Phase 9. Phase 11 release certification does not require the four waived checks. Historical procedures below are retained for optional future use and do not override this scope decision.


# TMO — Complete Technical Engineering Harness
## Deterministic Temporal Projection, Factual Observation, Reconciliation and GitHub Continuity

**Project:** Temporal Media Oracle (TMO)  
**Target:** Windows desktop MVP  
**Development model:** Agile engineering with sequential phase gates  
**Delivery:** Validated Windows executable (`.exe`)  
**Repository:** GitHub, private by default

---

# 1. ENGINEERING MISSION

Build a Windows desktop application capable of scheduling, projecting, observing, storing, verifying and reconciling time-dependent media captures.

The application must distinguish between:

1. **PROJECTION:** An immediate, deterministic representation of a scheduled temporal request.
2. **OBSERVATION:** A factual capture performed when its physical capture window arrives.
3. **RECONCILIATION:** A verifiable comparison between the projected artifact and the factual observation.
4. **REPLAY:** A read-only reconstruction of historical system state from recorded events.

The system must not pretend to know future website content. A projection represents the temporal request, its known inputs, available evidence, causal relationships and versioned rendering rules. It is not a factual screenshot of a future web page.

The MVP must be functional on a resource-constrained Windows computer, targeting approximately 4 GB of RAM.

**Primary deliverable:** A working, packaged and validated Windows `.exe`, supported by source code, tests, technical documentation and a reproducible GitHub development history.

---

# 2. NON-NEGOTIABLE ENGINEERING RULES

These requirements override implementation convenience.

## 2.1 Temporal integrity

- Use `PhysicalClock` based on UTC for real-world timestamps.
- Use `MonotonicClock` for elapsed durations and timeout measurements.
- Use `TestClock` exclusively in automated tests.
- Never use a virtualized clock as a production source of factual time.
- Store timestamps in UTC and convert to local time only for presentation.
- Keep scheduled target timestamps immutable after request commitment.
- Derive all related scheduled events from a clearly recorded temporal anchor.
- Preserve the difference between target time, execution time, observation time and processing time.

## 2.2 Projection integrity

- Generate a projection immediately after a valid request is committed.
- Projection generation must not launch a browser or execute a factual capture.
- Projections must be reproducible from the same inputs, rules and renderer versions.
- Never fabricate future website content, screenshots, observations or evidence.
- Mark unobserved projections clearly.
- Record the projection algorithm version and all relevant input references.
- Preserve the original projection after reconciliation.

## 2.3 Observation integrity

- An observation must originate from an actual capture operation.
- Never substitute a projection, cached preview or generated placeholder for factual evidence.
- Record actual capture timestamps independently of timestamps displayed by the captured website.
- Store the original URL and final navigated URL.
- Record browser version, viewport dimensions, capture outcome and relevant environment metadata.
- Calculate SHA-256 for every stored media artifact.
- Verify the stored artifact against its recorded hash.
- Preserve failed and incomplete attempts in the event history.

## 2.4 Replay integrity

- `seek()` and historical replay must be read-only.
- Replay must never trigger a browser, schedule a new capture or modify factual event history.
- Historical state must be reconstructed from persisted events.
- Replaying an event sequence must not duplicate side effects.
- Read models may be rebuilt from the Event Store without changing the original event records.

## 2.5 Product restrictions

- Do not introduce a simulated product mode, simulated media state, simulated observation, or simulated capture.
- Do not rename or reintroduce a prohibited mode under another label.
- Do not present test fixtures as factual production observations.
- Do not use `TestClock` outside automated testing.
- Do not claim that a future capture has occurred before physical observation.
- Do not silently convert failed captures into successful results.
- Do not silently discard events, evidence, hashes or failed attempts.
- Do not automatically overwrite original media artifacts.
- Do not mark unexecuted, skipped, blocked or inconclusive tests as PASS.

## 2.6 Honest engineering

- Never invent test results, logs, approvals, commits, reviewers or execution evidence.
- Never claim that an executable works without actually testing it.
- Never claim independent review when the reviewer is the same agent or process that implemented the work.
- Never conceal technical debt, known limitations or unresolved defects.
- Never remove a failing test simply to achieve a passing report.
- Never weaken acceptance criteria without a documented change request and approval.

---

# 3. TECHNICAL ARCHITECTURE

Use a modular architecture with clear separation of domain, application, infrastructure and presentation.

## 3.1 Proposed technology stack

| Component | Technology |
|---|---|
| Primary language | Python |
| Persistence | SQLite |
| Browser automation | Playwright |
| Desktop GUI | PySide6 |
| Packaging | PyInstaller |
| Integrity | SHA-256 |
| Version control | Git |
| Remote repository | GitHub |
| Automated CI | GitHub Actions |
| Testing | pytest |

Validate Windows compatibility and dependency versions during Phase 0. Pin production dependencies and document the supported Python version.

## 3.2 Proposed repository structure

```text
TMO/
│
├── AGENTS.md
├── README.md
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
│
├── src/
│   └── tmo/
│       ├── domain/
│       │   ├── events.py
│       │   ├── capture.py
│       │   ├── temporal.py
│       │   ├── projection.py
│       │   ├── observation.py
│       │   ├── reconciliation.py
│       │   └── causal_graph.py
│       │
│       ├── application/
│       │   ├── service.py
│       │   ├── scheduler.py
│       │   ├── projection_service.py
│       │   ├── observation_service.py
│       │   ├── reconciliation_service.py
│       │   └── replay_service.py
│       │
│       ├── infrastructure/
│       │   ├── database.py
│       │   ├── event_store.py
│       │   ├── media_storage.py
│       │   ├── playwright_edge.py
│       │   ├── edge_network_guard.py
│       │   └── integrity.py
│       │
│       ├── presentation/
│       │   ├── main_window.py
│       │   ├── timeline.py
│       │   ├── projection_viewer.py
│       │   ├── observation_viewer.py
│       │   ├── reconciliation_viewer.py
│       │   └── system_monitor.py
│       │
│       └── main.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── end_to_end/
│   ├── recovery/
│   ├── temporal/
│   └── fixtures/
│
├── scripts/
│   ├── run_tests.py
│   ├── build_windows.py
│   └── verify_release.py
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── TEMPORAL_MODEL.md
│   ├── EVENT_CATALOG.md
│   ├── DATA_PROVENANCE.md
│   ├── TEST_STRATEGY.md
│   ├── PHASE_GATE_REGISTER.md
│   ├── GITHUB_WORKFLOW.md
│   ├── KNOWN_LIMITATIONS.md
│   ├── FINAL_DELIVERY_REPORT.md
│   │
│   └── phase-gates/
│       ├── PHASE_00_GATE.md
│       ├── PHASE_01_GATE.md
│       └── ...
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
└── releases/
```

The actual structure may evolve, but architectural changes must be documented and approved through change control.

---

# 4. TEMPORAL MODEL

## 4.1 Clock responsibilities

**PhysicalClock**
- Provides actual UTC time.
- Used for production scheduling and factual timestamps.

**MonotonicClock**
- Measures elapsed time.
- Used for timeouts, durations and bounded waiting.

**TestClock**
- Used only in automated tests.
- Allows deterministic testing of future and historical temporal scenarios.
- Must never be exposed as a production clock selection.

## 4.2 Capture request

Implement:

`commit_capture(URL, target_datetime)`

The operation must:

1. Validate the URL and target.
2. Obtain one immutable UTC temporal anchor.
3. Create a unique request ID.
4. Persist the request and its target.
5. Emit `CaptureRequested`.
6. Emit `CaptureScheduled`.
7. Generate the projection immediately.
8. Persist the projection and its provenance.
9. Return the request status without waiting for physical capture.

A request must remain recoverable after application restart.

## 4.3 Event sequence

Implement and persist the following lifecycle:

```text
CaptureRequested
       |
CaptureScheduled
       |
ProjectionGenerated
       |
CaptureDue
       |
CaptureStarted
       |
MediaCaptured
       |
MediaStored
       |
MediaVerified
       |
CaptureCompleted
       |
ProjectionReconciled
```

Failure and recovery events:

```text
CaptureWindowMissed
CaptureFailed
CaptureRetryScheduled
CaptureRecoveryStarted
CaptureRecoveryCompleted
ReconciliationFailed
```

Events must have unique IDs, timestamps, request references and sufficient metadata for reconstruction.

---

# 5. EVENT SOURCING AND CAUSAL DEPENDENCIES

Implement an append-oriented Event Store using SQLite.

Each event must include, at minimum:

- Event ID.
- Event type.
- Aggregate/request ID.
- UTC timestamp.
- Event schema version.
- Payload.
- Causal references.
- Correlation ID.
- Idempotency key where applicable.

## 5.1 DAG

Use a Directed Acyclic Graph for causal dependencies between events and processing operations.

The DAG must:

- Represent dependency relationships.
- Reject invalid causal cycles.
- Preserve causal references.
- Support topological ordering where required.
- Distinguish event chronology from causal dependency.

Do not assume that every temporal relationship is a DAG. If a domain relationship requires cycles, model it separately instead of forcing it into the causal graph.

## 5.2 CQRS

Separate:

- Write model: immutable event history.
- Read models: timeline, request status, media catalog, reconciliation results and system monitor.

Read models must be rebuildable from the event history.

## 5.3 Idempotency

Repeated processing of the same event must not:

- Create duplicate captures.
- Duplicate stored artifacts.
- Duplicate completed requests.
- Generate contradictory reconciliation records.

Implement idempotency keys and recovery tests.

---

# 6. DETERMINISTIC PROJECTION ENGINE

Build a projection engine that creates an immediate representation of a future capture request.

The projection must contain:

- Request ID.
- Original URL.
- Immutable target timestamp.
- Projection creation timestamp.
- Temporal anchor.
- Projection status.
- Projection algorithm version.
- Renderer version.
- Known evidence references.
- Applicable causal dependencies.
- Integrity metadata.

The projection must be clearly marked as unobserved.

Do not create a fake screenshot of the future website.

If a projection uses a visual representation, it must communicate the request's temporal structure and known information, not invent the future page contents.

Determinism requirements:

- Same normalized inputs.
- Same algorithm version.
- Same rendering rules.
- Controlled rendering environment.

These must produce equivalent logical projections.

Byte-identical rendering is only required when fonts, assets, renderer and dependencies are controlled and documented.

Tests must verify reproducibility, immutability and persistence.

---

# 7. FACTUAL OBSERVATION ENGINE

Implement Playwright-based capture.

Requirements:

- One browser worker by default.
- Isolated browser context per capture.
- Bounded navigation and wait conditions.
- Configurable timeout and retry policy.
- Original and final URL tracking.
- Actual UTC capture timestamp.
- Screenshot dimensions and format.
- SHA-256 calculation.
- Durable media storage.
- Post-storage hash verification.
- Error and recovery event recording.

Never allow a timeout or failed navigation to produce a successful observation.

Never silently reuse an old screenshot as a new observation.

Every retry must be traceable to the original request.

---

# 8. RECONCILIATION ENGINE

Compare the projection with the actual observation.

The reconciliation record must include:

- Request ID.
- Projection artifact ID.
- Observation artifact ID.
- Projection algorithm version.
- Observation timestamp.
- Target timestamp.
- Actual capture timestamp.
- Temporal deviation.
- Observation integrity status.
- Projection provenance.
- Reconciliation outcome.
- Failure reason, when applicable.

Reconciliation must never erase or overwrite the projection.

It must create a new record linking both artifacts.

Distinguish at least:

- Reconciled.
- Reconciled with differences.
- Pending observation.
- Observation unavailable.
- Integrity failure.
- Reconciliation failed.

The application must explain why a reconciliation result was produced.

---

# 9. MEDIA STATUS MODEL

Use these product-level media states:

| State | Meaning |
|---|---|
| `PROJECTED` | A deterministic projection exists. |
| `OBSERVED` | A factual capture exists and has been verified. |
| `REPLAYED` | A historical representation has been reconstructed. |
| `UNAVAILABLE` | The requested factual media could not be obtained. |

Do not treat these states as interchangeable.

The UI must always distinguish projected material from factual observations.

---

# 10. PHASE 7 — DUAL-TIME WEB CAPTURE

Use https://httpbin.org/html under the corrective specification at the end of this Harness. Phase 6.3 independent approval is required before live execution. Ordinary public screenshots need no separate permission or formal policy review. Historical Time.is and Timeanddate records remain unchanged.

# 11. LONG-HORIZON TESTING

Validate scheduling from +1 to +7 days.

Required capabilities:

- Persist future targets.
- Restart the application.
- Recover pending requests.
- Preserve immutable targets.
- Prevent duplicate scheduling.
- Generate projections immediately.
- Capture only when the physical window arrives.
- Recover from missed windows.
- Preserve the full event history.
- Reconcile after factual observation.

Automated tests using `TestClock` can verify temporal logic, recovery and scheduling behavior.

They cannot certify that seven real days have physically elapsed.

A separate operational test must establish real-time long-horizon behavior.

---

# 12. WINDOWS DESKTOP GUI

Build a usable PySide6 desktop application.

Required views:

## Capture Request
- URL input.
- Target date and time.
- Submit request.
- Immediate projection confirmation.

## Projection Viewer
- Projection artifact.
- Target time.
- Projection provenance.
- Clear unobserved status.

## Timeline
- Requests.
- Scheduled events.
- Capture events.
- Failures.
- Reconciliation events.

## Observation Viewer
- Factual screenshot.
- Actual capture time.
- URL metadata.
- SHA-256 and integrity status.

## Reconciliation Viewer
- Projection and observation side by side.
- Temporal deviation.
- Differences.
- Reconciliation outcome.

## System Monitor
- Scheduler status.
- Browser worker status.
- Pending requests.
- Failed requests.
- Database health.
- Storage usage.
- Memory usage.
- Recovery status.

The UI must remain responsive while capture operations run.

---

# 13. RESOURCE CONSTRAINTS

Target environment: Windows computer with approximately 4 GB RAM.

Requirements:

- One browser worker by default.
- Avoid unnecessary browser instances.
- Use bounded queues.
- Close browser contexts after capture.
- Avoid keeping full-resolution images in memory unnecessarily.
- Use disk-backed media storage.
- Use SQLite transactions appropriately.
- Monitor memory consumption, including browser subprocesses.
- Record startup time and basic resource measurements.

Document measured resource usage and known limitations.

Do not claim compliance based only on estimated memory usage.

---

# 14. TEST STRATEGY

Implement layered testing.

## Unit tests
- Clock behavior.
- Event validation.
- Causal graph.
- Projection determinism.
- Immutable targets.
- State transitions.
- SHA-256.
- Idempotency.

## Integration tests
- SQLite persistence.
- Event Store.
- Media storage.
- Recovery.
- CQRS read models.
- Scheduler.
- Reconciliation.

## End-to-end tests
- Request submission.
- Immediate projection.
- Factual capture.
- Media verification.
- Reconciliation.
- GUI workflows.

## Regression tests
Run the relevant existing suite after every meaningful change.

## Recovery tests
- Application restart.
- Interrupted capture.
- Incomplete media write.
- Missed capture window.
- Duplicate event delivery.
- Database recovery.
- Reconciliation recovery.

## Test reporting

Every test must be categorized:

- `PASS`
- `FAIL`
- `BLOCKED`
- `NOT_RUN`
- `SKIPPED`

Only executed and successful tests count as PASS.

Maintain a machine-readable test report and a human-readable summary.

---

# 15. PHASED DEVELOPMENT PLAN

Work through the following phases in order.

| Phase | Scope |
|---|---|
| 0 | Discovery and Environment Validation |
| 1 | Architecture Freeze |
| 2 | Temporal Core |
| 3 | Persistence and Recovery |
| 4 | Deterministic Projection |
| 5 | Factual Observation |
| 6 | Reconciliation |
| 6.1 | HTTP Access Resilience |
| 6.2 | Access Forensics and Deep Observability |
| 6.3 | Multi-Provider Observation and Capture |
| 7 | Authorized External Time Reference Integration |
| 8 | Long-Horizon Scheduling and Recovery |
| 9 | GUI |
| 10 | Packaging |
| 11 | Release Certification |

A phase may contain multiple Agile sprints.

Sprints organize implementation work; they do not replace the phase approval process.

---

# 16. PHASE GATE GOVERNANCE

No phase is complete merely because its code has been written.

## 16.1 Phase statuses

Every phase must have exactly one current status:

- `NOT_STARTED`
- `IN_PROGRESS`
- `PENDING_REVIEW`
- `PASS`
- `FAIL`
- `BLOCKED`

## 16.2 Review decisions

The Team Lead must issue one of:

- `APPROVED`
- `REJECTED`
- `RETURN_FOR_CORRECTION`

## 16.3 Conditions required for PASS

A phase can receive PASS only when:

1. All mandatory scope items are implemented.
2. All mandatory tests have been executed successfully.
3. Regression tests have passed.
4. No unresolved critical blocker remains.
5. Required documentation has been updated.
6. GitHub checkpoint has been committed and pushed, where remote access is available.
7. Evidence is attached to the phase report.
8. Team Lead review is recorded as APPROVED.

A phase must not receive PASS if any mandatory test is `FAIL`, `BLOCKED`, `NOT_RUN` or `SKIPPED`.

## 16.4 Team Lead review

The Team Lead must review:

- Requirements coverage.
- Architecture compliance.
- Code changes.
- Test evidence.
- Regression results.
- Security implications.
- Data integrity.
- Documentation.
- GitHub checkpoint.

The reviewer must not merely repeat the implementer's conclusion.

If the environment supports multiple agents, use a separate reviewer agent with access to the implementation, tests and reports.

If an independent reviewer is unavailable, explicitly report that limitation. Do not pretend that self-review is independent.

## 16.5 Phase transition

Use this exact workflow:

```text
IMPLEMENTATION
      |
TEST EXECUTION
      |
REGRESSION TESTS
      |
PHASE REPORT
      |
PENDING_REVIEW
      |
TEAM LEAD REVIEW
      |
   APPROVED?
    /     \
  NO       YES
  |         |
FAIL /     PASS
RETURN       |
  |         |
CORRECTIVE   |
ACTIONS      |
  |         |
RETEST       |
  |         |
REVIEW       |
  |         |
  +----------+
            |
     NEXT PHASE
```

When a phase receives PASS and the required review is recorded, advance automatically to the next phase.

The Project Owner delegates ordinary phase-to-phase advancement to this governance process. Do not ask the user to approve every routine phase transition.

Stop only when a genuine blocker, missing authorization, destructive action, unresolved critical issue or unavailable independent review makes continuation unsafe or invalid.

## 16.6 Mandatory phase reports

Create:

`docs/PHASE_GATE_REGISTER.md`

And one report per phase:

`docs/phase-gates/PHASE_XX_GATE.md`

Every report must include:

```text
Phase:
Scope:
Current status:
Implementation summary:
Files changed:
Tests executed:
Tests passed:
Tests failed:
Tests blocked:
Tests not run:
Regression results:
Known limitations:
Git commit:
GitHub push status:
Evidence:
Team Lead decision:
Reviewer identity or role:
Review findings:
Corrective actions:
Approval timestamp:
Next phase authorization:
```

Preserve historical reports. Never overwrite a previous phase decision to hide a failure or correction.

---

# 17. GITHUB VERSION CONTROL AND DEVELOPMENT CONTINUITY

GitHub is a mandatory part of the engineering workflow.

The project must be recoverable and resumable from another development environment, computer or agent.

## 17.1 Repository setup

At the beginning of Phase 0:

1. Inspect the current project directory.
2. Inspect existing Git status and remotes.
3. Preserve existing repository history if present.
4. If Git is not initialized, initialize it.
5. Create a GitHub repository named `TMO` if an appropriate repository does not already exist.
6. Make the repository private by default.
7. If GitHub authentication is unavailable, report the exact limitation and provide the user with the minimum required setup steps.
8. Never create a public repository without explicit authorization.

Use the authenticated GitHub CLI or another available authorized Git workflow.

Do not request or expose personal access tokens in source files, prompts, logs or commits.

## 17.2 Branch strategy

Use:

- `main`: stable, approved development.
- `develop`: integration branch.
- `feature/phase-XX-description`: phase-specific work.
- `fix/description`: corrective work.
- `release/version`: release preparation.

Do not commit unfinished work directly to `main`.

Do not rewrite published history or force-push unless explicitly authorized and technically necessary.

## 17.3 Commit policy

Commit at meaningful checkpoints:

- Initial repository setup.
- Architecture approval.
- Each completed feature group.
- Each test milestone.
- Each phase review.
- Each corrective action.
- Windows packaging.
- Release certification.

Use descriptive commit messages, for example:

```text
phase-02: implement physical and monotonic clocks
phase-03: add SQLite event persistence
phase-04: implement deterministic projection engine
phase-05: add factual Playwright capture
phase-06: implement media reconciliation
phase-07: add authorized time-reference integration test
phase-09: implement desktop timeline
phase-10: package Windows executable
phase-11: complete release certification
```

Every phase report must reference the relevant commit hash.

## 17.4 Remote synchronization

After each approved phase:

1. Commit the completed phase.
2. Push the branch to GitHub.
3. Verify the remote contains the expected commit.
4. Record the remote URL and commit hash in the phase report.
5. Confirm the repository can be cloned or checked out from the remote.

Push intermediate checkpoints when they materially improve recoverability, not only at the end of a phase.

If a push fails, preserve the local commit and report the remote synchronization failure. Do not claim remote backup succeeded.

## 17.5 GitHub Actions

Create a CI workflow that runs on pull requests and relevant pushes.

At minimum:

- Install supported Python version.
- Install pinned dependencies.
- Run static checks.
- Run unit tests.
- Run integration tests that do not require external live services.
- Generate test reports.
- Preserve relevant artifacts.

The authorized live time-reference test must be an explicit workflow or manual operational test. Do not make ordinary CI depend on an external website being available.

## 17.6 Security and repository hygiene

The following must never be committed:

- Passwords.
- API keys.
- Access tokens.
- Browser session credentials.
- Private personal data.
- Unnecessary raw browsing data.
- Local database files containing sensitive information.
- Temporary files.
- Unreviewed environment files.

Implement `.gitignore` and, where available, secret scanning.

Use GitHub Secrets or an equivalent secure mechanism for CI credentials.

## 17.7 Continuation from another development point

Maintain these files as the authoritative project continuity record:

- `README.md`
- `AGENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/PHASE_GATE_REGISTER.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/GITHUB_WORKFLOW.md`
- Latest phase report.
- Latest test report.

At the start of every new development session or agent handoff:

1. Read `AGENTS.md`.
2. Read the README.
3. Inspect current branch and Git status.
4. Fetch and inspect the remote repository.
5. Identify the latest approved phase.
6. Read its gate report.
7. Identify incomplete work and open corrective actions.
8. Run the relevant baseline tests.
9. Continue from the last verified checkpoint.

Never assume that a previous agent's claimed progress is correct without inspecting the repository and evidence.

Create a `docs/DEVELOPMENT_HANDOFF.md` after every phase. It must describe:

- Current phase.
- Last approved phase.
- Active branch.
- Latest commit.
- Last successful test run.
- Pending tasks.
- Known defects.
- Blockers.
- Exact next action.

This file must make it possible for a different agent to continue without relying on undocumented conversation history.

---

# 18. AGILE ENGINEERING WORKFLOW

Use the task states:

```text
BACKLOG
READY
IN_PROGRESS
TESTING
REVIEW
DONE
BLOCKED
REJECTED
RETURNED_FOR_CORRECTION
```

Each task must have:

- Unique ID.
- Phase.
- Description.
- Acceptance criteria.
- Dependencies.
- Assigned functional role.
- Test requirements.
- Current status.
- Evidence.
- Related commit.

## Functional engineering roles

Assign these responsibilities, using agents or clearly separated work sessions where possible:

1. Engineering Orchestrator.
2. Technical Lead / Software Architect.
3. Temporal Systems Engineer.
4. Media and Projection Engineer.
5. Infrastructure and Persistence Engineer.
6. QA / Test Engineer.
7. GUI and Release Engineer.
8. Team Lead / Reviewer.
9. Project Owner.

A single agent may perform multiple implementation roles if necessary, but must not claim independent review when it reviews its own work.

---

# 19. WINDOWS EXECUTABLE AND RELEASE

The final application must be packaged using PyInstaller.

Required checks:

- Clean build.
- Correct application entry point.
- Dependencies included.
- Browser runtime requirements documented and validated.
- Application launches on the target Windows environment.
- Database initializes correctly.
- Request and projection workflow works.
- Observation workflow works.
- Media verification works.
- Reconciliation workflow works.
- Restart recovery works.
- GUI remains responsive.
- No development-only dependency is required to launch the packaged application.

The executable must be tested independently of the development Python environment.

Create a release directory containing:

- Executable.
- Version information.
- Release notes.
- Test report.
- Known limitations.
- SHA-256 checksum.
- Build instructions.
- Installation and usage instructions.

Do not certify the release merely because PyInstaller produced a file.

---

# 20. FINAL RELEASE CERTIFICATION

Phase 11 must verify the complete system.

The release cannot be certified until:

- All required phase gates have PASS.
- The architecture matches the approved design.
- Required unit and integration tests pass.
- Live time-reference integration has an honest result.
- Long-horizon limitations are explicitly documented.
- Recovery and integrity tests pass.
- GitHub contains the final source checkpoint.
- Windows executable has been independently launched and tested.
- Final test evidence is available.
- Known limitations are documented.

A test that requires real elapsed time must not be marked physically certified until that time has actually elapsed and the operational test has completed.

## Final delivery report

Create:

`docs/FINAL_DELIVERY_REPORT.md`

Include:

1. Project version.
2. Final Git commit.
3. GitHub repository reference.
4. Approved phase history.
5. Test summary.
6. Live integration result.
7. Long-horizon result.
8. Recovery result.
9. SHA-256 verification.
10. Windows executable path.
11. Executable validation results.
12. Resource measurements.
13. Known limitations.
14. Unresolved issues.
15. Release certification decision.

Final status must be one of:

- `CERTIFIED`
- `NOT_CERTIFIED`
- `BLOCKED`

Never label a partially completed or unverified build as certified.

---

# 21. EXECUTION INSTRUCTIONS

Start with Phase 0.

Do not attempt to implement the entire system in one uncontrolled code-generation step.

For each phase:

1. Inspect existing code and documentation.
2. Identify the exact scope.
3. Create or update the task backlog.
4. Implement the phase.
5. Run tests.
6. Run regressions.
7. Inspect failures.
8. Correct defects.
9. Update documentation.
10. Create Git checkpoint.
11. Push to GitHub when authenticated and authorized.
12. Generate the phase report.
13. Request Team Lead review.
14. Record the review decision.
15. Advance automatically only after valid PASS.

Do not stop after producing an implementation plan. Continue through the authorized phases until the executable is built and the release decision is documented.

Do not ask the user to approve ordinary phase transitions.

Stop and request intervention only when an actual blocker requires user input, such as missing credentials, unavailable external authorization, destructive operations, unresolved critical design conflicts or a required independent reviewer that cannot be provided.

When blocked:

- Preserve all completed work.
- Commit safe checkpoints.
- Push when possible.
- Document the blocker.
- State exactly what is needed to resume.
- Do not fabricate progress.

---

# 22. FIRST ACTION

Begin by inspecting the current development environment and repository.

Determine:

- Whether the TMO repository already exists.
- Whether Git is initialized.
- Whether a GitHub remote exists.
- Whether GitHub authentication is available.
- Whether the Windows development environment meets the basic requirements.
- Whether any previous implementation or tests can be recovered.

Preserve existing work.

Then produce:

1. `docs/PHASE_GATE_REGISTER.md`
2. `docs/ARCHITECTURE.md`
3. `docs/GITHUB_WORKFLOW.md`
4. `docs/DEVELOPMENT_HANDOFF.md`
5. Phase 0 task backlog.
6. Initial test and environment report.

Submit Phase 0 for Team Lead review.

**Do not begin Phase 1 until Phase 0 has a documented PASS.**

The ultimate objective is not merely to generate code. It is to deliver a traceable, recoverable, tested and validated Windows application with a complete engineering history in GitHub.

## Historical Phase 6.2 execution checkpoints

Stages 0–4 have recorded user approval. Stage 5 awaits Team Lead review of the local fixture matrix and its limitations. Consult [the gate](phase-gates/PHASE_6_2_GATE.md) and [Stage 5 evidence](phase-gates/PHASE_6_2_STAGE_5_GATE.md) before continuing. Stages 6–8 and Phase 7 remain gated.

## Phase 6.2 Stage 6 checkpoint

Stages 0–5 have recorded user approval. Stage 6 awaits review of reporting evidence. Consult [the gate](phase-gates/PHASE_6_2_GATE.md) and [Stage 6 evidence](phase-gates/PHASE_6_2_STAGE_6_GATE.md). Stages 7–8 and Phase 7 remain gated.

## Phase 6.2 Stage 7 checkpoint

Stages 0–6 have recorded user approval. Stage 7 awaits review of [performance evidence](phase-gates/PHASE_6_2_STAGE_7_GATE.md). Stage 8 and Phase 7 remain gated.

## Current Phase 6.2 governance

Phase 6.2 is the required forensic and observability gate for Phase 7. Stage decisions and evidence are recorded in [the gate](phase-gates/PHASE_6_2_GATE.md). Stage 8 awaits review and the final phase gate remains pending. Use `python scripts/check_phase_6_2_harness.py` to validate the phase sequence and required records.

Phase 7 requires documented permission for automated access and evidence retention, actual external observation, UTC timestamps, verified media, reconciliation, restart recovery and independent review. Local fixtures cannot establish external connectivity or permission. Preserve historical Time.is failures. Timeanddate remains BLOCKED until permission is documented. Phase 8 requires Phase 7 PASS and APPROVED. Do not execute external Phase 7 tests during Phase 6.2.

## Phase 6.2 final gate

Stages 0–8 have user-supplied approvals. Stage 9 assessment is BLOCKED on documented coverage gaps and pending independent review. Follow [the final assessment](phase-gates/PHASE_6_2_FINAL_REVIEW.md). Phase 7 execution remains prohibited until Phase 6.2 PASS and APPROVED and external access and retention permission are documented.

## Phase 6.2 corrective review

The user authorized corrective work following the blocked assessment. [Corrective evidence](phase-gates/PHASE_6_2_CORRECTIVE_GATE.md) records 101/101 local tests and a passing benchmark. Final independent review remains pending. Phase 7 requires Phase 6.2 PASS and APPROVED and documented permission for external access and retention.

## Current checkpoint — Phase 7

User-supplied final APPROVED records Phase 6.2 PASS at corrective checkpoint c9adaa0. Separate independent technical reviewer identity and findings were not supplied. Phase 7 offline projection planning is available through `python scripts/prepare_phase07_reference.py --plan-local <new-directory>`. The command performs no live capture. Default preflight exits 2 while external permission is missing. Timeanddate capture and retention require documented permission. Phase 7 remains BLOCKED and Phase 8 remains gated. Historical Time.is evidence stays unchanged.

## Phase 6.3 — Multi-provider gate

Phase 7 requires Phase 6.3 PASS and independent Team Lead APPROVED in [the gate](phase-gates/PHASE_6_3_GATE.md). Phase 6.3 does not grant external authorization. Movement 0 is approved by the user. Movement 1 awaits review. Use the existing browser, access policy, forensic and persistence paths. Keep discovery, structured data and screenshots distinct.

Movement 1 user APPROVED. Movement 2 adapters await independent review. The Phase 6.3 gate tracks decisions and limitations. Provider authorization callbacks require documented scope. No external source is authorized by these adapters.

Movement 2 user APPROVED at ad11e22. Movement 3 source policy, registry and planner await independent review. Policies contain non-secret references and require operator-controlled storage. No external source is authorized by default.

Movement 3 user APPROVED at 9ccbb22. Movement 4 orchestration awaits independent review. Use the orchestrator for new provider execution. Legacy direct entry points are not yet covered by the shared fence. Phase 7 remains blocked.

Movement 4 user APPROVED at f8af42c. Movement 5 type compatibility and evidence validation await independent review. Phase 7 remains blocked.

Movement 5 user APPROVED at 4b99fa5. Movement 6 normalized persistence awaits independent review. Preserve historical browser data and distinguish DISCOVERED, OBSERVED and UNAVAILABLE. Phase 7 remains blocked.

Movement 6 user APPROVED at ed613e4. Movement 7 shared capture fencing awaits independent review. Use the durable fence for every provider and legacy browser execution. An interrupted claim remains uncertain; do not retry it automatically. Phase 7 remains blocked.

Movement 7 user APPROVED at afbd925. Movement 8 media staging and restart integrity verification await independent review. Verify stored bytes before using evidence. Phase 7 remains blocked.

Movement 8 user APPROVED at 07322b3. Movement 9 typed reconciliation awaits independent review. Require verified matching evidence and preserve provider provenance. Discovery cannot satisfy factual capture. Phase 7 remains blocked.

Movement 9 user APPROVED at 7c06ece. Movement 10 failure classification and alternative evaluation await independent review. Preserve main-document and subresource distinctions. Denial never authorizes automatic provider switching. Phase 7 remains blocked.

Movement 10 user APPROVED at c462aa8. Movement 11 controlled scenario matrix awaits independent review. Run python scripts/run_phase_6_3_matrix.py for scenario evidence. Local fixtures do not authorize external access. Phase 7 remains blocked.

Movement 11 user APPROVED at 92e688f. Movement 12 Windows benchmark awaits independent review. Default to one browser worker and sequential providers. Phase 7 remains blocked.

Movement 12 user APPROVED at 0654f60. Movement 13 external source policy matrix awaits review. Calendarr permission is unknown and Time.is prohibits automation. Keep both blocked. Timeanddate remains the separately gated Phase 7 candidate.

## Phase 6.3 current checkpoint

Movement 13 user APPROVED at 6c8cc7d. Movement 14 documentation integration awaits review. Earlier movement status entries describe their historical checkpoints. The [Phase 6.3 gate](phase-gates/PHASE_6_3_GATE.md) and [register](PHASE_GATE_REGISTER.md) contain current decisions.

Run `python scripts/check_phase_6_3_docs.py` and `python scripts/check_phase_6_3_source_matrix.py` for offline checks. Use the shared capture fence, typed evidence, verified manifests and read-only history. Time.is automation remains prohibited and Calendarr authorization remains unknown. Phase 7 uses the separately gated httpbin candidate after Phase 6.3 PASS, independent APPROVED and source policy review. Phase 8 remains gated.

## Phase 6.3 final assessment

Movement 14 user APPROVED. The [final assessment](phase-gates/PHASE_6_3_FINAL_REVIEW.md) records fresh local evidence and remaining independent review. Phase 6.3 remains PENDING_REVIEW. Phase 7 remains BLOCKED pending approval and external authorization.


## Phase 7 corrective specification — Dual-Time Web Capture

The active candidate is https://httpbin.org/html. This replaces the Timeanddate candidate for future Phase 7 work. Preserve historical Time.is and Timeanddate records. Neither is a fallback.

Project immediately, schedule two physical observations, verify and preserve actual media, reconcile and reconstruct through read-only replay. Retrocausal media collapse means associating later factual evidence with the immutable original projection. It never means predicting or fabricating future content.

### Entry and source policy

Phase 6.2 and 6.3 require recorded independent approval and PASS. Project Owner approval is recorded separately. Ordinary low-volume screenshots of public pages and local storage need no separate permission, formal policy review or retention plan. Respect applicable access restrictions and server responses. Do not bypass access controls or substitute other sites.

### Execution contract

Use one PhysicalClock T0 for one request with independent capture IDs at T0+150 and T0+210 seconds. Persist both targets and immediate projections before browser launch. Keep the short-horizon integration interface separate from production +1 to +7 day validation. TestClock is restricted to automated tests.

Reuse the scheduler, capture fence, browser provider, HTTP resilience, forensic diagnostics, media staging, SQLite Event Store, DAG, reconciliation and history reader. No crawling or new provider platform.

For each capture persist the request, schedule, projection, due event, durable claim and start before opening the browser. Record actual capture UTC, requested and final URL, available navigation status, provider and browser identity, PNG dimensions, artifact reference, SHA-256, capture ID and correlation lineage. Store and verify media before completion. Append reconciliation events only for compatible verified evidence. Preserve original targets and projections and update the read model. Identical image hashes may represent independent captures.

Recover before T0, between captures and after staging. Detect interrupted persistence and corrupted artifacts. Duplicate scheduling and dispatch must not produce another physical execution. An uncertain execution without durable evidence remains unresolved and requires explicit recovery. Replay never initiates network access.

### Validation and gate

Audit reusable components, validate source policy, implement minimal integration, test with local fixtures, then perform authorized live capture and reconcile both observations. Test real local PNG generation, navigation response, dimensions, timestamps, hash verification, restart, corruption, idempotency, lineage and read-only replay. Run the complete regression suite.

Report URL policy, connectivity, browser navigation, projection, both offsets, both observations, persistence, SHA-256, duplicate protection, restart recovery, reconciliation, replay, regression and Team Lead review separately. Use PASS, FAIL, BLOCKED, NOT_RUN or PENDING_REVIEW. Local fixtures cannot prove external capture. Phase 7 requires both authorized factual observations and independent approval. Phase 8 remains gated.

Readiness evidence is in [the audit](audits/PHASE_7_DUAL_TIME_READINESS.md). Current execution remains BLOCKED pending independent Phase 6.3 review.

## Phase 6.3 review decision

Phase 6.3 PASS. Project Owner approved and a separate AI Team Lead reviewer approved the technical scope at 7e84e3e. No human independent signoff was supplied. Phase 7 may proceed with the httpbin dual-time specification. Phase 7 PASS and independent review remain prerequisites to Phase 8.

## Phase 7 dual-time checkpoint

Both httpbin physical captures and reconciliation succeeded. Phase 7 is PENDING_REVIEW. Complete dedicated interrupted-run recovery verification and independent review before PASS. Phase 8 remains gated. See docs/phase-gates/PHASE_07_GATE.md for evidence.

## Phase 7 final approval

Phase 7 PASS. Project Owner and separate AI Team Lead approved the corrected checkpoint. Independent regression passed 170/170. Phase 8 is eligible to start. See the Phase 7 gate and independent review.

## Phase 8 initial checkpoint

Phase 8 IN_PROGRESS. Daily +1 through +7 day projections use production admission and deterministic child identities. Local regression 171/171 PASS. Dedicated recovery integration tests and real elapsed-time certification remain outstanding. See [gate](phase-gates/PHASE_08_GATE.md).

## Phase 8 revised validation scope

Project Owner shortened physical validation to T0+10 and T0+15 minutes. Preserve the production design horizon of +1 through +7 days and verify its boundaries with automated tests. The isolated validation runner must capture actual media, verify integrity, reconcile and replay. Seven real elapsed days are outside this revised gate. See the Phase 8 gate for evidence and remaining review.

## Phase 8 revised validation checkpoint

Physical +10 and +15 minute captures reconciled and verified. Regression 172/172 PASS. Seven-day design limits remain enforced. Phase 8 PENDING_REVIEW; Phase 9 remains gated. See the Phase 8 gate for evidence.

## Phase 8 final approval

Phase 8 PASS. Project Owner and separate AI Team Lead approved the revised scope at 88bd7c1. Independent regression 172/172 PASS. Phase 9 may start. Seven-day physical operation remains outside the revised validation scope. See the Phase 8 gate.

## Phase 9 desktop checkpoint

Phase 9 IN_PROGRESS. PySide6 workspace and local projection submission are available through scripts/run_tmo_desktop.py after installing the desktop extra. Regression 173/173 PASS. Operational dispatch, recovery controls, native Windows verification and review remain pending. See the Phase 9 gate.


## Phase 9 corrective execution — Windows/Qt reliability

The independent AI reviewer returned RETURN_FOR_CORRECTION at a169566. The separate Windows/Qt expert recommends durable outcomes and safe recovery before native visual validation. Phase 9 remains IN_PROGRESS and Phase 10 stays gated.

### P0 — Durable dispatcher outcomes

Extend the existing dispatcher and SQLite Event Store. Record missed windows and dispatch failures once per capture with original target, window, actual UTC and a sanitized reason. Check the capture fence before classifying a request as missed. Persist outcomes across restart and expose them in Diagnostics and Recovery. Keep credentials and raw exceptions out of the UI. Test repeated polling and restart without duplicate events.

### P1 — Recovery and reconciliation

Reuse CaptureFence.inspect and recover_media. Add explicit evidence verification and operator disposition actions. Permit retry only for a classified failure with the existing authorized recovery lineage, same provider and original open window. Block uncertain, completed and expired captures from automatic retry. Record authorization and outcome durably. Display target UTC, actual capture UTC, deviation and integrity outcome beside the projection.

Test restart after missed, failed, claimed, staged and completed captures. Verify corruption rejection, denied authorization, idempotent recovery and no duplicate browser launches. Preserve SHA-verified previews and clear stale images.

### P2 — Qt lifecycle

Keep browser execution off the GUI thread. Deliver sanitized worker outcomes to the UI through queued signals or bounded polling. Avoid full history scans every second. On shutdown cancel only unstarted work and preserve uncertainty for active work. Test responsiveness and shutdown with a controlled worker.

### P3 — Native Windows validation

Verify at 100%, 125%, 150% and 200% display scaling where available. Check resizing, keyboard Tab/Shift-Tab/Enter/Escape, visible focus, contrast, accessible names and screen-reader navigation. Inspect real stored PNGs and reconciliation details. Record actual environment, screenshots and results. Mark unavailable configurations NOT_RUN and document the limitation. Offscreen smoke tests alone cannot establish native visual quality.

### Gate and handoff

Run the complete regression suite and preserve evidence. Record scope, commit, test commands, results, limitations and reviewer decision in the Phase 9 gate. Request independent technical re-review after corrections. Project Owner approval and reviewer approval remain separate. Phase 10 starts only after Phase 9 PASS and recorded approval.


## Phase 9 corrective re-review — accessibility and live state

Independent AI review of 477d1a3 returned RETURN_FOR_CORRECTION. Regression passed 177/177. Phase 9 remains IN_PROGRESS and Phase 10 stays gated.

### 1. Refresh and reconciliation outcomes

Refresh the current view when persisted events change, preserving selection and keyboard focus. Surface unsuccessful reconciliation results from dispatcher jobs in durable, sanitized diagnostics. Test updates without navigating away and verify failures after restart.

### 2. Qt accessibility

Set accessible names and descriptions on navigation, inputs, preview, tables and recovery controls. Use label buddies and explicit tab order where needed. Ensure visible focus, keyboard activation and focus restoration after dialogs. Use text for status and errors alongside color.

### 3. Native Windows acceptance

Navigate all pages with Tab, Shift+Tab, arrows, Enter, Space and Escape. Check for keyboard traps and logical focus order. With Windows Narrator, verify meaningful announcements of page names, field labels, checkbox states, selected rows, recovery confirmations and errors. Verify focus returns after dialogs.

Test actual Windows display settings at 100%, 125%, 150% and 200% where available. Check resizing, clipping and legibility. Record unavailable configurations as NOT_RUN. Windows Accessibility Insights may supplement UI Automation inspection. Qt scale-factor smoke probes alone do not verify Narrator or native display settings.

### 4. Close the gate

Run automated accessibility and live-refresh tests, full regression and documented native checks. Record environment, reviewed commit, commands, results, limitations and reviewer decision in the Phase 9 gate. Request independent technical re-review after corrections. Keep owner approval separate. Start Phase 10 only after Phase 9 PASS and recorded approval.


## Phase 9 final accessibility acceptance

Independent re-review of 579ff77 returned RETURN_FOR_CORRECTION. The full regression passed 178/178. Live refresh, reconciliation reporting and Qt accessibility metadata passed review. Phase 9 remains IN_PROGRESS.

### Complete native acceptance

1. Open the Windows desktop application in a signed-in interactive session. Record Windows, Qt, display scale and Narrator versions.
2. Traverse every page with Tab, Shift+Tab, arrow keys, Enter, Space and Escape. Check visible focus, logical order and dialog focus restoration.
3. Enable Windows Narrator. Verify page names, field labels, checkbox state, selected rows, recovery confirmations and errors are announced meaningfully. Record observed results and any defects.
4. Test actual Windows display scaling at 100%, 125%, 150% and 200% where available. Check resizing, clipping and legibility. Record unavailable configurations as NOT_RUN.
5. Add accessible descriptions to recovery controls. Use Windows Accessibility Insights to inspect UI Automation properties if available. Verify status information remains understandable without color.
6. Correct defects, rerun regression and native smoke, and record the reviewed commit and independent decision in the Phase 9 gate.

Qt scale-factor and automated Tab/Backtab probes supplement native acceptance. They cannot establish Narrator announcements or actual Windows display settings. If interactive verification is unavailable, record the blocker and retain IN_PROGRESS. Phase 10 requires Phase 9 PASS and recorded approval.


## Phase 9 — Option A native Windows acceptance

Retain the full native acceptance scope. Phase 9 stays IN_PROGRESS until evidence and independent technical approval are recorded.

### Preparation

Use the committed desktop application in a signed-in interactive Windows session. Install the desktop extra and launch `python scripts/run_tmo_desktop.py`. Record commit, Windows build, Qt/Python versions, display resolution, actual scaling and Narrator version. Use a dedicated test data directory or account where possible. Avoid exposing credentials or private browsing data in evidence.

### Keyboard acceptance

1. Start from the window and traverse every page using Tab, Shift+Tab, arrow keys, Enter and Space. Use Escape to dismiss dialogs.
2. Verify visible focus, logical order, navigation selection, editable URL and UTC fields, capture opt-in, table row navigation and all recovery actions.
3. Open and dismiss the recovery authorization dialog. Verify focus returns to the initiating control. Confirm rejected actions explain their outcome and never repeat uncertain captures.
4. Record PASS or FAIL per page and action with actual observations. Capture defects and retest after correction.

### Narrator and UI Automation

1. Enable Windows Narrator with Windows+Ctrl+Enter in the interactive session. Navigate the application using keyboard and Narrator commands.
2. Verify page names, field labels, checkbox state, table selections, preview descriptions, recovery confirmation and errors are announced meaningfully. Verify status is understandable without color.
3. Use Windows Accessibility Insights if available to inspect accessible names, roles, states and focus. Preserve sanitized notes and evidence. Existing UIA name probes supplement this check.
4. Stop Narrator with Windows+Ctrl+Enter when finished. Record any announcements that could not be verified.

### Display acceptance

At actual Windows display settings of 100%, 125%, 150% and 200% where available, reopen TMO if required. Check all pages, resizing, clipping, text legibility, focus indicators and image previews. Record resolution, scale and results per configuration. Mark unavailable settings NOT_RUN with a reason. Qt scale-factor probes are supplementary evidence.

### Closure

Run the full regression and native smoke tests after fixes. Record commands, timestamps, commit, environment, per-check results, sanitized screenshot or notes, limitations and reviewer decision in the Phase 9 gate. Obtain independent technical APPROVED and record Project Owner approval separately. Keep Phase 10 gated until Phase 9 PASS. Do not infer spoken announcements from UIA names.

## Phase 10 owner sequencing exception

The Project Owner authorized Phase 10 packaging while Phase 9 native acceptance and independent approval remain pending. Phase 9 remains IN_PROGRESS. Carry its outstanding checks into release certification. Initial Windows onedir build and frozen Chromium/SQLite/Qt smoke passed. See the Phase 10 gate.


## Phase 10 — Windows standalone validation

The independent review of 74695fe verified the initial frozen smoke and returned RETURN_FOR_CORRECTION for full gate closure. Phase 10 remains IN_PROGRESS. Preserve the Phase 9 owner sequencing exception and complete deferred accessibility checks before release certification.

### Build and portability

Build on Windows with the pinned packaging and desktop extras and matching Playwright Chromium. Keep the entire dist/TMO directory together. Record build command, dependency versions, Git commit, Windows build and TMO.exe SHA-256. Copy the distribution to a different directory and verify startup.

### Clean Windows

Run on a fresh Windows 10 or 11 VM without Python, Playwright or a browser cache. Verify launch, projection creation, local application data storage and restart. Record environment and results. A smoke test on the developer machine cannot establish clean-machine compatibility.

### Persistence and recovery

Create multiple requests, restart before due time and after completion, and inspect original targets, event lineage, PNG hashes and reconciliation. Test interrupted capture and corrupted artifacts using controlled test data. Preserve uncertain execution and prohibit duplicate physical capture. Verify explicit authorized recovery only within the original window.

### Browser lifecycle and failures

Exercise authorized capture, timeout, network failure and HTTP denial using controlled fixtures or an authorized source. Check process cleanup after success, failure and application shutdown. Verify diagnostics and recovery outcomes persist. Record process IDs and before/after counts without collecting credentials.

### Resources and privacy

Measure cold startup, idle and peak capture working set, CPU, disk growth and shutdown duration. Record measurement method and hardware against the approximately 4 GB RAM target. Inspect sanitized logs and diagnostic exports for secrets. Verify writable user data paths and protected credentials.

### Gate

Run full regression and frozen smoke after corrections. Record exact commands, timestamps, executable hash, results, environment, limitations and independent review. Mark unavailable clean-machine or hardware checks NOT_RUN. Phase 10 PASS requires evidence and recorded approval. Phase 11 retains deferred Phase 9 native accessibility acceptance.

### Packaged validation follow-up

The packaged local smoke, copied-distribution smoke, two-process projection and uncertain-claim persistence check, sampled process-tree resource measurement, and 178-test regression passed. Evidence and limitations are recorded in the Phase 10 gate. The claim test does not execute a physical capture. Clean Windows VM validation, packaged failure/recovery, remaining resource measurements and independent review remain open. Retain IN_PROGRESS and carry Phase 9 native acceptance into release certification.

### Phase 10 corrective acceptance

Follow the Phase 10 DevGuide acceptance procedure. Require clean Windows VM evidence, packaged failure and recovery evidence, resource and privacy checks, fresh regression and independent technical approval. Local primitive probes cannot certify the full workflow or clean-machine compatibility. Record NOT_RUN for unavailable checks and keep IN_PROGRESS until the gate is satisfied.

Phase 10 independent AI re-review of 71d5374 returned RETURN_FOR_CORRECTION. Exact-build smoke and regression were rerun and recorded. Clean Windows, production recovery and remaining privacy/resource evidence are still required. Preserve IN_PROGRESS until independent approval.

### Phase 10 continuation

Follow the remaining acceptance checklist in TMO_Devguide.md. The packaged recovery probe verifies staged document recovery and duplicate rejection across processes. It does not prove browser capture reconciliation. Clean VM, full production recovery, privacy and target resource checks must be evidenced before PASS. Request independent review after the checks pass. Record any unavailable check as NOT_RUN and retain IN_PROGRESS.

Phase 10 independent AI review of 8bb3fd4 returned RETURN_FOR_CORRECTION. The gate records the prioritized production recovery, resource/privacy, clean VM and exact-commit regression requirements. Follow those steps before requesting closure review.

### Phase 10 consultant acceptance protocol

The [consultant acceptance plan](phase-gates/PHASE_10_CONSULTANT_ACCEPTANCE.md) defines the recovery and Windows validation sequence. Implement and verify the missing production-path cases, collect clean VM and privacy/resource evidence, then run exact-build regression and request independent review. Record owner approval separately. Preserve IN_PROGRESS for any missing mandatory evidence.

Phase 10 follow-up at 2aa1003 passed 183/183 and local real-browser dispatcher tests. Staged provider evidence is now checked during reconciliation. Frozen smoke and primitive probes passed on the developer host. See the gate for remaining clean VM, interruption/retry and privacy/resource acceptance.

### Phase 10 specialist findings

Use the [specialist acceptance plan](phase-gates/PHASE_10_CONSULTANT_ACCEPTANCE.md) to implement remaining production-path assertions, collect clean Windows and target resource/privacy evidence, then run exact-build regression and request distinct approval. Review verdict RETURN_FOR_CORRECTION at 9fa755b. Retain IN_PROGRESS until closure.

### Phase 10 recovery follow-up

Source 5bcc969 passed 189/189 tests and frozen developer-host probes. The recovery corrections and evidence are recorded in the gate. Clean VM, target resources/privacy and independent approval remain open. Retain IN_PROGRESS.

### Phase 10 local resource evidence

Record GUI lifecycle and source capture resource measurements using the scripts documented in the gate. Preserve the distinction between developer-host measurements and clean Windows or target hardware acceptance. Phase 10 remains IN_PROGRESS until independent approval and mandatory evidence are recorded.

### Phase 10 scope exception

The Project Owner elected to skip clean Windows validation. Treat clean-VM acceptance and checks dependent on that environment as WAIVED, with technical execution NOT_RUN. Preserve historical reports. Continue local privacy verification, target resource evidence, exact-build regression and distinct technical review. Phase 10 remains IN_PROGRESS until the revised gate passes and approval is recorded.

### Revised scope verification

Use the packaged privacy probe and Windows job-budget tests recorded in the gate. Preserve the distinction between process commit limits and physical RAM. Clean Windows remains WAIVED / NOT_RUN. Submit the evidence for independent technical review before closure.

### Phase 10 closure verifier

Independent AI review of c781012 returned RETURN_FOR_CORRECTION. Follow the gate for job containment, target resource evidence and build provenance. Clean Windows remains waived. Do not mark PASS without independent approval and separate owner closure.

### Phase 10 revised resource criterion

The Project Owner accepted the 4 GiB process-tree commit budget as the Phase 10 resource criterion. Follow the gate for suspended launch, job containment, disk and CPU accounting and build manifest. Preserve the clean Windows waiver and the limitation on total-system RAM. Require independent technical approval and separate owner closure.

Phase 10 revised resource criterion passed contained smoke and source capture with positive peak accounting, zero active processes and temporary disk measurement. The clean-source build manifest and 189/189 regression are in the gate. Request independent technical re-review. Clean Windows remains waived.

Phase 10 technical review of fa974a8 returned APPROVED from a distinct AI reviewer for the revised scope. Record PENDING_REVIEW until the Project Owner separately approves closure. Clean Windows remains waived and 4 GB total-system compatibility remains unverified.

### Phase 10 closure

Project Owner APPROVED Phase 10 closure after distinct AI technical approval. Phase 10 is PASS under the revised scope. Phase 11 release certification may start. The four interactive Phase 9 checks are waived under the subsequent owner scope decision. Clean Windows remains waived and 4 GB total-system compatibility remains unverified.

Phase 9 independent AI technical review of 7fd46b3 returned APPROVED for the revised scope. Four interactive checks remain waived and untested. Await separate Project Owner closure.

### Phase 9 closure

Project Owner APPROVED after distinct AI technical approval. Phase 9 is PASS under the revised scope. The four manual accessibility checks remain WAIVED / NOT_RUN. Phase 11 release certification may proceed.


### Phase 11 release verification

Local build, regression and packaged probes passed. Release remains BLOCKED / NOT_CERTIFIED pending the Phase 6.1 HTTP gate decision, final GitHub checkpoint verification and distinct independent release review. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md) and [release certification](RELEASE_CERTIFICATION.md). Preserve the recorded scope waivers and historical evidence.


### Phase 11 corrective review follow-up

Phase 6.1 HTTP authorization separation was corrected at 746a926 and independently APPROVED. Phase 11 technical review APPROVED the corrected source and packaged executable. Regression passed 190/190. Record the separate owner release decision before certification. Earlier blocked results remain historical. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md).


### Phase 11 release closure

Project Owner APPROVED at 2026-12-28T02:39:44.100213+00:00. Phase 11 PASS, release CERTIFIED for the documented scope. Independent technical approval and corrective build evidence are recorded in the [Phase 11 gate](phase-gates/PHASE_11_GATE.md). Waived checks remain NOT_RUN.
