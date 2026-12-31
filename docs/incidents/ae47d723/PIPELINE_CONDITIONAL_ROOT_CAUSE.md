# Conditional pipeline root cause

Capture ae47d723-14ae-4b53-8fdd-f5854dbe6e39

Read-only SQLite inspection on 2026-12-28. Baseline 9c95a5f. The original V5CaptureRequested event 9e1ea1bd-4e23-4e0e-afec-f684aef738dc records request_reconstruction=false and observation_authorized=true. V5CaptureScheduled 9f2b52f8-6942-4fb9-88ef-5366e88d1701 records the independent observation job.

The later V5ReconstructionRequested 6f1fbb42-f60b-4096-bf82-c5c213e28866 was recorded at 19:54:21 UTC, followed by V5ReconstructionResolving 78eda182-15fe-4895-91e3-8d3f76085796 and V5ReconstructionBlocked 1a718c86-e8b6-414e-af63-786f3f85a11c. A second generation repeated the lookup through e0a1473c-b96c-42bc-ac5e-f06516d2bf81, e2cdab70-8113-4d74-ba73-d0b3d93ccb6f and 5b94ec1b-1219-487f-a1b3-027c8a663022. Both blockers report no trusted snapshot for the exact URL and target.

The original submission did not enqueue reconstruction. The prior GUI revalidation action could call request_reconstruction for a NOT_REQUESTED capture, creating the later job despite the original false flag. The worker trusted that event and the state projection ignored the flag. The events establish the later request and causal chain; they do not establish which physical UI click or API caller initiated it. The serializer also used NOT_READY for an operation that was not requested.
