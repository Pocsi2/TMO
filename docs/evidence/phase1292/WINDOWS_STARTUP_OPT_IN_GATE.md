# Windows opt-in observation startup — preparation gate

## Status

Implementation: PASS. Independent AI source review: APPROVED.
Actual logon registration and reboot acceptance: BLOCKED pending explicit
Product Owner consent and a suitable Windows reboot test. No scheduled task
was installed, removed or changed and Windows was not restarted.

## Scope and behavior

Source e12a3ff adds a plan-first CLI and the per-user Task Scheduler XML
builder. The task uses the current user, InteractiveToken, LeastPrivilege,
the packaged TMO-NEXT.exe supervisor mode, a workspace-specific name,
IgnoreNew, and three bounded restarts one minute apart. Install and remove
require explicit --confirm-owner-consent. The installer checks the current
SID and existing task configuration. It never requests a forced create.
Removal checks configuration before deletion; schtasks has no atomic
compare-and-delete, so concurrent external task edits remain a risk.
No administrator credentials or password are requested.

The plan does not assert installation. Export normalization may differ
between Windows versions; ownership checks fail closed if unrecognized.
Actual install/query/remove round-trip remains unverified.

## Evidence

Tests commit 4a9718f. Windows Python 3.14:
PYTHONPATH=src;tests, QT_QPA_PLATFORM=offscreen
python -m unittest unit.test_observation_startup
7 passed in 0.058 seconds.

PYTHONPATH=src, QT_QPA_PLATFORM=offscreen:
python -m unittest discover -s tests
384 passed in 446.093 seconds.

The generated version 1.3 XML was accepted by Windows Task Scheduler COM
RegisterTask with TASK_VALIDATE_ONLY (flag 1). A subsequent GetTask for
the random validation name confirmed no task was registered. This checks
XML validity only, not permission to install or actual logon execution.

Esteban initially rejected insufficient ownership validation and the XML
version. Both were corrected and the scoped code was independently reviewed
and APPROVED. The reviewer did not execute real task registration.

## Usage

Run the script without action flags to print a plan. Supply an absolute
path to the installed TMO-NEXT.exe and an absolute workspace path.
--install --confirm-owner-consent installs only after owner approval.
--remove --confirm-owner-consent removes only a matching task.
Use the permanent packaged executable, never a temporary build path.

## Next permitted action

Obtain explicit owner authorization for installation of the per-user logon
task. Verify actual registration and exported configuration, then arrange a
separately authorized Windows logon/reboot test. Preserve original capture
records and mark missed windows expired. The live El Universal process and
capture were not changed.
