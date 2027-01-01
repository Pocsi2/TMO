# Phase 12.10 resolver audit

Baseline 6ac439d4e7930b8ab68893ed35b51fb79e4374fd, branch feature/phase-07-live-verification. Initial working tree clean. Production code unchanged during investigation.

## Actual call path

    V5 submission / event persistence (v5_pipeline)
      -> authorized reconstruction worker (v5_reconstruction.carry_forward)
      -> Playwright source observation
      -> pixel_projection.create_pixel_projection
      -> pixel_decomposition.extract_regions
      -> PixelRegionVersion.create / persist_version
      -> pixel_projection.render_pixel_versions
      -> read_version -> resolve_versions
      -> temporal_models.execute_temporal_model
      -> temporal_compositor.compose -> PNG + evidence
      -> artifact persistence / verification in v5_reconstruction
    Independent observation -> v5_observation / durable scheduler

The normal creation path makes source crops with open-ended validity beginning at observation and recorded at K. The general render entry accepts explicitly persisted versions. It is used below with synthetic evidence, without network access. Synthetic future-effective validity is a declared fixture assumption, not an observation of the future.

## Field semantics

| Field | Actual meaning / comparison |
|---|---|
| target_utc (T) | Requested modeled coordinate; used for validity and model rules. |
| known_at_utc (K) | Knowledge cutoff passed to resolution; recorded_at and observed_at must both be <= K. |
| observed_at_utc | Timestamp attached to the observed region. Must also be <= T. |
| recorded_at_utc | Version recording coordinate; must be >= observed_at and <= K. Supplied by caller. |
| valid_from_utc | Inclusive validity start. |
| valid_until_utc | Exclusive end, or open when null. |
| validity_provenance | Required nonempty declaration, not independent authentication. |

## Confirmed behavior

The resolver validates each version, accepts only observed regions, filters by K and half-open validity, then ranks by observed time, validity start and recording time. Equal-rank conflicting pixels or geometry yield UNKNOWN. Equivalent ties use version ID. Missing eligible evidence yields UNKNOWN and rendering blocks. The current rejection labels combine observed/recorded cutoff and validity failures rather than exposing every requested reason code.

## Risks and open hypotheses

No future-pixel selection defect has been established by source inspection. All supplied assets are loaded and verified before eligibility. A corrupt post-K asset may therefore block a historical render. Rejected candidate metadata is included in render evidence. These are possible as-of noninterference issues distinct from choosing future pixels. Caller-supplied timestamps and provenance are not independently authenticated. The ordinary GUI path creates only current-source versions, without discovering arbitrary historical versions.

## Simulation design

Persist synthetic observed pixel versions using production extraction and version storage. Run production resolution and rendering with A–E, boundaries, changed input order, conflicts, corrupted/missing assets and fresh-process replay. Compare normalized RGBA pixels to independently specified expected images. Inject an intentionally incorrect K as a negative control, explicitly distinguished from an actual production defect. Do not create live observations or modify the scheduler. Record rejection reasons, timings, hashes and artifact paths. Review the results before any production correction.
