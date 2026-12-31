# Reconstruction feasibility

A URL and future timestamp alone cannot determine a mutable page's future content. Exact reconstruction is eligible only for a complete, verifiable target representation with a documented temporal validity contract.

| Source class | Eligibility |
|---|---|
| Stored complete target snapshot | Eligible when source identity, target validity, image hash and dimensions are verified. Label as stored reconstruction with provenance. |
| Publisher-provided version or scheduled representation | Eligible only when the publisher identifies the target version and all rendering inputs are available and verified. |
| Deterministic source adapter | Eligible only for an explicitly supported source with complete versioned inputs, fixed viewport, fonts, resources and rendering parameters. |
| Arbitrary live news homepage | RECONSTRUCTION_BLOCKED when target state is unknown. A current screenshot cannot establish future content. |
| Missing resources or unverifiable validity | RECONSTRUCTION_BLOCKED with a reason and no successful image artifact. |

Resolver returns complete inputs or a blocked reason. A successful renderer must validate dimensions, PNG integrity and SHA-256, publish atomically, and persist provenance. Future physical observation is independently scheduled even when reconstruction is blocked, subject to authorization. Observed and reconstructed images retain distinct timestamps and provenance.
