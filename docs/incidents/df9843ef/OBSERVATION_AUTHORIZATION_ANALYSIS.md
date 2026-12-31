# Observation authorization analysis

The original request payload has observation_authorized=false, originating from the unchecked GUI checkbox (v5_workspace.py) and the submit default (v5_pipeline.py). The old submit unconditionally appended V5CaptureScheduled. The old dispatcher checked the flag only after due, and the UI displayed raw metadata without distinguishing consent.

The correction appends V5ObservationAuthorized only after explicit GUI confirmation or an explicitly confirmed application call. Original request and target remain unchanged. The scheduler and dispatcher check effective consent. An unauthorized request is AWAITING_AUTHORIZATION until the target, then AUTHORIZATION_EXPIRED. Legacy scheduled events do not imply consent. The effective scheduling time comes from the consent event for legacy requests. Existing denied events remain historical.

Scheduler waits until the target despite the window starting 10 seconds earlier; execution is allowed through the window end, 30 seconds after target. Actual capture time remains separate. The original target is 2026-12-30T17:48:43+00:00. The operator must authorize before it; no consent was added to the actual incident database.
