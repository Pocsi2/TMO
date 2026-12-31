# Phase 12.2 — Temporal model contract

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

The executable registry in temporal_models.py exposes preservation, pixel transformation and declared region swap at version 1. Other contracts remain unavailable. Each execution receives resolved versions, target T and knowledge cutoff K. Unknown IDs, disabled execution and rules recorded after K are rejected. Operations bind region and version IDs and source pixel hashes. Replay checks the requested specification.

Preservation carries observed pixels forward. Reflection applies an authored rule. Region swap places two equal adjacent unmasked regions at exchanged positions after a declared effective instant. The rule reference and recording time are supplied by the caller and require trustworthy provenance for real use. No simulation is executed.

Evidence: tests/unit/test_temporal_models.py, test_declared_region_swap.py and test_pixel_temporal_resolver.py. Results are recorded in Phase 12.6 and 12.8.


