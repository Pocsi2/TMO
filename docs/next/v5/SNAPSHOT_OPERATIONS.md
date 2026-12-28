# v5 snapshot reconstruction

The initial renderer copies a complete, verified, target-bound PNG. It does not fetch a URL or infer future content. Without a matching registered snapshot the request is BLOCKED; its observation remains scheduled.

The workspace defaults to `%LOCALAPPDATA%\TMO`. Set `TMO_WORKSPACE` to use another local directory. Protect this directory and its SQLite database with the operating system's account permissions. The local operator allowlist is an administrative trust decision, not proof that a publisher supplied the image.

Create `trusted_operators.json` in the workspace with a JSON array of approved operator identifiers, for example `["local-operator"]`. An approved operator registers a complete PNG with its independently checked SHA-256, exact URL and aware target timestamp, viewport, source version and provenance.

```powershell
python scripts/register_v5_snapshot.py --url https://example.org/page --target "2030-01-02T12:00:00+00:00" --png C:\media\snapshot.png --sha256 <verified-sha256> --version source-v1 --operator local-operator --provenance "Publisher archive reference" --viewport 1280 720
python scripts/run_tmo_desktop.py
```

The example target must fall within the request's seven-day horizon when submitting. Replace all example values with verified source data. Select a blocked capture folder and use Revalidate blocked capture after registration. Each revalidation creates a new job generation. Duplicate source registrations are rejected. Image dimensions may differ from viewport dimensions for full-page screenshots.

Published PNGs and reconstruction manifests are immutable. On restart, matching published pairs are verified and committed, unbound staging is quarantined, and conflicting evidence is retained with a failed job. Browser observation and reconciliation are Phase 4 work.
