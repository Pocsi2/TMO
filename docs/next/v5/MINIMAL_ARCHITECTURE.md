# v5 minimum architecture

One local Windows process, existing PySide6, SQLite and filesystem. Reuse SQLiteEventStore, physical clock, scheduler, capture fence, Playwright, media verification and reconciliation. The UI submits a request and displays committed files. One bounded reconstruction worker resolves supported inputs. One browser worker performs authorized physical observation independently.

The reconstruction adapter returns complete verified target inputs or a blocked reason. It never uses a live current page as proof of a future state. Start with a stored, target-specific complete snapshot fixture. Unsupported URLs remain blocked for reconstruction while their authorized observation remains scheduled.

SQLite owns request identity, immutable target, events, job state, artifact references and version links. Files own original image bytes. The manifest records provenance and hashes. Existing event causality is retained; use dependency edges only for actual required inputs. No broker, new graph framework or renderer dependency.

The existing v1–3 composition cards and branches remain historical. They do not satisfy the v5 complete-image contract. Reuse tested storage and event mechanisms where compatible. Do not migrate or relabel cards as screenshots.

The input contract fixes image and worker limits. The event contract fixes admission and retry bounds. The filesystem contract defines recovery across the filesystem/SQLite commit boundary. These limits are initial engineering defaults subject to measured Phase 5 validation.
