# TMO NEXT — Temporal oracle research

## Executive finding

Existing systems offer useful methods for time addressing, version selection,
rendering and replay. A future visual state requires available evidence or an
explicit model. A deterministic evaluation establishes reproducibility under
that model. It cannot establish what a mutable website will actually show.

This revised proposal treats misuse of SimPy as a HIGH architectural risk for
the deterministic foresight objective. Its simulation clock can advance through
distant modeled events without acquiring evidence of that future.
The risk is mistaking model output for future knowledge. SimPy itself is a
discrete event simulation library, not a malicious or inherently unsafe tool.
The current pixel pipeline remains the visual foundation.

## Evidence matrix

Repository links identify the official projects. Push dates and archive flags
were read from GitHub repository metadata during this review. A recent push
does not establish release support or quality. Licenses below are repository
metadata where identified. Check the specific release and dependency licenses
before distribution. Cost estimates are qualitative, without benchmarks.

| Project and source | Mechanism and boundary | Recommendation | Metadata and cost |
|---|---|---|---|
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO), [schema](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/main/docs/tutorials/otio-serialized-schema.md) | Source ranges, tracks and timeline coordinates describe editorial intent. Media rendering remains separate. | STUDY ranges and coordinate mapping | Apache-2.0, pushed 2026-12-18, active flag; native library adds packaging work |
| [GStreamer](https://github.com/GStreamer/gstreamer), [GES timeline](https://gstreamer.freedesktop.org/documentation/gst-editing-services/gestimeline.html) | Tracks, layers, clips and committed edits produce media streams. Useful for continuous playback and export. | DEFER runtime | Repository has multiple licenses; pushed 2026-12-31, active flag; native plugins and Windows distribution add cost |
| [OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD), [time samples](https://openusd.org/release/user_guides/time_and_animated_values.html) | Authored time samples and value resolution support animated attributes and held values. Samples require authored data. | STUDY value resolution | License requires release review, pushed 2026-12-24, active flag; substantial native runtime |
| [Remotion](https://github.com/remotion-dev/remotion), [license](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md) | Frame addressed React rendering can reproduce authored scenes. External inputs need freezing. | STUDY frame inputs | Custom license with eligibility conditions, pushed 2026-12-30, active flag; Node and browser rendering |
| [Blender](https://github.com/blender/blender) | Video sequencer strips place media in time and composite layers. | DEFER runtime | GPL terms require release review, pushed 2026-12-31, active flag; large application |
| [XTDB](https://github.com/xtdb/xtdb), [time model](https://docs.xtdb.com/about/time-in-xtdb.html) | Valid time and system time permit as-of queries and retroactive corrections. Future validity is an assertion. | ADAPT temporal query semantics | MPL-2.0, pushed 2026-12-28, active flag; database service adds operational cost |
| [eventsourcing](https://github.com/pyeventsourcing/eventsourcing) | Python event streams, snapshots and projections support replay and read models. | ADAPT replay practices | BSD-3-Clause, pushed 2026-12-24, active flag; existing SQLite store avoids a second framework |
| [Temporal Python SDK](https://github.com/temporalio/sdk-python), [workflow determinism](https://docs.temporal.io/workflow-definition) | Recorded history supports deterministic workflow replay and durable activities. | STUDY replay boundaries | MIT, pushed 2026-12-30, active flag; service and workers add operational cost |
| [Apache Flink](https://github.com/apache/flink), [time and watermarks](https://nightlies.apache.org/flink/flink-docs-master/docs/concepts/time/) | Event time and watermarks handle out of order streams. Watermarks express progress assumptions. | DEFER runtime | Apache-2.0, pushed 2026-12-30, active flag; distributed runtime |
| [NetworkX](https://github.com/networkx/networkx), [DAG algorithms](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.topological_sort.html) | Topological order and cycle detection support dependency evaluation. Multiple orders can exist. | ADAPT algorithm with stable tie breaking | BSD terms require release review, pushed 2026-12-30, active flag; small graph can use Python |
| [StoryTangl](https://github.com/derekmerck/storytangl), [documentation](https://storytangl.readthedocs.io/en/latest/) | Research platform for traversal of narrative possibilities. Branches require authored constraints. | STUDY traversal | MIT, pushed 2026-12-29, active flag; research maturity requires evaluation |
| [ink](https://github.com/inkle/ink) and [Yarn Spinner](https://github.com/YarnSpinnerTool/YarnSpinner) | Authored branching and state traversal support scenario choices. | STUDY | MIT, pushed 2026-11-16 and 2026-12-23, active flags; additional runtimes unnecessary |
| [SimPy](https://simpy.readthedocs.io/en/stable/index.html), [basic concepts](https://simpy.readthedocs.io/en/4.1.1/simpy_intro/basic_concepts.html) | Discrete event simulation advances a model clock and processes events. Model assumptions determine results. No evidence of future website content is acquired. | REJECT for the core oracle. HIGH architectural risk | MIT per documentation, Python library; repository activity not checked |
| [MIT TeleAbsence](https://www.media.mit.edu/articles/teleabsence/), [UCL Atemporal Memory](https://www.ucl.ac.uk/bartlett/architecture/exhibitions/bartlett-fifteen-show/design-performance-interaction-projects/atemporal-memory) | Research and VR experiences explore recorded presence and temporal navigation. | STUDY experience design | Research demonstrations, reusable engine and redistribution terms unverified |
| [Tidmarsh Living Observatory](https://www.media.mit.edu/projects/tidmarsh-living-observatory-portal/overview/), [sensor network](https://projects.livingobservatory.org/projects/lo-sensor-network) | Recorded and live sensor data support temporal exploration of a physical site. | STUDY provenance | Research infrastructure, deployment and reuse terms unverified |

Remote Space / Remote Time and time delayed casual telepresence require more
specific primary references before any implementation recommendation.

## Proposed temporal semantics

Evaluate a target instant T with a knowledge cutoff K and a versioned rule
set R. Each candidate carries its observation time, recorded time, validity
interval, provenance and evidence hash. Select only candidates recorded by K
whose asserted validity contains T. Resolve ties by an explicit rule or
return UNKNOWN. Future effective records remain assertions with provenance.
Use half open intervals [from, until) and stable ordering of dependencies.

Classify each result as KNOWN for directly observed evidence at its recorded
coordinate, INFERRED for an assumption such as carry forward, SIMULATED for
an explicit model and scenario, or UNKNOWN when evidence or rules cannot
resolve the request. Preserve these classifications per region and summarize
mixed outputs without claiming the entire frame is known.

## SimPy risk decision

The risk concerns temporal semantics and product claims. Fast forward can
produce a state days or years ahead in model time. The distance from the
last observation can grow without new evidence. Accuracy depends on the
model and its validation. Time distance alone does not establish error.
Reproducibility establishes
what the model computes under its assumptions. It provides no accuracy
guarantee for the real world.

For TMO, keep SimPy outside the core resolution path. Do not use simulated
events as factual observations, extend their validity automatically, or feed
them back into the factual evidence store. A future simulation experiment
requires an explicitly bounded scenario, model version, input provenance,
time horizon and uncertainty statement. Mark its output SIMULATED. Return
UNKNOWN when no supported rule or evidence exists. Review any proposed
simulation integration separately with Esteban and the Product Owner.

## Oracle design

The proposed resolver accepts target T, knowledge cutoff K, rule version R
and query mode. Projection requires K <= T and excludes evidence recorded
after K. Historical reconstruction may use K > T when explicitly requested
and must expose that later knowledge. An as-known-then query uses K <= T.

An observation at T is KNOWN only if its observation time equals T and its
durable record is visible at K. The current resolver uses observed < target
and therefore excludes equality. A separate exact observation query is
proposed for this case. Carry forward is INFERRED. A scenario is SIMULATED.
Missing evidence or unresolved conflicts produce UNKNOWN.

Current PixelRegionVersion.recorded_at_utc is supplied to the constructor.
It does not establish transaction time. The proposal requires a durable
event identity and store assigned recording time or sequence as the
knowledge boundary. Preserve the supplied time separately. Reject records
without verifiable provenance for as-known queries. Define the cutoff
against a consistent store snapshot.

Future effective assertions need their own authorized source, recording
time and validity interval. A future observation cannot enter an earlier
knowledge snapshot. The current resolver accepts only OBSERVED regions.
Keep authored future assertions distinct until an explicit supported
representation and policy are reviewed. Record the evidence IDs, validity,
assumptions, rule version and selected regions in the manifest.

Keep the resolution operation independent of wall clock progression.
The scheduler alone owns physical observation. Pixel rendering consumes
resolved regions and preserves provenance. No simulation clock can create
a factual capture or authorize a new observation.

## Mapping and smallest proposed change

| Existing component | Proposed responsibility |
|---|---|
| pixel_versions.py and pixel_temporal_resolver.py | Preserve version validity and knowledge cutoff. Return the selection reason and classify carry forward as INFERRED. |
| pixel_projection.py | Record target, cutoff, selected versions, rule version, assumptions and unresolved regions in a deterministic manifest. |
| temporal_compositor.py | Render selected verified pixels. Keep raster operations independent of source acquisition. |
| v5_reconstruction.py | Acquire authorized evidence and invoke resolution. Keep physical timestamps distinct from target. |
| v5_observation.py | Preserve the independently scheduled observation and reconcile against the immutable projection. |
| Workspace and temporal_navigator.py | Show the classification, source time, target and assumptions alongside the persisted artifact. |

Start with metadata and pure resolution over existing inputs. Keep pixel
first processing and the current scheduler. Defer simulation integration
until a concrete scenario demonstrates a need and receives separate review.

## Verification design

1. Resolve one target with a fixed cutoff twice and compare canonical manifests
   and normalized pixels. Pin rule and renderer versions.
2. Supply two observed versions with different validity intervals. Check
   inclusive start, exclusive end and exact observation time. Confirm the
   existing resolver excludes equality and the proposed exact query handles it.
3. Change K before a later recorded version. Confirm it cannot leak into the
   earlier result. Reject K > T in projection mode. Allow an explicitly
   labeled historical query with later knowledge. Reject forged recording
   times, ambiguous ties and missing required regions.
4. Carry one source forward and label it INFERRED. Confirm no factual
   observation is created by resolution or navigation.
5. Check a modeled future beyond the supported horizon. Return UNKNOWN.
   If a separately reviewed simulation is added, repeat it with identical
   inputs and mark its output SIMULATED without changing factual history.
6. Reconcile a separately observed image while retaining both originals.
7. Check a future effective assertion with provenance and reject an
   unrecorded assertion. Verify that an assertion never becomes KNOWN
   observation evidence by reaching its effective date.

## Risks and confidence

High confidence in the documented mechanisms and current TMO call path.
The proposed classification and manifest changes remain design proposals.
Memory scales with decoded image dimensions and retained regions. Measure
peak memory and evaluation latency on the target Windows machine before
setting budgets. Existing legacy snapshot paths require compatibility review.
No external website can provide an unobserved future state from pixels alone.

## Review

Recommendation for Esteban is ADAPT the time selection and replay principles,
STUDY media composition, DEFER new runtimes and REJECT SimPy in the core
oracle because of the risk of conflating model time with factual time.
Esteban issued REJECTED on the first proposal and APPROVED the revised
design and its limits after independent read only review. This approval
covers the proposal. Before implementation, specify the store assigned
time or sequence and the exact observation query format in the detailed
design. Product Owner authorization is required for implementation.
No production code or dependencies were changed.
