# v5 Phase 3 — rendering evidence

At `bf1850065c3bd82dc02c7397e946bb818a4e7018`, the local fixture tests create a real PNG, register its SHA-256 and target binding, reconstruct it, compare the persisted bytes and verify the manifest after restart. The UI test loads the verified image and rejects a corrupted copy.

Crash tests recover a published pair without duplicate verified events, quarantine unbound images and retain conflicting evidence as failed. A slow recovery test verifies work runs off the GUI thread. See [test report](IMMEDIATE_RECONSTRUCTION_REPORT.md).

The fixture is a locally generated test image. It does not demonstrate a live website's future state. No user screenshot is committed to Git.
