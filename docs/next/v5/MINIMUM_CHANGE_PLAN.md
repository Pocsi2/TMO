# Minimum change plan

Phase 1 freezes contracts for capture folders, manifests, UTC and original timezone, job states, bounded retries and the reconstruction adapter. Decide how T0 requests interact with the existing capture window and opt-in.

Phase 2 extends the existing Qt workspace with QFileSystemModel/QTreeView and a lazy verified image viewer. Reuse SQLite events and capture fencing. Add one durable reconstruction worker only if existing dispatch cannot represent its state. Recover interrupted writes without reporting success.

Phase 3 implements one explicitly validated deterministic source adapter and complete-input rendering. Keep unsupported sources blocked. Phase 4 connects actual observation to new reconciled versions. Phase 5 measures resources and exercises horizon and failure cases.

Retain the existing DAG for causal lineage and only use media dependency traversal where inputs genuinely require it. Do not add a rendering framework, broker or graph library. Preserve older composition records and historical gates. No production changes in Phase 0.
