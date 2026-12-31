# Native Windows and physical timing validation

## Native Windows

The native Qt probe ran with the Windows platform plugin and an isolated
loopback fixture. The visible temporal navigator was inspected using Windows
Computer Use. It displayed the persisted projection, its hash, target, source
time, and KNOWN/INFERRED/UNKNOWN counts. The probe verified image equality and
read-only navigation without additional events.

- Command: `QT_QPA_PLATFORM=windows python -m unittest tests.integration.test_pixel_workspace_native`
- Result: 1 test OK.
- Visible probe: `TMO_NATIVE_VISIBLE=1 python -m tests.integration.pixel_workspace_probe`
  Result: PASS, exit 0.
- Evidence: `C:/Users/HP/AppData/Local/Temp/tmo-native-ui-1838bc89-9f90-4f11-8ce3-ba94297c658d`.
  Includes capture-workspace.png, temporal-projection.png, temporal-navigator.png,
  probe.json and an isolated artifact archive.

The first visible probe encountered an already-deleted Qt object during
cleanup. Cleanup was corrected and the visible probe rerun successfully.

The current source was also packaged with PyInstaller into a separate
temporary distribution. The build succeeded. Native visual inspection used
the source-based probe; packaged GUI acceptance was not separately performed.

## Physical timing

Command: `python -m tests.integration.physical_timing_probe <output.json>`
uses SystemPhysicalClock, the production scheduling and dispatch path, actual
Playwright and an isolated loopback fixture. No test clock is advanced.

- status: PASS
- clock: SystemPhysicalClock
- source: isolated loopback fixture
- capture_id: b7d7ddd5-0d98-4446-ab96-5db70d326597
- target_utc: 2026-12-31T03:29:45.821286+00:00
- window_start_utc: 2026-12-31T03:29:35.821286+00:00
- window_end_utc: 2026-12-31T03:30:15.821286+00:00
- captured_at_utc: 2026-12-31T03:29:48.402379+00:00
- deviation_seconds: 2.581093
- sha256: 4f7507e57586ccd3b639f4e8aed4dac4ad48e6dedcd11468c29a889008b1bafb
- dimensions: [1280, 800]

The one measured capture was inside the configured window. This is not an
exact-instant guarantee or an external website capture. The temporary timing
fixture was cleaned up after verification. The timing JSON was used to
record the values above.

## Review and limits

Technical evidence is local. Native accessibility acceptance, external source
behavior, repeated timing distribution and human product approval are outside
this probe. Independent review of this new evidence remains pending.

## Independent review received

Esteban (independent AI reviewer) issued APPROVED for local native Qt and one physical-clock sample. See [review](ESTEBAN_NATIVE_TEMPORAL_REVIEW.md). Packaged GUI acceptance remains NOT_RUN. Product Owner progression remains separate.
