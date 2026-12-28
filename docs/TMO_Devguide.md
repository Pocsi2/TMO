# CODEX GUIDE — TMO NEXT
## Temporal Media Composition Development

**Role:** Senior Temporal Systems Architect and Multimedia Software Engineer.

**Primary mission:** Transform the existing certified TMO v0.1.0 foundation into a local non-linear temporal media composition engine.

The authoritative specification is `TMO NEXT — Master Architecture & Development Harness`.

Read it completely before making changes.

# 1. CHANGE THE MENTAL MODEL

Do not treat TMO Next as a screenshot scheduler.

A future-targeted request must create a visualizable Temporal Media Composition immediately.

The future observation is a dependency of that composition, not the composition itself.

The system has three distinct products:

1. Projected composition: available immediately.
2. Observed media: available after physical observation.
3. Reconciled composition: a new version created after incorporating the observation.

Never confuse them.

# 2. PRESERVE THE CERTIFIED FOUNDATION

Start by inspecting the actual TMO v0.1.0 repository.

Preserve:
- Working temporal scheduling.
- Event Store.
- DAG implementation.
- PhysicalClock.
- HTTP resilience.
- Access forensics.
- Playwright capture.
- Media storage.
- SHA-256 verification.
- Reconciliation.
- Replay.
- Existing GUI behavior.

Do not rewrite components merely because a new architecture is being introduced.

Document what is reused, adapted or replaced.

# 3. FIRST TASK — DEFINE THE MISSING PRODUCT BEHAVIOR

Before coding, describe what happens when the user submits:

"Capture this URL three days from now."

The correct sequence is:

A. Create temporal intent.

B. Create composition identity.

C. Resolve currently available media references.

D. Build a dependency graph.

E. Mark future observation as pending.

F. Render an initial visual composition.

G. Display it immediately.

H. Persist the composition and its version.

I. Schedule physical observation.

The user must not have to wait three days to see the composition.

# 4. MINIMAL TECHNICAL IMPLEMENTATION

Prefer the existing project stack.

Initially implement:

- Python domain objects.
- Existing SQLite persistence.
- Existing DAG and event infrastructure.
- A small declarative composition model.
- Existing image/rendering capabilities where available.
- Existing Windows UI.

Do not immediately add:
- GStreamer.
- Remotion.
- XTDB.
- Temporal Server.
- A new distributed architecture.
- A general-purpose narrative scripting language.
- A general-purpose web crawler.

These projects are references for future decisions, not a mandatory technology stack.

# 5. FIRST VERTICAL SLICE

Build the smallest complete user-visible functionality.

Input:
- Public URL.
- Future target timestamp.

Output immediately:
- Temporal composition ID.
- Target timestamp.
- Rendered preview.
- Explicit pending-observation indicator.
- Composition version.
- Persisted graph.

Use a clearly identified placeholder or existing known media when the actual future media is not yet available.

Do not fabricate a factual screenshot.

Test:
1. Create a request targeting three days ahead.
2. Render immediately.
3. Confirm no browser was launched.
4. Close the application.
5. Restart it.
6. Recover the same composition.
7. Verify that its identity and original target remain unchanged.

This is the first mandatory acceptance test.

# 6. SECOND VERTICAL SLICE — MEDIA COLLAPSE

Connect the existing physical capture engine.

When the target arrives:

1. Execute the authorized observation.
2. Preserve actual screenshot bytes.
3. Verify SHA-256.
4. Create an observation record.
5. Resolve the pending media dependency.
6. Create a new composition version.
7. Preserve the original projected version.
8. Record the reconciliation.
9. Make both versions accessible in the UI.

The new version must be causally linked to the previous version.

Do not overwrite existing media or historical composition state.

# 7. TESTING

Add focused tests for:
- Immediate rendering.
- No browser launch during projection.
- Persistence and restart.
- Immutable target.
- DAG dependencies.
- Composition versioning.
- Placeholder identification.
- Future observation.
- Artifact integrity.
- Dependency resolution.
- Reconciliation.
- Historical replay.

Maintain the existing regression suite.

Do not weaken tests to accommodate incorrect implementation behavior.

# 8. USER EXPERIENCE

The user should be able to:
- Schedule future media.
- See it immediately.
- Understand what is known and pending.
- Navigate the composition.
- Observe when actual media arrives.
- Compare projected and observed versions.
- Inspect the historical state.

Avoid presenting a generic scheduling status as the entire product.

The composition itself is the primary user-facing object.

# 9. PERFORMANCE

Measure the initial rendering and persistence cost.

The projection must not launch a browser.

Prefer:
- Lightweight image composition.
- Cached media.
- Lazy loading.
- SQLite.
- One browser worker.
- Incremental rendering.

Do not add heavyweight rendering dependencies without a demonstrated need.

# 10. DEVELOPMENT GOVERNANCE

Work phase by phase.

For every phase:
- Inspect.
- Implement.
- Test.
- Document.
- Record evidence.
- Create a Git checkpoint.
- Submit the gate report.

Do not claim independent review if the implementation agent performed the only review.

Preserve all previous project history.

# 11. START COMMAND

Start with Phase 0 of the TMO Next Harness.

Audit the certified TMO v0.1.0 repository and identify the minimum architectural changes required to support immediate temporal media composition.

Then propose the smallest implementation that passes the first vertical slice.

Do not start with a large redesign.

Do not begin by adding dependencies.

The first implementation milestone is:

**A user schedules a URL for three days in the future and can immediately open a real, persisted, rendered temporal media composition representing that request.**

The browser observation happens later.

The original composition remains available after the actual observation arrives.

Proceed only after documenting the baseline and obtaining the Phase 0 gate review.