# Phase 12.3 — Temporal evidence and version lineage

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

PixelRegionVersion records content identity, observed time, validity interval, recorded time and provenance. resolve_versions selects observed versions valid at T and recorded by K. It rejects ambiguity and excludes later evidence. read_version verifies content and identity. Projection manifests bind source and selected versions, and replay rechecks them.

The standard source path creates two horizontal strips per capture. Region IDs include the capture scene identity. Cross-request matching and automatic discovery are not implemented. A compatible extension would require an explicit stable scene and region mapping, verified source versions and a bounded index queried by scene and recorded time. No automatic matching is claimed.

Tests cover target selection, cutoff, conflicts, tampering and replay in test_pixel_temporal_resolver.py and test_declared_region_swap.py.


