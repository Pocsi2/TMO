# Phase 12.4 — Declared temporal change

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

DECLARED_REGION_SWAP_MODEL version 1 accepts a rule reference, recorded time and effective time. When T reaches the effective instant, two equal adjacent unmasked regions exchange positions. Before that instant their observed positions are preserved. The renderer uses the output coordinates and reconciliation verifies pixels at those coordinates.

This is a deterministic projection of an explicitly authored spatial change. It supplies no knowledge of future website content. Odd sized strips or incompatible regions block execution. Rule authenticity is supplied by the caller.

Tests: test_declared_region_swap.py covers before and after targets, replay, reconciliation and cutoff rejection.


