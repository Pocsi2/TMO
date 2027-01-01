# Phase 12.11 architecture audit — Stage A

Scope: read-only source inspection and existing local tests. No production changes, new models or external captures.

## Baseline

HEAD 5aa69de59df0f3f0666c7f00e2662a9f7293554e, branch feature/phase-07-live-verification, clean and synchronized at audit start. The published phase12-10 tag points to documentation commit 3629b6b; its build source is f1b42276ea0d7a019b5e3ad3f105925aa0f649fa. See docs/evidence/phase1210_packaging/PUBLICATION_RECORD.json and BUILD_MANIFEST.json. This release was scoped to Phase 12.10 and does not certify scene evolution.

## Findings

1. Scene representation: pixel_projection.create_pixel_projection creates a capture-scoped scene name and horizontal pixel crops. The older TemporalMediaComposition has composition and version identity, but is a separate domain path.
2. Identity: pixel_decomposition.extract_regions derives region UUIDs from parent identity and geometry. A new capture or changed geometry does not preserve logical object identity. Cross-capture identity requires explicit mapping.
3. Elements: PixelRegion and PixelRegionVersion bind crop bytes, position, layer, observed time, validity, recording time and provenance. Pixel crops do not recover browser objects.
4. Validity: the pixel resolver applies half-open intervals and K eligibility. The legacy composition store also queries versions by valid and recorded time.
5. Dependencies: temporal_media.TemporalMediaComposition has prerequisite edges, alternatives, deterministic topological ordering and cycle rejection. The active pixel model does not yet evaluate a general versioned causal rule graph.
6. Transformations: temporal_models executes preservation, explicit horizontal reflection and a two-region swap. Model rules have an effective instant and recorded time. Movement is listed as unavailable; general visibility transitions and dependency-driven rules are absent.
7. Rendering: temporal_compositor.compose accepts positioned layers, opacity, visibility, masks and transforms. Its dependency handling resolves layer resources. It does not establish event causality or model rule eligibility.
8. Lifecycle: v5_pipeline and v5_observation manage separately authorized observation and reconciliation. Projection and observation artifacts remain separate. HistoryReader reads events without capture.
9. Replay: replay_pixel_projection validates original source crops and bindings. It is not a general evolved-scene replay contract.
10. Smallest extension: an adapter for versioned scene rules and deterministic state planning before the existing compositor. Reuse K filtering and graph validation concepts. Avoid a second pixel resolver or renderer.

## Temporal boundaries

New source projection currently requires K < T in create_pixel_projection. The requested K <= T boundary needs an explicit decision before implementation. Historical resolver queries support independent T and K. Preserve that behavior. Pixel metadata must be readable and hash-valid to determine K, even when its pixels are excluded. Hashes do not authenticate caller-supplied timestamps.

## Test evidence

Executed on Windows with PYTHONPATH=src and QT_QPA_PLATFORM=offscreen:
python -m unittest tests.unit.test_knowledge_scope tests.unit.test_pixel_temporal_resolver tests.unit.test_temporal_composition_boundaries tests.unit.test_temporal_models tests.unit.test_pixel_reconciliation tests.unit.test_temporal_compositor

28 tests passed, exit 0. Qt emitted mirrored API deprecation warnings. The prior 401/401 regression and packaged smoke belong to the released Phase 12.10 evidence. No Phase 12.11 runtime or packaged acceptance was executed.

## Gate

12.11.0 PASS for the read-only architecture audit. Later gates remain unexecuted. Design direction has scoped AI review, with owner authorization required before implementation.

## Reproduced boundary risk

A direct synthetic call to temporal_compositor.compose with optional layers A→B→A and an independent required layer C returned a materialized PNG. A and B were marked MISSING without a cycle reason. CompositionBlocked derives from ValueError and the optional-layer error handler can downgrade it. The active pixel projection currently supplies no layer dependencies, so this is not evidence that the GUI accepts a causal scene cycle.

Before integrating a scene evaluator, validate the complete causal graph independently of raster fallback behavior. Reject cycles atomically, including optional nodes. Do not treat compositor resource resolution as a causal validator. No production fix was made in Stage A.

Reproduction uses a temporary PNG, Layer("A", ..., dependencies=("B",), required=False), Layer("B", ..., dependencies=("A",), required=False), and required Layer("C", ...). compose([A,B,C], (4,4), aware_timestamp) returns decisions B=MISSING, A=MISSING, C=REUSED. The reviewer and implementation agent both reproduced this with local synthetic pixels.
