# Reconstruction input contract

resolve_inputs(request) returns ResolvedRenderInputs or BlockedReason. render(inputs) returns a complete image and provenance, or fails. Adapters are explicitly registered by source identity. No general crawler.

Resolved inputs identify URL, canonical target, source snapshot/version, validity interval or target binding, required resources and hashes, viewport, rendering parameters and provenance. Verify every mandatory input before rendering. Freeze the manifest and renderer version. Equal inputs and renderer version must produce identical pixels or an explicitly tested equivalent output.

Initial supported strategy is a complete previously stored target-bound PNG snapshot with verified source, target validity, dimensions and hash. Copy its verified pixels into a new immutable artifact with provenance. A publisher-provided version or deterministic adapter is eligible only after its complete rendering contract is independently validated. No arbitrary URL is eligible by default.

Return RECONSTRUCTION_BLOCKED with a reason for unknown future state, missing resources, mismatched hashes, invalid temporal binding or unsupported source. Do not synthesize a screenshot, use a scheduling card as an image, or relabel a present-day capture as a future representation. Schedule authorized factual observation separately.
