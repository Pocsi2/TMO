# Phase 12.11 gap analysis

| Requirement | Existing support | Gap / proposed next design |
|---|---|---|
| Stable scene and element identity | Capture-scoped crop IDs, legacy composition IDs | Explicit logical scene/element identity and mapping across versions |
| K/T eligibility | Pixel version resolver and K-scoped manifests | Apply the same cutoff to immutable rule and event versions |
| Causal relationships | Legacy media prerequisite DAG and cycle rejection | Bind rule inputs and outputs to scene elements, with atomic failure on missing dependencies or cycles |
| Temporal rules | Preservation, reflect and swap at an effective instant | Define versioned validity intervals, visibility and declared movement; no inferred external events |
| Raster output | Existing Layer supports position, opacity, visibility and transforms | Translate an evaluated scene plan into layers; preserve explicit paint order |
| Provenance and replay | Hashes, source-bound replay and model evidence | Bind rule versions, dependency decisions and per-element provenance in a new manifest version |
| UI and lifecycle | Existing source/projection/observation views and independent scheduler | Show K/T, classification and rule provenance without changing observation ownership |

## Design recommendation

Use a thin scene planning adapter before raster composition. Resolve admissible pixel versions through the existing resolver. Select only rule versions recorded by K and valid at T, then evaluate dependencies in deterministic order. Reject cycles, missing required inputs and conflicting writes. Pass a resolved layer plan to the existing compositor.

Separate causal evaluation from layer painting. Specify movement units, interval boundaries and rounding before implementation. A declared movement is SIMULATED under the requested model and never an observed external event. PRESERVED retains source pixels under a stated assumption. UNKNOWN remains unknown when no rule or evidence supports a change.

Keep post-K content and identifiers out of the reproducible projection manifest. If exclusion diagnostics are needed, store them separately with restricted scope. Missing or corrupt supplied metadata may still block cutoff determination. The new contract must document this limit.

Use a new versioned replay path that binds scene, rule, evidence, K/T, renderer and configuration. Preserve the existing source-bound replay checks. Keep the scheduler and factual observation lifecycle unchanged.

## Decision needed

Approve the proposed design direction before Stage B contracts and implementation. Decide whether equal K and T is a separate immediate projection mode or remains rejected by the current future-only entry point. No production implementation is authorized by this audit.
