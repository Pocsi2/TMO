# Reconstruction blocker analysis

Incident df9843ef-192c-4821-84fe-c1afa0adc888

The stored URL and exact target had no matching trusted snapshot. SnapshotRegistry.resolve in src/tmo/infrastructure/v5_snapshots.py returned BlockedReason before SnapshotReconstruction.perform reached its rendering transition. No renderer error, PNG write, verification or browser observation occurred. The two attempts used the same target. See INCIDENT_TRACE_df9843ef.md for the original event IDs and timestamps.

An ordinary mutable URL cannot supply verifiable future pixels now. The corrected UI makes immediate reconstruction optional and allows requesting or revalidating it later. Only an explicitly registered, target-bound, verified snapshot can satisfy the existing renderer. This limitation does not prevent an authorized future observation.

Implementation commits c9ba70c, 7f93bde and 5f4ea27. Evidence and review are recorded in PHASE_GATE_REPORT.md.
