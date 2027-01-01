# Gate 12.9.3.5 — Real-world URL validation

PHASE STATUS: PASS (httpbin one-shot live execution)
IMPLEMENTATION REVIEW: PENDING for final gate 12.9.3.6
PRODUCT OWNER AUTHORIZATION: PENDING for 12.9.3.6

Base HEAD 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Changes remain uncommitted.

## Live execution

URL https://httpbin.org/html. The [httpbin project](https://github.com/postmanlabs/httpbin) documents an HTTP testing service. A physical Chromium source capture and a separately scheduled physical observation were made using the production supervisor, SQLite event store, browser worker and reconciliation path in an isolated local workspace. The test used the physical clock.

Capture ID 9bc1700e-9875-4f10-a14d-44d4bda3e67b.

| Stage | UTC |
|---|---|
| Source observed | 2027-01-01T02:29:24.103803+00:00 |
| Knowledge K | 2027-01-01T02:29:24.713487+00:00 |
| Projection created | 2027-01-01T02:29:25.343457+00:00 |
| Target T | 2027-01-01T02:31:50.763143+00:00 |
| Factual observation | 2027-01-01T02:31:53.551041+00:00 |

Actual observation was 2.787898 seconds after T, within the configured window. The model PIXEL_TRANSFORMATION_MODEL v1 executed an explicitly authored horizontal reflection at T. Its provenance says INFERRED / TRANSFORMED. This rule does not predict the website's future behavior.

Projection MATERIALIZED, observation OBSERVED, reconciliation RECONCILED. The event history contains scheduling, claim, start, verified factual artifact, completion and reconciliation. Read-only inspection verified five PNG files against recorded SHA-256 and dimensions. Source and later observed PNG have the same hash. Projection versus observation differs at 167976 of 1024000 pixels, as recorded by the reconciler. The result does not demonstrate anticipation of an external change.

## Artifacts

Under work/phase1293_live_httpbin/captures/2027/01/01/9bc1700e-9875-4f10-a14d-44d4bda3e67b/:

| File | SHA-256 |
|---|---|
| projection/source.png | 3d832d2d1c5eb1872eb54dd18e1a3f6c5ef9a6dceb7a43870a8fea71b7d2ad8b |
| projection/projection.png | 6007037fb19e1460875b0f303a26c0d1fe19a1c8ecc97d6f664af31f3b0bb36d |
| observation/observed.png | 3d832d2d1c5eb1872eb54dd18e1a3f6c5ef9a6dceb7a43870a8fea71b7d2ad8b |
| reconciliation/reconciled.png | 3d832d2d1c5eb1872eb54dd18e1a3f6c5ef9a6dceb7a43870a8fea71b7d2ad8b |
| reconciliation/difference.png | 4807cbc5435e7fbcfa8a8edb19e41614d03ffaa085c2149f4fef7fdfb0598ff3 |

All are 1280x800. Source and projection were opened and visually inspected. The local inspection.json and validation.json contain the event and model evidence. Media and databases remain local and ignored by Git.

## Execution and recovery

Scripts/validate_phase1293_live.py uses an isolated workspace and real clock. scripts/inspect_phase1293_live.py inspects an existing workspace read-only without navigation. Commands used PYTHONPATH=src and QT_QPA_PLATFORM=offscreen.

    python scripts/validate_phase1293_live.py --workspace work/phase1293_live_httpbin --reuse-empty-workspace
    python scripts/inspect_phase1293_live.py --workspace work/phase1293_live_httpbin
    python -m py_compile scripts/validate_phase1293_live.py scripts/inspect_phase1293_live.py

An initial detached supervisor startup did not confirm readiness; no capture was submitted at that point. An isolated foreground supervisor recovered startup. The first candidate, example.com, completed its lifecycle, but its page explicitly discouraged testing and monitoring. It was not reused. Its report exporter failed on a mappingproxy; read-only inspection recovered the evidence without recapture. The exporter serialization was corrected. The httpbin run completed with exit 0. Both isolated workers were confirmed stopped after the runs.

The reuse option leaves an already running supervisor under its owner's control. For a fresh workspace without that option the validation script requests graceful shutdown of its own supervisor. Existing TMO workspaces were not modified.

## Limits

No new production code or scheduler changes in this gate. This is one public endpoint and one pair of physical observations. No claim of arbitrary website foresight or native GUI acceptance. Prior gate regression 396/396; this gate executed live validation and read-only integrity inspection, not a new full regression. Independent final review remains required in 12.9.3.6.
