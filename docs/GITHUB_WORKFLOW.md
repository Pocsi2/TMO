# GitHub Workflow — Discovery Snapshot

## Current control repository

- Repository: [Pocsi2/TMO](https://github.com/Pocsi2/TMO)
- Default branch: `main`
- Visibility observed: **private**, verified after the user confirmed the setting change.
- GitHub warned that private visibility disables Advanced Security; the user confirmed proceeding after that warning.
- Remote commit observed: `7c3e940e2dec997b19fe9ae0597aba180b5848bc`
- Connected GitHub permissions: admin/maintain/push reported by connector
- Local checkout: verified; local push succeeded using available authentication, and remote SHA was verified.

## Required workflow after Phase 0 blockers are resolved

Preserve existing history. Use `main` for approved stable work, `develop` for integration, and phase feature branches. Commit meaningful checkpoints and verify every push on the remote. Never commit secrets, credentials, personal browsing data, local databases, or temporary files. Add CI for unit and non-live integration tests; keep authorized live time-reference testing explicitly invoked.

The existing initial commit was fetched and checked out locally without rewriting it. Phase 0 was approved, merged into `develop`, and preserved on `feature/phase-00-discovery`; `main` remains unchanged. Phase 1 is being prepared on `feature/phase-01-architecture` from `develop`.
