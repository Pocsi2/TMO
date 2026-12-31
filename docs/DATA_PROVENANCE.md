# TMO Data Provenance

## Provenance chain

```text
User URL + target + timezone input
  └─ CaptureRequested / CaptureScheduled (physical UTC anchor)
      └─ ProjectionGenerated (rule/renderer versions, known evidence references)
          └─ Capture attempt (browser version, viewport, original/final URL, local capture UTC)
              └─ Screenshot bytes → atomic disk write → SHA-256 re-read verification
                  └─ Reconciliation record (references projection + verified observation)
```

## Data classes

| Data | Source | Trust / interpretation | Storage |
|---|---|---|---|
| Request URL and target | User input | Requested intent; not evidence that a page loaded | Versioned event and immutable request record |
| Projection fields | Deterministic local rules | Statement of request and known inputs; not future website knowledge | Immutable projection artifact and event |
| Screenshot | Playwright capture operation | Factual bytes from a specific attempt only when stored hash verifies | User media directory, referenced by observation artifact |
| Local capture UTC | `PhysicalClock` at screenshot completion boundary | Local physical observation timestamp | Event and observation metadata |
| Website-displayed time | Text actually rendered/read from page | External untrusted page content; may disagree with local clock | Separate optional observation field |
| SHA-256 | Hash of persisted screenshot bytes | Integrity check for exact bytes; not proof that the page content is true | Observation metadata and verification event |
| Reconciliation | Versioned deterministic comparison rules | Explained association and differences; does not authenticate page truth | New immutable record and event |
| Replay | Event Store fold to historical time | Read-only historical system state | Rebuilt/read-only view; no new factual event |

## Integrity and privacy controls

- Do not store browser session credentials/cookies or commit private browsing data.
- Logs must not include URL credentials, page form data, or full HTML by default.
- Media writes use temp + atomic rename + hash verification. A hash mismatch is `INTEGRITY_FAILURE`.
- Keep attempt failures and incomplete artifacts traceable. Never relabel cached media as a new capture.
- Database backups are recovery copies, not replacements for the immutable event source. Migration/restore procedures must be recorded and tested before destructive schema work.
