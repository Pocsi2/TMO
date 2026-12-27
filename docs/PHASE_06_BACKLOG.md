# Phase 6 — Reconciliation Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P6-01 | Projection/observation association | Reconciliation references stored request, projection, and completed observation IDs; association is causally persisted | PASS |
| P6-02 | Temporal comparison | Signed capture-to-target deviation plus frozen-window check | PASS |
| P6-03 | Artifact integrity | Re-read durable bytes and compare size/SHA-256; detect missing or changed media | PASS |
| P6-04 | URL/evidence comparison | Report original/final URL and projection provenance; no inferred page content or visual scoring | PASS |
| P6-05 | Outcome classification | Reconciled, differences, pending, unavailable, integrity failure, and reconciliation failure | PASS |
| P6-06 | Immutable persistence | Schema 6 reconciliation table and event; source projection and observation remain unchanged | PASS |
| P6-07 | Full regression and attributable evidence | Phase 6 runner; 63/63 PASS with actual environment and no external network | PASS |
| P6-08 | Independent review and corrections | Independent review of exact final pushed SHA | IN_PROGRESS |
| P6-09 | Gate decision and remote checkpoint | Mandatory tests PASS, independent review and human Team Lead APPROVED, verified remote SHA | BACKLOG |

Visual comparison is unsupported because projections contain no future page pixels. The redirect and integrity cases use actual controlled local Chromium captures; no external website was contacted.
