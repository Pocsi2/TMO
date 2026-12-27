# Phase 7 time reference

Status `BLOCKED` for live capture pending permission.

The original Time.is integration received HTTP 403 and produced no factual observations. Its reports and historical runner remain preserved. The runner now refuses execution.

The proposed replacement is [World Clock](https://www.timeanddate.com/worldclock/), which displays UTC and documents its server synchronization and display limitations in its [FAQ](https://www.timeanddate.com/worldclock/help.html). Use the displayed UTC date and time, with physical capture time recorded independently. Measure signed deviation and report extraction confidence and display resolution.

The [copyright policy](https://www.timeanddate.com/information/copyright.html) restricts extraction and permanent page storage and requires permission for copying content. The [linking policy](https://www.timeanddate.com/worldclock/linking.html) does not grant capture rights. Robots directives were retrieved, but do not grant storage permission. No permission for automated screenshot retention was supplied. The active configuration remains disabled until documented authorization or a different authorized destination is provided.

After authorization, use one physical T0 and +150/+210 second targets in a dedicated integration interface. Keep production +1 to +7 day validation unchanged. Require actual browser instrumentation, readable UTC, verified screenshots, immutable projections, reconciliation and restart recovery. Record live results separately from historical Time.is failures. Obtain independent review before a gate PASS.

## Current access decision

The published [copyright policy](https://www.timeanddate.com/information/copyright.html) restricts extraction and permanent storage without permission. Linking and robots directives do not establish capture and retention permission. Keep live execution disabled until documented permission is available. Offline planning uses a single physical anchor with offsets of 150 and 210 seconds, isolated from production validation. Historical Time.is records remain unchanged.
