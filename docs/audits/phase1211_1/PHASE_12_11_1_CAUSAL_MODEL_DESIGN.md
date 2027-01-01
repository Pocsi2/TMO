# Proposed diagnostic contract

Design only. Preserve existing manifests and the resolver, renderer and scheduler.

Compute a semantic baseline from selected source element geometry, visibility and paint order. Compare it with the evaluated scene using stable element IDs. Ignore timestamps, classification and encoding when testing state equality. Count eligible rules, executed rules, effective state-changing rules, preserved/simulated/inferred elements and uncovered regions. Record semantic changes separately from normalized pixel differences. A move with zero displacement or setting visibility to its existing value is a no-op even if classified SIMULATED or INFERRED.

Proposed status precedence

1. BLOCKED if validation or required dependencies fail. Do not publish a successful partial render.
2. PARTIAL_EVOLUTION if effective state changes exist and the requested scene has unresolved coverage. Expose the unknown regions.
3. STATE_EVOLVED if effective state changes exist with complete coverage.
4. PRESERVATION_ONLY if executed rules explicitly preserve and no effective state change occurs.
5. RULES_EXECUTED_NO_STATE_CHANGE if non-preservation rules execute without an effective change.
6. NO_RULES_APPLIED if no rule executed. Include reasons such as outside validity or false trigger. Distinguish an empty rule set from an unevaluated scene.

Report a separate evaluated flag and coverage status so a blocked or unevaluated scene cannot be mistaken for a successful no-op. An empty rule set currently initializes elements as PRESERVED; a future change must explicitly disclose the carry-forward assumption and keep unsupported external changes UNKNOWN. Do not claim a prediction from a preservation baseline. Explicit movement is a modeled change under a declared rule. Evidence-based inference must identify admissible evidence and the inference rule; an unsupported website change remains UNKNOWN.

Minimal correction proposed after approval

- Add a pure diagnostic over the existing evaluated plan and source baseline, without changing selection or raster output.
- Add a versioned diagnostic section to new composition manifests and expose it in the workspace and confirmation summary. Preflight can describe declared operations, while final status must reflect actual evaluated results.
- Show PRESERVATION_ONLY as a baseline and identify absent evolution evidence. Keep requested and effective model distinct.
- Add deterministic tests and legacy-manifest handling. Leave historical manifests, jobs and screenshots untouched.

The current model supports opaque horizontal strips, preservation, visibility and bounded movement. It cannot infer news headlines or recover hidden background. A changed scene can still have identical pixels, and different pixels can arise from rendering alone.
