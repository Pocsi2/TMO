# Resource validation report

On this Windows host the real browser test measured peak process-tree RSS of 344125440 bytes and 64 Qt timer ticks during projection. Measurement sums process RSS and can count shared pages twice. Source and factual browser execution share one lock; the test checks UI responsiveness and a 2 GiB ceiling when psutil is available.

Evidence: `work/projection-resources-88e36516b2be4ebea3247f98f222a694/resource-proof.json`. This is a single local workload measurement. A dedicated 4 GB Windows device and seven days of physical operation were not tested.

Implementation commit: `408eae922444266db8e84104ce9ffbfeec931caf`. Evidence: `work/projection-evidence-a1dcdfcc8e5b43acadefc7e597deed96/proof.json`.

