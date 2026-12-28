# Corrective changelog

Source commit 8951180852621f8719803c2cd54b00843c7a3c33

- src/tmo/gui/v5_workspace.py now offers PROGRAMAR CAPTURA with a default-No confirmation showing URL, target and local retention. Guardar borrador creates no executable job. The reconstruction checkbox remains optional. The status panel distinguishes draft, awaiting authorization, scheduled, due, capturing, observed, failed and cancelled. Retry and cancellation actions are available.
- src/tmo/application/v5_pipeline.py persists the request and records a unique V5CaptureScheduled registration with a durable job reference. Registration failure records SCHEDULING_FAILED and supports explicit retry. Interrupted registration is recovered by scheduler polling while the original window remains open. Repeated GUI submissions reuse the matching authorized request.
- src/tmo/application/v5_observation.py requires both effective authorization and registered job before dispatch. Cancellation is checked before the durable capture fence is claimed. Capture progress is published to the filesystem view.
- tests/unit/test_v5_submission.py and tests/integration/test_v5_submission.py cover the corrected flow. The existing GUI test now explicitly saves a draft.

The original incident remains unchanged. No authorization was inferred from its historical request. The corrected Windows build is dist/submission-corrected/TMO-NEXT/TMO-NEXT.exe.
