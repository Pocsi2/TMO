# Reconstruction input contract

resolve_inputs(request) returns ResolvedRenderInputs or BlockedReason. render(inputs) returns a complete image and provenance, or fails. Adapters are explicitly registered by source identity. No general crawler.

Resolved inputs identify URL, canonical target, source snapshot/version, validity interval or target binding, required resources and hashes, viewport, rendering parameters and provenance. Verify every mandatory input before rendering. Freeze the manifest and renderer version. Equal inputs and renderer version must produce identical pixels or an explicitly tested equivalent output.

Initial supported strategy is a complete previously stored target-bound PNG snapshot with verified source, target validity, dimensions and hash. Copy its verified pixels into a new immutable artifact with provenance. A publisher-provided version or deterministic adapter is eligible only after its complete rendering contract is independently validated. No arbitrary URL is eligible by default.

Return RECONSTRUCTION_BLOCKED with a reason for unknown future state, missing resources, mismatched hashes, invalid temporal binding or unsupported source. Do not synthesize a screenshot, use a scheduling card as an image, or relabel a present-day capture as a future representation. Schedule authorized factual observation separately.

## Trust and limits

The initial snapshot must be registered by a configured trusted local operator or a validated publisher adapter. Its immutable manifest binds source URL, target or validity interval, snapshot version, PNG hash, dimensions, viewport and provenance. A hash proves byte integrity, not source authenticity. Reject unregistered manifests, target mismatch and unknown authority. The source registration is explicit and auditable.

Default bounds are 32 MiB per PNG, 16 megapixels decoded, 8192 pixels per dimension and 64 MiB total input bytes. Reject oversized headers before decoding. The initial adapter handles one complete PNG, with at most two decoded image buffers. Use one reconstruction worker and a 60s processing deadline checked between bounded stages. No network access during snapshot resolution. Deadline expiry fails the attempt without publishing success. Measure peak memory before increasing these limits.
