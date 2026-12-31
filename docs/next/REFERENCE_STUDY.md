# TMO Next — reference study

The Harness identifies the following design references. This is a conceptual review of published repository descriptions and documentation, not an integration or license clearance. No external code is vendored.

| Reference | Applicable concept | TMO use case |
|---|---|---|
| [StoryTangl](https://github.com/derekmerck/storytangl) | Dependency resolution over a narrative graph | Resolve known and pending media in deterministic order. |
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Tracks, clips, gaps, references | Describe layers and pending slots in a small Python model. |
| [Remotion](https://github.com/remotion-dev/remotion) | Declarative rendering | Separate composition description from presentation. |
| [XTDB](https://github.com/xtdb/xtdb) | Valid and transaction time | Query what was known at a given time about a target. |
| [eventsourcing](https://github.com/pyeventsourcing/eventsourcing) | Event projections and reconstruction | Rebuild versions from existing SQLite events. |
| [NetworkX](https://github.com/networkx/networkx) | DAG traversal and cycle checks | Validate media dependencies with deterministic ordering. |
| [Temporal Python](https://github.com/temporalio/sdk-python) | Durable execution and replay boundaries | Keep physical effects outside replay. |
| [GStreamer](https://gitlab.freedesktop.org/gstreamer/gstreamer) | Media editing services | Evaluate later for audio and video. |
| [Qt Quick](https://github.com/qt/qtdeclarative) | Declarative native presentation | Compare with existing PySide widgets for preview. |
| [React Flow](https://github.com/xyflow/xyflow) | Node and edge interaction | Reference a graph inspector without adding a web stack. |
| [ink](https://github.com/inkle/ink) and [Yarn Spinner](https://github.com/YarnSpinnerTool/YarnSpinner) | Branching state and runtime separation | Inform alternative references without introducing a scripting language. |

Prioritize existing Python, SQLite and Qt. Evaluate licenses, Windows packaging, maintenance and resource cost before adopting dependencies. The reference concepts do not establish physical access to future media.
