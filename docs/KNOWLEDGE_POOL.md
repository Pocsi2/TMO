# TMO NEXT — Knowledge Pool

## Purpose

Working reference for Esteban, Juan and the Product Owner. Preserve the
pixel first foundation. Research informs architecture decisions. Production
changes require independent technical review and owner authorization.

## Core temporal contract

Evaluate target T using knowledge cutoff K, immutable evidence and versioned
rules. Record the selected evidence, validity intervals, assumptions, missing
dependencies and renderer version. Use half open validity intervals.

| Classification | Meaning |
|---|---|
| KNOWN | Direct observation at its recorded time |
| INFERRED | Result under an explicit assumption such as carry forward |
| UNKNOWN | Evidence or rules cannot resolve the state |

A future effective record is an assertion with provenance. Reproducibility
does not establish future factual accuracy.

## Research matrix

| Source | Useful mechanism | TMO decision |
|---|---|---|
| [XTDB](https://docs.xtdb.com/about/time-in-xtdb.html) | Valid and system time | ADAPT query semantics into SQLite |
| [eventsourcing](https://github.com/pyeventsourcing/eventsourcing) | Event replay and projections | ADAPT patterns using existing event store |
| [Temporal](https://docs.temporal.io/workflow-definition) | Deterministic replay from recorded history | STUDY replay boundaries |
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Media source ranges and tracks | STUDY coordinate mapping |
| [OpenUSD](https://openusd.org/release/user_guides/time_and_animated_values.html) | Authored time samples and value resolution | STUDY version selection |
| [GStreamer GES](https://gstreamer.freedesktop.org/documentation/gst-editing-services/gestimeline.html) | Media tracks and layers | DEFER runtime integration |
| [Remotion](https://github.com/remotion-dev/remotion) | Frame addressed rendering | STUDY; custom license requires review |
| [Blender VSE](https://www.blender.org/) | Strip composition | DEFER application runtime |
| [NetworkX](https://networkx.org/documentation/stable/reference/algorithms/dag.html) | Dependency ordering and cycle detection | ADAPT small deterministic algorithms |
| [StoryTangl](https://storytangl.readthedocs.io/en/latest/) | Research on traversal of narrative possibilities | STUDY authored branches |
| [ink](https://github.com/inkle/ink) and [Yarn Spinner](https://github.com/YarnSpinnerTool/YarnSpinner) | Authored branching | STUDY scenario definitions |
| [Apache Flink](https://nightlies.apache.org/flink/flink-docs-master/docs/concepts/time/) | Event time and watermarks | DEFER distributed runtime |
| [SimPy](https://simpy.readthedocs.io/en/stable/index.html) | Discrete event model clock | HIGH RISK for oracle semantics; REJECT in core |
| [MIT TeleAbsence](https://www.media.mit.edu/articles/teleabsence/) | Research on recorded presence | STUDY interaction design |
| [UCL Atemporal Memory](https://www.ucl.ac.uk/bartlett/architecture/exhibitions/bartlett-fifteen-show/design-performance-interaction-projects/atemporal-memory) | VR exploration of recorded movement | STUDY experience design |
| [Tidmarsh](https://projects.livingobservatory.org/projects/lo-sensor-network) | Archived and live sensor observations | STUDY provenance |

## SimPy risk

SimPy can advance model time far beyond the last observation. Treating its
output as factual foresight creates a serious semantic risk for TMO. The
library itself is a simulation tool. Keep it outside the core resolver.
Any separately reviewed experiment must specify model version, scenario,
inputs, horizon and uncertainty. Simulation is excluded from the TMO oracle.

## TMO integration

- pixel_temporal_resolver.py selects versions using target and knowledge
  cutoff. Record selection reasons and classification per region.
- pixel_projection.py records rules, evidence and assumptions in the manifest.
- temporal_compositor.py renders verified pixels.
- v5_reconstruction.py acquires authorized source evidence.
- v5_observation.py handles independent factual observation and reconciliation.
- The workspace displays classification, source time and target time.

## Verification design

Resolve the same inputs twice and compare manifests and normalized pixels.
Test validity boundaries, late knowledge, ambiguous versions and missing
regions. Carry forward must be INFERRED. Navigation must remain read only.
Preserve the projection when a later observation is reconciled.

## Open research

Measure Windows memory and latency for large images. Review license terms
for specific dependency releases before adoption. Investigate primary sources
for Remote Space and Remote Time. Define scenario evidence and uncertainty
for any proposed rule.

## Governance

Esteban review PENDING. Product Owner authorization is required for
implementation. This document contains research recommendations. No
production changes or dependency adoption are authorized by this record.

See [detailed research](audits/TEMPORAL_ORACLE_RESEARCH.md) for source
metadata, risks and the proposed verification sequence. Repository activity
and licensing require periodic refresh.
