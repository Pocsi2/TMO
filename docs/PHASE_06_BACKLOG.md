# Phase 6 — Reconciliation Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P6-01 | Projection/observation association | Reconciliation references stored request, projection, and completed observation IDs; association is causally persisted | PASS |
| P6-02 | Temporal comparison | Signed capture-to-target deviation plus frozen-window check, including a real capture finishing outside the window | PASS |
| P6-03 | Artifact integrity | Bounded streaming re-read of durable bytes; compare size/SHA-256 and detect missing, changed, or oversized media | PASS |
| P6-04 | URL/evidence comparison | Report original/final URL and projection provenance; no inferred page content or visual scoring | PASS |
| P6-05 | Outcome classification | Reconciled, differences, pending, unavailable, integrity failure, and reconciliation failure | PASS |
| P6-06 | Immutable persistence | Schema 6 reconciliation table and event; source projection and observation remain unchanged | PASS |
| P6-07 | Full regression and attributable evidence | Phase 6 runner; 65/65 PASS with actual environment and no external network | PASS |
| P6-08 | Independent review and corrections | Independent review approved implementation checkpoint `1c3e4d2` and report checkpoint `03c7eed` | PASS |
| P6-09 | Gate decision and remote checkpoint | Mandatory tests PASS, independent review and human Team Lead APPROVED, verified remote SHA | PASS |

Visual comparison is unsupported because projections contain no future page pixels. The redirect and integrity cases use actual controlled local Chromium captures; no external website was contacted.
