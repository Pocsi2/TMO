# Knowledge Pool — Additional research for Rodrigo

## Finding

The closest mechanisms are temporal version queries, authored scene
composition and reproducible evaluation. None supplies the future contents
of an arbitrary website from its present screenshot. The distinction between
reconstructing an observed interval and forecasting beyond it determines
which methods are useful for TMO.

## Additional sources

| Project or paper | What it solves | Decision for TMO |
|---|---|---|
| [Retroactive Data Structures, Demaine et al.](https://erikdemaine.org/papers/Retroactive_SODA2004/) | Changes to operations in a historical sequence and queries over the resulting history. Retroactivity changes a data structure's interpretation. | ADAPT revision handling. Preserve original events and record a new interpretation with its knowledge cutoff. |
| [Lower Bounds on Retroactive Data Structures](https://arxiv.org/abs/2211.14664) | Studies conditional limits on efficient retroactivity. | STUDY before promising cheap arbitrary recomputation. Measure affected dependencies. |
| [Python retroactive](https://github.com/csvoss/retroactive) | Experimental implementations of retroactive data structures. README lists incomplete building blocks. | STUDY algorithms. Verify maintenance and license before reuse. |
| [Timely Dataflow](https://research.google/pubs/timely-dataflow-a-model/), [Rust implementation](https://github.com/frankmcsherry/timely-dataflow) | Logical timestamps can be partially ordered across computation phases. | STUDY logical time for complex evaluation. Physical observation remains separately timestamped. |
| [Differential Dataflow](https://github.com/TimelyDataflow/differential-dataflow) | Incremental computation over changes to collections and iterative queries. | DEFER runtime. Consider dependency invalidation if recomputation becomes expensive. Rust integration adds cost. |
| [Temporal Reachability Graphs](https://arxiv.org/abs/1207.7103) | Time respecting paths with traversal delays and bounded arrival windows. | STUDY when dependencies have duration. Reachability alone cannot establish source truth. |
| [Dynamic 3D Gaussians](https://dynamic3dgaussians.github.io/), [code](https://github.com/JonathonLuiten/Dynamic3DGaussians) | Fits moving 3D primitives to captured imagery for tracking and view synthesis. | DEFER for pixel MVP. Requires scene observations and GPU optimization. Study correspondence across frames. |
| [4D Gaussian Splatting](https://arxiv.org/abs/2310.08528), [code](https://github.com/hustvl/4DGaussians) | Represents dynamic scenes with time dependent Gaussian deformation. | DEFER. Rendering at an arbitrary parameter is limited by training observations and model assumptions. GPU and data costs are substantial. |
| [D-NeRF](https://arxiv.org/abs/2011.13961), [code](https://github.com/albertpumarola/D-NeRF) | Learns deformable scene representations from monocular views. | DEFER. Requires multiple observations, training and GPU resources. |
| [Space-time Neural Irradiance Fields](https://openaccess.thecvf.com/content/CVPR2021/html/Xian_Space-Time_Neural_Irradiance_Fields_for_Free-Viewpoint_Video_CVPR_2021_paper.html) | Reconstructs dynamic scenes from video using constraints including estimated depth. | STUDY limitations of correspondence and occlusion. No evidence for unknown future headlines. |
| [4D Rotor Gaussian Splatting](https://arxiv.org/abs/2402.03307) | Models dynamic scenes using spacetime primitives and accelerated rendering. | DEFER. Research method with CUDA costs. |
| [NVIDIA Earth2Studio](https://github.com/NVIDIA/earth2studio), [GraphCast paper](https://storage.googleapis.com/deepmind-media/DeepMind.com/Blog/graphcast-ai-model-for-faster-and-more-accurate-global-weather-forecasting/Learning_skillful_medium-range_global_weather_forecasting.pdf) | Domain models forecast weather using measured initial conditions and learned dynamics. | STUDY evaluation against later measurements. REJECT as a general web oracle. Models and datasets require separate license review. |
| [National Academies digital twins](https://www.nationalacademies.org/read/26894/chapter/7) | Data assimilation and uncertainty connect models to observations. | ADAPT the separation of model state and evidence. Calibrate only against independent observations. |

## Application to TMO

The existing pixel resolver selects versions by target and knowledge cutoff.
The compositor renders the selected regions. Its current carry forward
strategy yields the last observed pixels when no other version is available.
An open validity interval alone does not establish future validity.

Rodrigo should evaluate a minimal extension to the resolution manifest.
Record source time, knowledge cutoff, target, rule version, validity basis,
selected region versions and classification. Distinguish authored future
effective assets from inferred carry forward. Return UNKNOWN for unsupported
regions. Keep physical observation and later reconciliation independent.

For a scheduled banner with a verified asset and effective interval, the
resolver can select the asset at its target time if it was known by the
cutoff. An unknown future headline remains UNKNOWN or explicitly INFERRED
under a carry forward rule. This is a proposed example.

## Verification proposed

1. Select two documented assets across a validity boundary.
2. Move the knowledge cutoff before the second asset was recorded.
3. Check stable output with identical inputs and rule versions.
4. Preserve unknown areas and original artifacts.
5. Compare the later factual observation without overwriting the projection.

## Research limits

This is a review of papers, project descriptions and documented mechanisms.
No research runtime was installed or benchmarked. Repository maintenance,
release licenses and Windows deployment costs need verification before adoption.
The neural methods are research candidates for scenes with multiple views.
They require additional evidence and compute. SimPy remains HIGH RISK for
core oracle semantics because simulated time can advance without observations.

## Governance

Rodrigo's review is PENDING. The Product Owner authorizes implementation after
review. Juan owns any subsequent production changes.
