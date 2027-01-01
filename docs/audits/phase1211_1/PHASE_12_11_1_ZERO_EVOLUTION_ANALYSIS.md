# Zero-evolution analysis

## Finding

The direct cause is explicit PRESERVE_STATE on both elements in the request-generation script. The production causal evaluator executed those rules as designed. This is expected preservation behavior and a product communication gap if presented as meaningful future evolution. It is not a renderer failure or proof of a forecast. The user supplied a URL and target, with no explicit future scene changes. The script chose the baseline on the user's behalf.

## Measured diagnostic for this request

| Measure | Result |
|---|---|
| Eligible / executed rules | 2 / 2 |
| Rules changing geometry or visibility | 0 |
| Preserved / simulated / inferred elements | 2 / 0 / 0 |
| Uncovered canvas regions | 0 |
| Semantic scene change | No |
| Normalized pixel mismatch | 0 / 5,120,000 |
| Proposed diagnostic | PRESERVATION_ONLY |

Uncovered regions describe missing raster coverage. Zero uncovered regions does not establish knowledge of future external changes. Such changes remain UNKNOWN.

## UI behavior

src/tmo/gui/v5_workspace.py initializes the model selector to PRESERVATION_MODEL. selected_temporal_model returns None for that default and the existing model validator supplies the preservation behavior downstream. Choosing the causal option requires explicit JSON. The confirmation at submit shows a scene ID and rule count, but does not summarize whether the rules only preserve, or whether they change state at T. The viewer shows execution and classifications but MATERIALIZED / PROJECTED do not distinguish preservation from evolution. This particular request bypassed the GUI entirely. No evidence supports a UI rewrite of an evolution request.

## Interpretation

A byte hash difference is caused here by different PNG representations of the same pixels. Geometry, visibility and normalized pixels establish no change. A successful EXECUTED state means rule execution occurred. It does not establish an evolved scene or future factual knowledge.
