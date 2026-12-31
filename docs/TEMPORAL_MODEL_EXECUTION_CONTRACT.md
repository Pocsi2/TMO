# Temporal model execution contract

## Phase A

Incident 9fd14cee: the caller explicitly requested carry-forward and cancelled
the scheduled observation in its finally block. There was no model discovery
step. The existing T/K resolver and raster compositor executed correctly.

## Contracts

A model has an immutable identifier and version. Discovery reports availability.
Selection is explicit. Execution receives verified selected pixel versions,
target T, knowledge cutoff K and a versioned rule. It returns per-region
operations and a reproducible record of inputs, rule, decisions and provenance.
A failed or unavailable model never silently becomes preservation.

- PRESERVATION_MODEL preserves selected observed pixels under carry-forward.
- MOVEMENT_MODEL would place verified regions using an explicit motion rule.
  It is unavailable until a bounded spatial contract is implemented.
- PIXEL_TRANSFORMATION_MODEL supports an explicitly authored horizontal
  reflection effective at a specified UTC coordinate. It transforms observed
  pixels, and makes no claim about future facts.
- TEMPORAL_REGION_EVOLUTION_MODEL would select evidenced region versions
  under authored validity intervals. The existing resolver supports selection;
  no separate evolution model is registered.
- SCENARIO_SIMULATION_MODEL is outside the approved no-simulation scope.
  Its contract is unavailable and no simulation is executed.

Record AVAILABLE, SELECTED, EXECUTED, REJECTED, UNAVAILABLE and FAILED as
separate decision facts. A successful execution includes actual output
operations bound to input versions. Preservation remains INFERRED when T is
later than observation. Explicit transformations remain INFERRED.

## Lifecycle ownership

Projection owns its artifacts. Export reads verified artifacts and writes only
the destination. Scheduling and explicit cancellation own observation state.
Reconciliation reads both immutable artifacts. Export never calls cancellation.
The prior ad hoc export finally block was the source of cancellation.

## Acceptance

Exercise production selection and rendering with two target coordinates,
explicit rule versions, provenance and a disabled-model negative control.
Verify export and reopen leave the durable job identity and target unchanged.
Test explicit cancellation independently. Preserve legacy replay and run
regression tests before review.

Phase A design review: Rodrigo APPROVED with conditions, Esteban APPROVED with conditions. Rule provenance must include recorded time at or before K. Bind specification to request and replay. Verify transformed pixels during reconciliation. AI review only.
## Phase 12 model contract

DECLARED_REGION_SWAP_MODEL version 1 accepts a rule reference, recording time and effective UTC instant. At or after the effective instant it exchanges two equal adjacent unmasked regions, horizontally or vertically. Before the instant it preserves their positions. The production source path currently extracts vertical strips. Rule references and recording times are supplied by the caller. Unsupported geometry blocks execution. The output records source versions and placement operations. This model represents an authored change and makes no factual claim about future web content.
