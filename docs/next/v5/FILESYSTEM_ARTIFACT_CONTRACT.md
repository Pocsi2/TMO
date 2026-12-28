# Filesystem and artifact contract

Workspace root is user-local and configurable. SQLite is at tmo.sqlite3. Capture folder is captures/YYYY/MM/DD/<capture_id>/ using requested UTC date and stable UUID. Create request.json and manifest.json from persisted metadata. No empty image files. Reconstructed.png and reconstruction.json exist only on successful reconstruction. Observed.png and observation.json exist only after factual capture. Reconciled versions use reconciled/v0002.png and v0002.json with monotonic version IDs.

Paths must resolve beneath the workspace root. Reject traversal and unsafe links. Keep original bytes immutable. Write to a temporary file on the same volume, flush, validate PNG decoding, dimensions, byte size and SHA-256, then publish without overwriting an existing artifact. Verify readback. Record path, hash, size, dimensions, source, target, actual timestamps, provenance and version in the manifest and SQLite. Publish metadata atomically; record committed state only after durable file verification. Recover orphaned staging files by job identity; never infer success from a filename.

Use QFileSystemModel and QTreeView for navigation, QImageReader for lazy decoding and a details panel for metadata. Select only verified artifacts. A directory may exist while image reconstruction is blocked. UI reflects actual files and persisted status. Never load all history images into memory.

## Publication and crash recovery

Claim the job in SQLite first. Write a uniquely named temporary file in the destination directory, flush and verify it. Publish the immutable PNG without replacement, then atomically publish its manifest. Finally commit artifact metadata, verified events and job completion together in SQLite. The filesystem and SQLite cannot share a transaction.

On restart inspect claimed jobs and their expected paths. If a published PNG and manifest match the job identity, source binding, dimensions and hash, commit the missing database record idempotently. If only a temporary or unbound file exists, quarantine it and retry the pure reconstruction within its attempt budget. If published data conflicts, mark FAILED and retain evidence for inspection. Never infer success from a file alone. Physical capture uncertainty follows the existing capture fence.
