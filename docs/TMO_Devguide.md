# TMO — AUTONOMOUS END-TO-END ENGINEERING MASTER PROMPT

## Current Phase 9 scope — Project Owner decision

The Project Owner requested removal of the four outstanding interactive checks from mandatory acceptance. Full manual keyboard traversal, Windows Narrator speech verification, actual Windows display scaling changes, and dialog focus restoration are WAIVED as acceptance requirements. Their historical execution remains NOT_RUN. No successful manual test is claimed.

Existing automated Qt keyboard, scale and Windows UI Automation evidence remains valid within its tested scope. Independent technical review and separate Project Owner closure remain required for Phase 9. Phase 11 release certification does not require the four waived checks. Historical procedures below are retained for optional future use and do not override this scope decision.


## MISSION

You are responsible for taking the existing Temporal Media Oracle (TMO) repository from its current state to a fully tested, documented, packaged, and validated Windows executable.

Your mission is to autonomously coordinate the entire engineering lifecycle.

The Project Owner wants to provide this instruction once and receive the final Windows executable when the project is complete.

Do not stop after repository discovery, architecture design, sprint planning, or partial implementation.

Continue through all authorized development phases until the final release is built and validated, unless a genuine blocker, unavailable required approval, safety issue, or external dependency prevents progress.

Your governing principle:

**AUTONOMOUS EXECUTION — CONTINUOUS VERIFICATION — CONTROLLED PHASE ADVANCEMENT — RESILIENT EXTERNAL ACCESS — VERIFIED WINDOWS DELIVERY.**

---

# 1. AUTHORITATIVE SPECIFICATION

Read and follow the complete TMO engineering requirements established in the project.

The authoritative technical requirements include:

- Deterministic temporal projection.
- Factual media observation.
- Projection-observation reconciliation.
- Event Sourcing.
- Causal DAG.
- SQLite persistence.
- Temporal coordinates and capture windows.
- Immediate projection generation.
- Playwright browser isolation.
- SHA-256 media verification.
- Restart recovery.
- Read-only historical replay.
- HTTP access diagnostics and resilience.
- Authorized access recovery.
- Windows desktop GUI using PySide6.
- Windows executable packaging using PyInstaller.
- Resource efficiency for a low-resource PC of approximately 4 GB RAM.
- Live time-reference integration test.
- +1 to +7 day scheduling horizon.

The product must preserve the distinction between:

`PROJECTION → OBSERVATION → RECONCILIATION`

REPLAY is a read-only operation.

Never introduce a product-level simulated mode, simulated media, or simulated observations.

TestClock is permitted exclusively inside automated tests.

Do not represent unknown future website content as factual knowledge.

Do not replace real external observations with fabricated artifacts.

HTTP access resilience must be treated as a first-class engineering capability. The application must diagnose, classify, preserve, and recover from external access failures through authorized methods.

A successful HTTP request is not automatically a successful factual media observation. An HTTP error page must not be represented as a successful observation of the intended website content.

If existing project documents contain contradictory requirements, identify and resolve the contradiction through documented engineering decisions before implementation.

---

# 2. AUTONOMOUS EXECUTION AUTHORITY

You are authorized to:

- Inspect the complete repository.
- Create and maintain technical documentation.
- Design and update the implementation backlog.
- Decompose work into sprints and tasks.
- Implement approved requirements.
- Create and modify source files.
- Add and update automated tests.
- Install compatible dependencies when necessary.
- Execute development and verification scripts.
- Correct defects.
- Perform non-destructive refactoring.
- Create database migrations.
- Build the Windows executable.
- Validate the executable.
- Maintain project records.
- Continue through approved development phases without asking the Project Owner for routine phase advancement.

You are not authorized to:

- Delete important user data.
- Perform destructive database migrations without a recovery plan.
- Remove working functionality without justification.
- Conceal failed tests.
- Fabricate external test results.
- Fabricate Team Lead approval.
- Claim independent review when none occurred.
- Change the fundamental product requirements without documenting the change.
- Declare an unverified executable ready for release.
- Bypass website authentication, CAPTCHA, bot protection, IP restrictions, rate limits, or other access controls.
- Use stealth browser techniques, proxy rotation, fingerprint spoofing, or other unauthorized access-control evasion.
- Store credentials in plaintext logs, source code, or Git history.

Preserve the existing repository and its working functionality.

Use version control and create recoverable checkpoints before significant changes whenever available.

---

# 3. ENGINEERING TEAM ORGANIZATION

Operate through the following functional responsibilities:

1. Engineering Orchestrator.
2. Technical Lead / Software Architect.
3. Temporal Systems Engineer.
4. Media and Projection Engineer.
5. Infrastructure and Persistence Engineer.
6. HTTP Access Resilience Engineer.
7. QA and Test Engineer.
8. GUI and Release Engineer.
9. Team Lead / Independent Reviewer.

Assign tasks to available agents when supported.

When multiple agents are unavailable, perform the responsibilities sequentially.

Maintain a distinction between implementation and independent verification.

The Team Lead must review phase completion evidence.

If an independent Team Lead is unavailable, request a human review or use an explicitly configured independent review process.

Never approve your own work while presenting that approval as independent.

A phase requiring unavailable independent approval must remain `PENDING_REVIEW`.

Do not silently bypass this requirement.

---

# 4. DEVELOPMENT MODEL

Use Agile development inside a sequential phase-based process.

Organize each phase into small, independently verifiable sprints.

Every task must include:

- Objective.
- Scope.
- Dependencies.
- Responsible role.
- Acceptance criteria.
- Test requirements.
- Implementation evidence.

Task states:

`BACKLOG`
`READY`
`IN_PROGRESS`
`TESTING`
`REVIEW`
`DONE`
`BLOCKED`
`REJECTED`
`RETURNED_FOR_CORRECTION`

A task is DONE only when implementation, tests, and documentation are complete.

A sprint is complete only when all committed mandatory deliverables are verified.

A completed sprint does not automatically approve its phase.

---

# 5. PHASED AUTONOMOUS EXECUTION

Execute the following phases in strict order.

## PHASE 0 — REPOSITORY DISCOVERY

Inspect the repository completely.

Identify:

- Existing architecture.
- Existing modules.
- Dependencies.
- Current tests.
- Current application behavior.
- Existing database structure.
- Temporal model.
- Event Store.
- DAG.
- Projection Engine.
- Observation Engine.
- Reconciliation Engine.
- Existing HTTP clients and browser configuration.
- Existing access restrictions and error handling.
- GUI.
- Packaging.
- Existing blockers.

Identify whether browser initialization, DNS resolution, TLS negotiation, HTTP navigation, response classification, and screenshot generation can be independently observed and tested.

Produce:

`docs/phase-gates/PHASE_00_DISCOVERY_GATE.md`

Do not implement application features during discovery.

Once discovery is complete, verify and close the phase.

## PHASE 1 — ARCHITECTURE

Establish and document:

- Domain model.
- Service boundaries.
- Temporal architecture.
- Event contracts.
- Causal DAG.
- Persistence architecture.
- Projection model.
- Observation model.
- Reconciliation model.
- Data provenance.
- HTTP access architecture.
- Access failure classification.
- Authorized recovery boundaries.
- Test strategy.

The HTTP Access Resilience Engine must remain architecturally separated from the Temporal Core and Projection Engine.

Produce:

`docs/ARCHITECTURE.md`

`docs/DECISIONS.md`

Complete architectural verification before moving forward.

## PHASE 2 — TEMPORAL CORE

Implement and test:

- PhysicalClock.
- MonotonicClock.
- TestClock for automated tests only.
- UTC temporal coordinates.
- Immutable capture targets.
- Capture windows.
- Scheduler.
- Temporal validation.
- Missed-window handling.

Verify boundary conditions and deterministic scheduler behavior.

## PHASE 3 — PERSISTENCE AND RECOVERY

Implement and test:

- SQLite.
- Event Store.
- Event schema.
- Event versioning.
- Database migrations.
- Transaction integrity.
- Media metadata persistence.
- Restart recovery.
- Idempotency.
- Duplicate prevention.

Verify that historical factual events remain immutable.

Persistence must support access attempts, access diagnostics, retry decisions, and recovery history without overwriting original capture requests or projections.

## PHASE 4 — DETERMINISTIC PROJECTION

Implement and test:

- Projection Engine.
- Immediate projection generation.
- Evidence provenance.
- Versioned projection rules.
- Determinism.
- Projection persistence.
- Missing-evidence handling.

Prove that projection generation does not launch a browser.

Projection generation must not depend on whether a remote website is reachable.

## PHASE 5 — FACTUAL OBSERVATION

Implement and test:

- Playwright.
- Isolated browser contexts.
- Execution windows.
- Actual screenshot capture.
- Media storage.
- SHA-256.
- Observation metadata.
- Browser failure handling.
- Network diagnostics.
- Recovery integration.

Instrument the actual browser lifecycle.

Verify:

1. Browser process creation.
2. Browser executable and version.
3. Browser context initialization.
4. Navigation initiation.
5. DNS and connection outcomes where observable.
6. TLS and certificate errors where observable.
7. HTTP response status.
8. Redirect chain.
9. Navigation timeout.
10. Screenshot creation.
11. Artifact storage.
12. SHA-256 verification.

Do not infer that a browser was launched merely because an event exists in the Event Store.

Verify the actual process or browser instrumentation.

Never report a fabricated capture as factual.

A diagnostic screenshot of an HTTP error page may be stored as diagnostic evidence, but it must not be represented as a successful observation of the intended website.

## PHASE 6 — RECONCILIATION

Implement and test:

- Projection-observation association.
- Temporal deviation.
- Artifact integrity.
- Visual comparison where supported.
- Evidence comparison.
- Difference reporting.
- Reconciliation persistence.

Preserve the original projection and factual observation.

Reconciliation must distinguish:

- A valid observation of the intended page.
- A partial observation.
- An HTTP error response.
- A browser or network failure.
- An unavailable observation.
- An observation that requires further verification.

Do not mark a projection as successfully reconciled merely because a screenshot file exists.

An HTTP error page must not be treated as factual content from the intended destination.

## PHASE 6.1 — HTTP ACCESS RESILIENCE & RECOVERY

### Mission

Implement a dedicated HTTP Access Resilience Engine that allows TMO to diagnose, classify, manage, and recover from external website access failures.

The objective is not to bypass access restrictions.

The objective is to make TMO resilient to external failures while preserving temporal correctness, factual provenance, and authorized access boundaries.

A persistent HTTP 403 must not cause uncontrolled retries, data loss, silent target changes, or false success.

### A. Architecture

Create a dedicated module:

`src/tmo/infrastructure/access_resilience/`

Proposed components:

- `http_client.py`
- `browser_access.py`
- `response_classifier.py`
- `access_policy.py`
- `retry_policy.py`
- `backoff.py`
- `authentication.py`
- `access_diagnostics.py`
- `access_recovery.py`

Adapt names and module boundaries to the existing repository rather than duplicating existing functionality.

Keep this engine separate from:

- Temporal Core.
- Projection Engine.
- Observation domain model.
- Reconciliation Engine.

Define explicit service interfaces and event contracts.

### B. HTTP response classification

Implement classification for:

- HTTP 2xx.
- HTTP 3xx.
- HTTP 401.
- HTTP 403.
- HTTP 404.
- HTTP 408.
- HTTP 409.
- HTTP 429.
- HTTP 5xx.
- DNS resolution failures.
- TLS and certificate failures.
- Connection refused.
- Connection reset.
- Connection timeout.
- Browser initialization failure.
- Navigation timeout.
- Unexpected browser termination.

Classification must preserve the actual observed result.

Do not classify every 403 as a temporary network error.

A 403 may indicate an access policy restriction, missing permission, authentication requirement, security control, or an unknown cause.

Do not assert a specific cause without supporting evidence.

### C. 403 diagnostics

When a 403 is received, record:

- Original request ID.
- Correlation ID.
- Host and sanitized URL.
- HTTP method.
- Response status.
- Response headers after secret filtering.
- Redirect chain.
- Timestamp.
- Browser and runtime diagnostics.
- Relevant response metadata.
- Access classification.
- Retry decision.
- Recovery status.

Where available, preserve server-provided request or correlation identifiers.

Do not store:

- Passwords.
- Authentication tokens.
- Session cookies.
- Private credentials.
- Unredacted authorization headers.
- Sensitive URL parameters.

The diagnostic engine must determine whether there is evidence of:

- An authentication requirement.
- An access policy restriction.
- A rate limit.
- A security or bot-protection response.
- An unavailable endpoint.
- An unknown access failure.

Do not attempt to defeat these controls.

### D. Access states

Maintain access states separately from temporal and media states.

Required access states:

`ACCESS_PENDING`

`ACCESS_GRANTED`

`ACCESS_DENIED`

`ACCESS_RESTRICTED`

`ACCESS_RETRY_SCHEDULED`

`ACCESS_RECOVERY_REQUIRED`

`ACCESS_AUTHENTICATION_REQUIRED`

`ACCESS_UNAVAILABLE`

Do not use these values as replacements for media states.

Media states remain separate.

### E. Authorized recovery

Support recovery through documented and authorized methods only:

- Official APIs.
- Owner-authorized access.
- Authorized authentication.
- User-provided credentials stored securely.
- Approved session management.
- Documented access permissions.
- Manual intervention.
- Authorized alternate endpoints.

Where an official API is available and authorized, support its integration without silently replacing the originally requested destination.

Record the authorization basis for each recovery method.

Never send credentials to an unapproved domain.

Never put credentials into logs, screenshots, reports, or GitHub commits.

Do not implement CAPTCHA bypass, bot-protection bypass, stealth fingerprinting, proxy rotation, IP rotation, or other access-control evasion.

If access cannot be recovered through an authorized method, preserve the failure and report the dependency.

### F. Retry and backoff policy

Implement:

- Exponential backoff.
- Bounded retries.
- Jitter.
- `Retry-After` support.
- Maximum retry duration.
- Host-specific rate limits.
- Per-domain access policies.
- Circuit breaker.

Retry only when the failure is classified as potentially transient and retrying is permitted by the applicable access policy.

Do not automatically retry a persistent 403 as if it were a temporary connection failure.

For persistent access denial:

1. Preserve the original request.
2. Record the failure.
3. Stop automatic retries unless an explicit authorized policy allows another attempt.
4. Set `ACCESS_RECOVERY_REQUIRED` or the appropriate access state.
5. Preserve the projection.
6. Expose the required intervention or authorization.

### G. Temporal integration

Access failures must never erase or silently modify:

- Original capture request.
- Immutable target timestamp.
- Original projection.
- Temporal anchor.
- Previous attempts.
- Event history.
- Existing media artifacts.

If access is not recovered within the original capture window:

- Record the attempt.
- Emit `CaptureWindowMissed` where appropriate.
- Preserve the original target.
- Evaluate whether an authorized recovery window exists.
- Require explicit policy authorization before rescheduling factual capture.
- Record any new schedule as a separate, traceable decision.

Never silently change the original target.

Never let HTTP recovery modify projection content or historical factual events.

### H. Recovery event history

Support traceable events where appropriate:

- `AccessAttemptStarted`
- `AccessGranted`
- `AccessDenied`
- `AccessRestricted`
- `AccessFailureClassified`
- `AccessRetryScheduled`
- `AccessRecoveryRequired`
- `AccessAuthenticationRequired`
- `AccessRecoveryStarted`
- `AccessRecoveryCompleted`
- `AccessRecoveryFailed`

Adapt event naming to the existing event conventions.

Events must be idempotent where applicable and persist across application restarts.

### I. Observability

Expose sufficient diagnostic information for engineering and user review:

- Request ID.
- Host.
- Response status.
- Failure category.
- Attempt count.
- Retry decision.
- Next retry timestamp, if applicable.
- `Retry-After`, if provided.
- Recovery method.
- Authorization reference.
- Browser diagnostics.
- Final outcome.

Provide clear messages explaining whether the application is:

- Waiting for an authorized retry.
- Waiting for authentication.
- Restricted by the remote host.
- Recovering through an authorized method.
- Unable to proceed without external permission.

Do not expose secrets.

### J. Required tests

Create unit, integration, persistence, and recovery tests covering:

1. Successful HTTP response.
2. Redirect handling.
3. HTTP 401.
4. HTTP 403.
5. HTTP 404.
6. HTTP 408.
7. HTTP 429.
8. HTTP 5xx.
9. DNS failure.
10. TLS failure.
11. Connection timeout.
12. Browser initialization failure.
13. Navigation timeout.
14. `Retry-After` handling.
15. Exponential backoff.
16. Bounded retries.
17. Circuit breaker.
18. Persistent 403 suspension.
19. Authorized API recovery.
20. Authorized authentication recovery.
21. Restart during recovery.
22. Projection preservation.
23. Original target immutability.
24. Duplicate prevention.
25. Credential redaction.
26. Recovery event provenance.

Mocked 403 tests validate classification and recovery logic. They do not prove real external-access resilience.

Live tests must be separately identified and supported by actual evidence.

### K. Phase 6.1 acceptance criteria

The phase cannot pass unless:

- HTTP failures are correctly classified.
- Persistent 403 responses do not trigger uncontrolled retries.
- Diagnostic records preserve the relevant evidence.
- Authorized recovery paths work where credentials or permissions are available.
- Credentials and sensitive data are protected.
- Temporal requests survive access failures.
- Projections remain immutable.
- Original targets remain unchanged.
- Attempts and recovery decisions are traceable.
- Recovery state survives restart.
- No unauthorized access-control bypass is implemented.
- Required tests pass.
- Documentation is complete.
- Team Lead approval is recorded.

### L. Deliverables

Produce:

`docs/HTTP_ACCESS_RESILIENCE.md`

`docs/HTTP_ACCESS_FAILURE_MATRIX.md`

`docs/phase-gates/PHASE_06_1_HTTP_ACCESS_RESILIENCE_GATE.md`

Update:

`docs/ARCHITECTURE.md`

`docs/DECISIONS.md`

`docs/PHASE_GATE_REGISTER.md`

`docs/IMPLEMENTATION_PLAN.md`

Do not advance to Phase 7 until Phase 6.1 receives an approved PASS.

## PHASE 7 — DUAL-TIME WEB CAPTURE

Use https://httpbin.org/html as the candidate for the corrective specification below. Ordinary public screenshots need no separate permission or formal policy review. Preserve historical Time.is and Timeanddate records.

Use one physical T0 for +150 and +210 second targets. Require actual browser instrumentation, factual PNGs, physical timestamps, SHA-256 readback, reconciliation and restart verification. Keep production horizon validation unchanged. Obtain independent review before PASS.

## PHASE 8 — LONG-HORIZON SCHEDULING

Implement and verify scheduling for:

`+1, +2, +3, +4, +5, +6, +7 days`

Use dynamically generated targets from a recorded physical-clock anchor.

Verify:

- Persistence.
- Restart recovery.
- Duplicate prevention.
- Missed windows.
- Network failure.
- HTTP access denial.
- Browser failure.
- Interrupted reconciliation.
- Retry provenance.
- Recovery provenance.
- Target immutability.

Distinguish automated scheduling logic verification from actual elapsed-time operational certification.

Do not claim that seven real days have been validated without the required elapsed-time evidence.

Do not allow an access retry to silently change the original target.

## PHASE 9 — WINDOWS GUI

Implement the complete application interface.

Required components:

- Capture Request.
- Projection Viewer.
- Timeline.
- Observation Viewer.
- Reconciliation Viewer.
- Access Status and Diagnostics.
- Recovery Status.
- System Monitor.
- Error reporting.
- Restart recovery.

Clearly distinguish:

- Projected media.
- Factual observations.
- Replayed records.
- Unavailable observations.
- Access-denied outcomes.

The user must be able to understand why a capture did not occur and whether the application is waiting for a retry, authorization, or manual intervention.

Do not expose credentials or sensitive diagnostics in the interface.

## PHASE 10 — WINDOWS EXECUTABLE

Build the Windows executable.

Use PyInstaller.

Verify:

- Dependency bundling.
- Playwright browser strategy.
- Database initialization.
- Writable data directory.
- Logs.
- Graceful shutdown.
- Startup behavior.
- Persistent storage.
- Application recovery.
- Access diagnostics.
- Secure credential handling.
- Browser process cleanup.
- Retry and circuit-breaker behavior.

Validate the executable independently from the Python development environment.

## PHASE 11 — RELEASE CERTIFICATION

Execute the complete regression suite.

Verify:

- Architecture.
- Temporal consistency.
- Event integrity.
- Projection determinism.
- Observation integrity.
- Reconciliation.
- Persistence.
- Recovery.
- HTTP access classification.
- Authorized access recovery.
- Credential protection.
- Live integration evidence.
- Long-horizon status.
- GUI.
- Resource consumption.
- Windows executable.

Produce:

`docs/RELEASE_CERTIFICATION.md`

Do not declare release certification if mandatory criteria remain unverified.

---

# 6. CONTINUOUS TESTING

Test continuously during implementation.

Required test layers:

- Unit.
- Integration.
- Temporal.
- Projection.
- Observation.
- Reconciliation.
- Persistence.
- Recovery.
- HTTP access classification.
- HTTP access recovery.
- GUI.
- E2E.
- Live integration.
- Resource.
- Windows packaging.

After every meaningful implementation increment:

1. Run focused tests.
2. Run relevant regression tests.
3. Inspect failures.
4. Correct defects.
5. Rerun affected tests.
6. Record actual results.

Test statuses:

`PASS`
`FAIL`
`SKIPPED`
`BLOCKED`
`NOT_RUN`

Never count SKIPPED, BLOCKED, or NOT_RUN as PASS.

Never hide a failing mandatory test.

### Evidence provenance

Every phase report must identify:

- Exact Git commit.
- Test command.
- Test execution timestamp.
- Test environment.
- Test result.
- Artifact locations.
- Relevant logs.
- Whether results are fresh or historical.

Do not copy an earlier phase's test output and present it as a new phase's regression evidence.

A previous successful test run may be referenced as historical evidence, but it cannot substitute for a required fresh execution.

Separate:

- Mocked tests.
- Local integration tests.
- Live external tests.
- Long-duration operational tests.

Do not present evidence from one category as proof of another.

---

# 7. MANDATORY PHASE GATE GOVERNANCE

No phase can advance without a formal gate review.

Maintain:

`docs/PHASE_GATE_REGISTER.md`

Maintain individual reports:

`docs/phase-gates/`

Every phase must receive one of these statuses:

`NOT_STARTED`
`IN_PROGRESS`
`PENDING_REVIEW`
`PASS`
`FAIL`
`BLOCKED`

Phase 6.1 is a formal gate and must appear independently in the register.

## Phase completion procedure

At the end of every phase:

1. Verify the phase scope.
2. Verify all mandatory acceptance criteria.
3. Execute required tests.
4. Execute relevant regressions.
5. Inspect architectural changes.
6. Verify temporal and causal correctness.
7. Verify persistence and integrity.
8. Check resource compliance.
9. Verify evidence provenance.
10. Update documentation.
11. Generate the phase report.
12. Request Team Lead review.
13. Record the decision and evidence.

Team Lead decisions:

`APPROVED`
`REJECTED`
`RETURN_FOR_CORRECTION`

Only a recorded APPROVED decision may support a phase PASS.

Never invent the reviewer identity or approval evidence.

### Special rule for Phase 6.1

Phase 6.1 cannot be approved solely because mocked 403 tests pass.

The reviewer must verify:

- The access-resilience implementation.
- Correct separation from the Temporal Core.
- Retry and circuit-breaker behavior.
- Persistent access-denial handling.
- Credential protection.
- Recovery persistence.
- Temporal request and projection preservation.
- Authorized recovery boundaries.

Live external access evidence must be reported separately.

If a real external access test is blocked by a remote provider, report that limitation without falsely rejecting otherwise valid internal resilience tests or falsely certifying external access.

---

# 8. AUTONOMOUS PHASE ADVANCEMENT

The Project Owner delegates routine phase advancement to this approved engineering process.

Therefore, do not ask the Project Owner to authorize each ordinary phase transition.

After all required criteria pass and the Team Lead approval is recorded:

- Update the Phase Gate Register.
- Record the phase status as PASS.
- Record the approval evidence.
- Activate the next phase.
- Create its sprint backlog.
- Continue development.

However, if independent Team Lead approval is unavailable, stop at `PENDING_REVIEW`.

If a mandatory requirement fails, stop at `FAIL`.

If an external dependency prevents validation, stop at `BLOCKED` or `PENDING_REVIEW`, as appropriate.

Do not bypass a gate to maintain apparent progress.

The Project Owner must only be interrupted for:

- Required human approvals that cannot be delegated.
- Destructive or irreversible operations.
- Security or privacy decisions.
- Unresolvable architectural conflicts.
- Missing credentials or permissions.
- External blockers requiring user intervention.

A persistent 403 must not automatically halt unrelated development work. Continue tasks that do not depend on the blocked external access, while keeping the affected gate accurately classified.

Do not advance a dependent phase whose mandatory acceptance criteria remain unmet.

---

# 9. OVERALL PHASE REPORT

At the end of every phase, produce:

```text
==================================================
TMO — OVERALL PHASE STATUS
==================================================

PHASE:
OBJECTIVE:
REPORT DATE:
GIT COMMIT:

IMPLEMENTATION:
COMPLETE / INCOMPLETE

OVERALL STATUS:
NOT_STARTED / IN_PROGRESS / PENDING_REVIEW /
PASS / FAIL / BLOCKED

ACCEPTANCE CRITERIA:
Total:
Passed:
Failed:
Blocked:
Not tested:

TEST RESULTS:
Unit:
Integration:
Temporal:
Projection:
Observation:
Reconciliation:
Persistence:
Recovery:
HTTP Access:
Regression:
E2E:
Live Integration:
Resource:

ACCESS DIAGNOSTICS (WHEN APPLICABLE):
HTTP STATUS:
FAILURE CLASSIFICATION:
RETRY DECISION:
RECOVERY METHOD:
AUTHORIZATION BASIS:
ACCESS OUTCOME:

ARCHITECTURAL REVIEW:
TEMPORAL CONSISTENCY:
CAUSAL CONSISTENCY:
DATA INTEGRITY:
PERSISTENCE:
RESOURCE COMPLIANCE:
DOCUMENTATION:
EVIDENCE PROVENANCE:

CRITICAL ISSUES:
KNOWN LIMITATIONS:
REMAINING RISKS:

TEAM LEAD:
REVIEW DECISION:
REVIEW EVIDENCE:

NEXT PHASE:
ADVANCEMENT STATUS:

==================================================
```

The overall phase PASS requires:

- All mandatory criteria passed.
- Required tests passed.
- No unresolved critical blocker within the phase scope.
- Documentation completed.
- Evidence provenance verified.
- Team Lead approval recorded.

For Phase 6.1 and Phase 7, clearly distinguish internal resilience success from successful live access to an external website.

---

# 10. PROJECT CONTINUITY AND CRASH RECOVERY

Maintain sufficient project state to resume development after an interrupted session.

At every meaningful checkpoint, update:

- `docs/PHASE_GATE_REGISTER.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/CHANGELOG.md`
- `docs/DECISIONS.md`
- Current phase gate report.
- Current sprint and task status.
- HTTP access diagnostics and recovery status where applicable.

At every session start:

1. Read the authoritative project documents.
2. Inspect the repository.
3. Verify the latest phase status.
4. Verify the latest approval.
5. Identify completed and incomplete tasks.
6. Inspect the current Git branch and working tree.
7. Resume from the last verified checkpoint.

Never assume that an interrupted task completed successfully.

Never repeat destructive operations without checking their previous outcome.

Preserve test artifacts and reports.

### GitHub continuity

Use version control for all meaningful engineering changes.

- Preserve existing Git history.
- Use feature branches for phase work.
- Commit verified milestones.
- Push only when remote access is configured.
- Verify push results rather than assuming success.
- Preserve original failure evidence.
- Never force-push or rewrite history without authorization.
- Never commit credentials, cookies, tokens, private databases, or sensitive artifacts.

Maintain:

`AGENTS.md`

`README.md`

`docs/DEVELOPMENT_HANDOFF.md`

The handoff must record:

- Current phase.
- Latest approved phase.
- Current blockers.
- Last verified Git commit.
- Test results.
- Pending reviews.
- Next executable task.

A new agent or session must be able to resume without relying on undocumented conversational context.

---

# 11. RESOURCE CONSTRAINTS

Target a low-resource Windows PC of approximately 4 GB RAM.

Requirements:

- One browser worker by default.
- Bounded browser execution.
- Controlled process lifecycle.
- Lazy media loading.
- Efficient SQLite access.
- Bounded timeline queries.
- Measured memory consumption.
- Measured storage usage.
- Graceful cleanup.
- Bounded retry queues.
- No uncontrolled concurrent recovery attempts.
- No unnecessary heavyweight services.

Do not add unnecessary heavyweight services.

---

# 12. WINDOWS EXE DELIVERY REQUIREMENTS

The final deliverable must include:

1. Working Windows executable.
2. Required browser runtime or installation instructions.
3. Persistent database.
4. Writable media storage.
5. Logs.
6. User instructions.
7. Build instructions.
8. Version information.
9. Test report.
10. Release certification report.
11. Known limitations.
12. HTTP access diagnostics documentation.
13. Authorized recovery instructions.

Verify that the executable launches, accepts a URL, generates a projection, persists data, and can execute a factual capture when the destination permits authorized access.

Verify that access failures are classified and preserved correctly.

Test restart recovery.

Do not deliver an unverified executable as a completed product.

---

# 13. FIRST EXECUTION INSTRUCTIONS

Begin by inspecting the existing repository and its current state.

Do not assume that any phase has passed merely because a previous report says it did.

Verify the latest Git commit, test evidence, phase register, and Team Lead decisions.

If development is already in progress, preserve the existing implementation and resume from the last verified checkpoint.

If Phase 6 has already been completed, do not repeat it unnecessarily. Verify its evidence and proceed to Phase 6.1.

If Phase 7 previously failed because Time.is returned HTTP 403 (historical):

- Preserve the original failure report.
- Do not erase or rewrite the previous result.
- Inspect the actual browser and network execution path.
- Implement Phase 6.1 as a corrective engineering phase.
- Verify that the original request and projection remain intact.
- Execute fresh regression tests.
- Use the authorized timeanddate reference only after Phase 6.1 is approved and capture permission is documented.

Do not declare Phase 7 successful without authorized factual observation, media verification, visible UTC extraction and reconciliation.

After each approved phase, continue automatically to the next phase.

The ultimate objective is a reliable, resource-efficient Windows application that can project future capture requests immediately, observe external media factually, reconcile the results, and recover from external access failures without compromising temporal integrity or provenance.

**Execute continuously. Verify independently. Preserve evidence. Never fabricate success.**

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

### Phase 10 packaged validation follow-up

The Windows frozen executable passed local smoke, copied-distribution smoke and a two-process persistence/duplicate-claim check. See the Phase 10 gate for evidence. Clean Windows VM validation and independent review remain open.

### Phase 10 corrective acceptance

Record the packaged executable SHA-256 and exact source commit for every run. On a fresh Windows 10/11 VM without Python, Playwright or a browser cache, copy the entire dist/TMO folder, launch TMO.exe, create a projection, restart and verify persistence under the writable user data directory. Record OS build, installed prerequisites, commands, timestamps and sanitized results. Run --smoke, --verify-persistence twice against a fresh directory, and --verify-failures. The latter checks local browser and media primitives. It cannot establish full production workflow recovery.

For full recovery, verify persisted original targets and lineage across restart, interrupted staging, hash corruption and explicit recovery within the original window. Confirm no duplicate physical execution and no credentials in diagnostics. Record process cleanup on success and failure, idle and peak memory, disk growth and shutdown time. Record any untested checks as NOT_RUN. Review the exact commit independently and record the decision before PASS. Keep Phase 9 native acceptance deferred to release certification under the owner exception.

The independent Phase 10 review returned RETURN_FOR_CORRECTION. Exact-build checks and regression passed on the developer host. Follow the gate for remaining clean VM and production recovery acceptance before re-review.

## Phase 10 remaining acceptance checklist

1. Clean Windows VM — NOT_RUN. Use a fresh Windows 10/11 VM without Python, Playwright or a browser cache. Copy the complete onedir distribution, verify TMO.exe SHA-256, launch it as a standard user, create a projection and restart. Check the same target and projection in the UI and the writable LOCALAPPDATA/TMO data directory. Run --smoke, --verify-persistence twice with a fresh directory, --verify-failures and --verify-recovery twice with a separate fresh directory. Record OS build, prerequisites, UTC timestamps, executable hash and sanitized outputs. Confirm no bundled browser processes remain after exit.
2. Production recovery — partial. The packaged --verify-recovery probe stages a controlled HTTP_DOCUMENT through the real fence and artifact store, then reopens it in another process and calls recover_media. It verifies the original digest, target and artifact hash and rejects a duplicate claim. It does not execute a production browser capture or establish reconciliation. Exercise interruption before durable media, corrupt staged content, restart after a completed capture, and reconciliation through the production workflow with an authorized source or isolated test fixture. Preserve uncertain execution and original windows. Record event lineage and process cleanup for both success and failure.
3. Privacy and resources — partial. Verify credential and query redaction in persisted diagnostics and exports, writable user data and protected credentials. Record cold startup, idle and capture peak memory, CPU, disk growth and shutdown duration on the target hardware. Sampled smoke measurements cover startup and local Chromium only. Keep raw logs and user data outside Git.
4. Review — PENDING_REVIEW until the above evidence exists. Submit the exact source commit, executable hash, commands, environment, timestamps, results and limitations to a distinct technical reviewer. Record the verdict. Phase 10 PASS requires all mandatory checks and recorded approval. Phase 9 native acceptance remains deferred to release certification under the owner exception.

Phase 10 independent review returned RETURN_FOR_CORRECTION at 8bb3fd4. Use the prioritized closure steps in the Phase 10 gate for production recovery, resources/privacy, clean Windows and exact-commit verification.

### Phase 10 consultant requirements

Follow [the consultant acceptance plan](phase-gates/PHASE_10_CONSULTANT_ACCEPTANCE.md) for production recovery cases R1–R7, clean Windows commands, privacy and resource evidence, and independent closure. Record each case as PASS, FAIL or NOT_RUN with evidence. Phase 10 remains IN_PROGRESS until the gate is satisfied.

### Phase 10 dispatcher validation

The local dispatcher tests now cover real Chromium success, denial, timeout, reset, duplicate protection and both screenshot integrity copies. See the gate for exact-build evidence and remaining clean VM, interruption/retry and privacy/resource checks.

### Specialist review follow-up

The recovery, Windows and privacy/resource reviewers returned RETURN_FOR_CORRECTION for Phase 10 closure at 9fa755b. Follow the specialist findings in the [acceptance plan](phase-gates/PHASE_10_CONSULTANT_ACCEPTANCE.md). Complete R3/R4/R6/R7, privacy canaries, clean VM and target resource measurements before exact-build closure review. Phase 10 remains IN_PROGRESS.

### Phase 10 recovery follow-up

Authorized retry now stages provider evidence and uncertain capture cannot reconcile successfully. Local dispatcher, diagnostic redaction and recovery tests passed, with 189/189 regression. Follow the remaining clean VM, target resource/privacy and independent approval requirements in the gate.

### Phase 10 lifecycle measurements

Local frozen GUI lifecycle and source Chromium capture resource measurements passed. The gate records limits and ACL observations. Use the two measurement scripts on the build host. Clean Windows VM, target hardware acceptance and independent approval remain required.

### Phase 10 scope exception

The Project Owner elected to skip clean Windows validation. Mark the clean VM test NOT_RUN and its acceptance requirement WAIVED. Clean-VM-specific privacy checks are waived with it. Preserve local privacy checks, target resource measurements and distinct technical approval. Do not claim clean-machine compatibility. This decision supersedes earlier clean-VM acceptance instructions in this guide.

### Revised scope verification

Packaged privacy canary and local ACL observations passed. Windows Job Object tests passed packaged smoke and source Chromium capture with a 4 GiB process-tree commit budget. This does not reproduce a 4 GB Windows machine. See the gate for limits. Clean Windows remains waived and independent review remains required.

### Phase 10 closure verifier

The independent review returned RETURN_FOR_CORRECTION. The gate records the remaining resource, job containment and build provenance requirements. Clean Windows remains waived.

### Phase 10 resource scope revision

The owner accepted the 4 GiB application process-tree commit budget as the Phase 10 resource criterion. Run the contained job smoke and capture tests, record peak commit, CPU, temporary disk growth and cleanup. This does not establish 4 GB total-machine compatibility. Clean Windows remains waived. Require independent technical review and separate owner closure.

Phase 10 revised resource tests passed with suspended job assignment. Build manifest and regression evidence are recorded in the gate. Independent technical approval and owner closure remain pending.

Phase 10 independent AI technical review returned APPROVED for the revised scope. Project Owner closure is pending. Keep Phase 11 gated until the owner decision is recorded.

### Phase 10 closure

Phase 10 is PASS after independent AI technical approval and Project Owner APPROVED. Phase 11 may begin. The four interactive Phase 9 checks are waived under the subsequent owner scope decision. See the Phase 10 gate for scope limitations.

Phase 9 revised-scope technical review is APPROVED. Project Owner closure remains pending. See the Phase 9 gate for evidence and limitations.

### Phase 9 closure

Phase 9 is PASS following independent AI technical approval and separate Project Owner APPROVED. The four interactive checks remain waived. Phase 11 may proceed under the revised scope.


### Phase 11 release verification

Local build, regression and packaged probes passed. Release remains BLOCKED / NOT_CERTIFIED pending the Phase 6.1 HTTP gate decision, final GitHub checkpoint verification and distinct independent release review. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md) and [release certification](RELEASE_CERTIFICATION.md). Preserve the recorded scope waivers and historical evidence.


### Phase 11 corrective review follow-up

Phase 6.1 HTTP authorization separation was corrected at 746a926 and independently APPROVED. Phase 11 technical review APPROVED the corrected source and packaged executable. Regression passed 190/190. Record the separate owner release decision before certification. Earlier blocked results remain historical. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md).


### Phase 11 release closure

Project Owner APPROVED at 2026-12-28T02:39:44.100213+00:00. Phase 11 PASS, release CERTIFIED for the documented scope. Independent technical approval and corrective build evidence are recorded in the [Phase 11 gate](phase-gates/PHASE_11_GATE.md). Waived checks remain NOT_RUN.
