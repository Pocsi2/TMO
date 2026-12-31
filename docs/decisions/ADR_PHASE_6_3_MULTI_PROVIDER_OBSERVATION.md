# ADR — Phase 6.3 multi-provider observation

Status PROPOSED, pending independent review.

## Decision

Use a common provider protocol with explicit evidence types and separate authorization checks. Reuse the existing Playwright, access resilience, forensic, SQLite and media paths. Preserve historical browser observations and immutable target coordinates. Select only a provider capable and authorized for the requested evidence type.

## Consequences

HTTP, API and discovery results cannot satisfy a browser screenshot requirement. Manual screenshots require separate provenance. Unknown or revoked authorization prevents execution. Durable capture claims and uncertain recovery require integration and testing in later movements. No external authorization is established by this decision.
