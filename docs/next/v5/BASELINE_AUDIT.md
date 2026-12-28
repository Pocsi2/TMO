# v5 Phase 0 — Baseline audit

Source 3d4a436d19f6f3878903bd1f0e3154bf2528fc9e, clean tree. Certified v0.1.0 remains at 9a781a6 under its recorded scope. Subsequent Next v1–3 work remains in history and is not certified against v5.

| Existing component | Reuse and limitation |
|---|---|
| CaptureRequest, SystemPhysicalClock, TemporalScheduler | Preserve UTC targets and due windows. Current product admission is +1 to +7 days; v5 requires T0 to +7 days. Define boundary behavior in Phase 1. |
| ProjectionService, SQLiteEventStore | Persist request, projection and causal events. Existing dispatcher polls events; no durable reconstruction job lifecycle exists. |
| SQLiteCompositionStore and media DAG | Preserve historical documents. General branches and preview cards do not fulfill complete screenshot reconstruction. Use dependencies only when required. |
| DesktopDispatcher, CaptureFence, BrowserObservationProvider | Reuse bounded browser execution, authorization, one-shot claims and restart handling. Dispatcher requires the application to be running. |
| MediaStore, ProviderArtifactStore | File staging, non-overwriting publication and SHA-256 readback. Add date/capture organization and manifests for v5. |
| ReconciliationService, HistoryReader | Reconcile stored evidence and replay read-only. Extend linkage to reconstruction and versioned image artifacts. |
| Workspace | Qt widgets and verified QPixmap observation preview exist. No QFileSystemModel/QTreeView capture browser or complete reconstructed-image workflow. |
| Access resilience and forensics | Preserve bounded retries, host admission and redaction. No new crawler or browser framework needed. |

Current URL flow: Workspace.submit → CaptureRequest → ProjectionService → composition placeholder → DesktopDispatcher at due window → browser provider → stored PNG and verification → reconciliation. The placeholder is not a reconstructed screenshot and must not count as v5 success.

[Regression](BASELINE_REGRESSION.json) passed 208/208 on Windows 10, Python 3.14.11, SQLite 3.50.4. [Capture measurement](BASELINE_CAPTURE.json) passed a real Chromium loopback fixture, 3.25 s elapsed, 325308416 bytes sampled peak process-tree RSS, 3.0625 s sampled CPU, zero observed remaining processes. RSS sampling may double-count shared pages and miss peaks. This is developer-host source execution, not total-system 4 GB certification. No new public capture was made.

Phase 0 changes are documentation only.
