# Resource classification correction

Root cause: the prior resolver treated all failed documents, stylesheets, images, fonts and scripts as mandatory. The scoped origin check also rejected same-origin URLs with queries.

Correction: src/tmo/infrastructure/render_dependencies.py classifies failures using viewport, DOM context, visible editorial placement, active layout stylesheets and fallback evidence. Fonts, secondary resources and identified measurement or advertising integrations are handled separately. Failed visible editorial image decoding is checked even after HTTP 200. src/tmo/application/capture.py collects the evidence; v5_reconstruction.py blocks only critical failures or evidence overflow. The origin check in v5_observation.py still rejects other origins and credentials while accepting same-origin resource queries.

Requested and effective strategy are retained in projection diagnostics. The source screenshot remains a carry-forward projection. Cross-origin restrictions are unchanged. Classification is heuristic: deferred scripts without clear evidence of essentiality can be degradable. The presence of rendered pixels does not prove equivalence to an unrestricted browser.

