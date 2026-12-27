# HTTP access resilience

The infrastructure access_resilience package classifies HTTP and transport failures and supplies retry and circuit policies. The capture workflow persists classified failures and recovery authorization references in the event store. Projection generation remains independent of network access.

HTTP 403 has an unknown cause unless further evidence establishes one. The workflow suspends access for the endpoint and requires a non-secret operator authorization reference before another attempt. Authorization permits a normal attempt within the original window and grants no rights over the remote server. No bypass or credential storage is implemented.

Host admission is serialized in a SQLite write transaction. A reservation expires at the original window end after a crash; normal completion releases it. Per-origin minimum intervals can be configured on the workflow. Successful captures reset the failure count. Unclassified failures are never automatically retried.

Authorized session providers supply in-memory Playwright storage state for an exact HTTPS origin. Authorized API providers are explicitly configured and return data separately from factual screenshots. Recovery events retain non-secret authorization references. Provider implementations must retrieve credentials securely and enforce their own endpoint and redirect restrictions. No credentials are stored by TMO. Provider tests use local substitutes; no external authorization was supplied or verified.

Recovery outside the original window requires a new explicitly authorized request. Live external access remains separately unverified after the recorded 403 responses.
