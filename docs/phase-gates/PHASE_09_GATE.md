# Phase 9 — Windows desktop

## Current Phase 9 scope — Project Owner decision

The Project Owner requested removal of the four outstanding interactive checks from mandatory acceptance. Full manual keyboard traversal, Windows Narrator speech verification, actual Windows display scaling changes, and dialog focus restoration are WAIVED as acceptance requirements. Their historical execution remains NOT_RUN. No successful manual test is claimed.

Existing automated Qt keyboard, scale and Windows UI Automation evidence remains valid within its tested scope. Independent technical review and separate Project Owner closure remain required for Phase 9. Phase 11 release certification does not require the four waived checks. Historical procedures below are retained for optional future use and do not override this scope decision.


Status PASS. Independent AI technical approval and separate Project Owner closure are recorded below. Four interactive checks are waived.

## Desktop workspace

PySide6 workspace provides a dark visual system, teal accents, navigation rail, overview cards, capture request form, timeline and evidence views, diagnostics, recovery and system event views. Projection submission uses production admission and SQLite. Observation previews read stored PNG files. Displayed diagnostic payloads use an allowlist.

Install with `python -m pip install -e .[desktop]` and launch with `python scripts/run_tmo_desktop.py`. Data is stored in the user's LOCALAPPDATA/TMO directory.

## Verification

[Regression](PHASE_09_GUI_REGRESSION.json) passed 173/173 on Windows 10, Python 3.14.11 and SQLite 3.50.4. Qt offscreen smoke tests verified navigation and diagnostic redaction. Visual inspection of an offscreen render was limited by the environment's font rendering.

## Remaining work

Connect the desktop to an operational capture dispatcher and recovery controls, verify the image viewer with real stored evidence, add richer timeline and reconciliation comparison, and verify native Windows accessibility and display scaling. System monitor currently displays recorded scheduling and fence events. This design has no award certification. Independent review and owner approval are pending. Phase 10 remains gated.

## Corrective checkpoint

The reviewer returned RETURN_FOR_CORRECTION for cabfe9c. Preview now requires a completed capture reference and matching SHA-256, loads verified bytes, and clears stale images. The desktop provides explicit per-request capture opt-in, a bounded single-worker dispatcher using the existing browser provider and capture fence, and read-only recovery inspection. Comparison detail displays the original projection target and digest alongside recorded evidence.

[Corrective regression](PHASE_09_CORRECTIVE_FINAL_REGRESSION.json) passed 175/175. Tests cover corrupt and stale previews, navigation and opt-in dispatch selection. No live desktop capture was performed during these tests. Native display scaling, keyboard accessibility and visual quality still need Windows interactive verification. Recovery inspection does not automatically retry uncertain captures. Independent re-review remains pending; Phase 10 is gated.

## Expert corrective plan

The reviewer and Windows/Qt expert recommendations are incorporated into the Harness and DevGuide. Execute P0 through P3, record test evidence and request independent re-review. Phase 9 remains IN_PROGRESS.

## Expert corrective execution

Dispatcher failures, missed windows and unstarted shutdown outcomes now persist as deduplicated events and appear in Diagnostics and Recovery. Recovery offers staged evidence verification and explicit authorization for classified failed captures within their original window through the existing workflow and fence. Uncertain captures cannot be retried.

The dispatcher uses one worker and bounded polling. [Regression](PHASE_09_EXPERT_REGRESSION.json) passed 177/177. [Native Qt smoke](PHASE_09_NATIVE_SMOKE.json) ran the Windows platform at Qt scale factors 1, 1.25, 1.5 and 2, checking page navigation, focus and resizing. The native overview was visually inspected.

Qt scale-factor probes do not certify Windows display settings or screen-reader operation. Manual keyboard-only and assistive-technology verification, live desktop recovery and independent re-review remain pending. Phase 9 stays IN_PROGRESS and Phase 10 remains gated.

## Latest independent review

Reviewer /root/phase9_corrective_review returned RETURN_FOR_CORRECTION at 477d1a3. Independent regression passed 177/177. Live refresh, reconciliation failure reporting, explicit Qt accessibility metadata and native keyboard/Narrator validation remain outstanding. The Harness and DevGuide contain the corrective acceptance checklist. Phase 9 remains IN_PROGRESS.

## Accessibility corrective checkpoint

Live views refresh on event changes and retain selected event IDs. Dispatcher jobs persist unresolved reconciliation outcomes. Inputs, navigation, tables and previews have accessible names and descriptions; form controls use label buddies and tab order.

[Regression](PHASE_09_ACCESSIBILITY_REGRESSION.json) passed 178/178. [Native Qt smoke](PHASE_09_NATIVE_ACCESSIBILITY_SMOKE.json) passed at Qt scale factors 1, 1.25, 1.5 and 2 using actual Windows Qt, Tab/Backtab and Qt accessibility name inspection. The test does not establish Windows Narrator announcements, physical display settings or complete keyboard traversal. Manual Windows accessibility acceptance and independent technical re-review remain pending. Phase 9 stays IN_PROGRESS.

## Latest re-review

Independent AI reviewer /root/phase9_corrective_review returned RETURN_FOR_CORRECTION at 579ff77. Regression 178/178 PASS. Native Narrator announcements and complete keyboard and actual display-setting acceptance remain unverified. The Harness and DevGuide now define the final acceptance procedure.

## Windows UI Automation checkpoint

Recovery controls now expose accessible descriptions. [Windows UI Automation evidence](PHASE_09_WINDOWS_UIA.json) confirms the navigation, public URL, target UTC, capture opt-in and submit names are exposed through the Windows accessibility tree. The repeatable probe is `powershell -File scripts/check_tmo_windows_uia.ps1 -OutputPath <new-json-path>`.

[Full regression](PHASE_09_FINAL_REGRESSION.json) passed 178/178. Native UI Automation complements the Qt keyboard probes. Narrator speech, complete interactive keyboard traversal and actual Windows display settings remain unverified. Independent technical approval remains pending. Phase 9 stays IN_PROGRESS until the recorded acceptance criteria are met.

## Option A selected

The Project Owner requested full native acceptance. The Harness and DevGuide specify keyboard, Narrator, actual display scaling and review evidence. Current UIA and regression evidence remain valid. Interactive acceptance is NOT_RUN.

## Interactive acceptance attempt

Recorded 2026-12-28T00:16:42.341931+00:00. The desktop application launched in a Windows interactive session and the capture-request page was visually inspected. The computer-use helper returned null accessibility state. The Narrator launch returned `accessibility window-opened handler did not become ready`; no Narrator window was verified. Subsequent window screenshots were occluded by other applications.

| Check | Result |
|---|---|
| Native application launch and capture form visual inspection | PASS |
| Full interactive keyboard traversal | NOT_RUN |
| Narrator spoken announcements | NOT_RUN |
| Actual Windows display setting changes | NOT_RUN |
| Dialog focus restoration | NOT_RUN |

The launched test application was stopped. Existing Qt keyboard and Windows UI Automation evidence remains valid. Phase 9 stays IN_PROGRESS. Resume interactive acceptance in an unobstructed session with working Narrator, then obtain independent review.

## Owner sequencing exception

Project Owner explicitly deferred interactive accessibility acceptance and authorized Phase 10 work. Phase 9 remains IN_PROGRESS. Native Narrator, full keyboard and actual display checks and independent approval remain outstanding for release certification.

## Owner scope decision

The Project Owner removed the four interactive checks from mandatory Phase 9 and Phase 11 acceptance. They remain technically NOT_RUN and are WAIVED as requirements. Existing automated Qt and Windows UI Automation evidence remains available. Independent technical review of the revised scope and separate owner closure remain pending. Phase 9 is PENDING_REVIEW.

## Independent technical review

Decision APPROVED. A distinct AI technical reviewer evaluated commit 7fd46b3, the revised scope, workspace and dispatcher code, Qt Windows smoke, Windows UI Automation and regression evidence. No blocking defect was found within the revised scope. Qt smoke covers nine pages, Tab/Backtab and accessible names at scale factors 1, 1.25, 1.5 and 2. UIA confirms capture form and navigation names. Historical Phase 9 regression passed 178/178 and later Phase 10 regression passed 189/189.

The four manual checks remain WAIVED / NOT_RUN. Automated evidence does not establish Narrator speech, complete manual traversal, actual Windows display scaling or dialog focus restoration. Separate Project Owner closure is pending. Phase 9 remains PENDING_REVIEW.

## Project Owner closure

Decision APPROVED. The Project Owner replied “aproved” to the Phase 9 closure request at 2026-12-28T02:07:12.5361309Z UTC. The distinct AI technical reviewer approved the revised scope of 7fd46b3. Phase 9 is PASS under that scope. Four manual interactive checks remain WAIVED / NOT_RUN. Phase 11 release certification may proceed without those checks.
