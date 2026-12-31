# Restart recovery report

The running TMO NEXT Windows application was restarted normally on 2026-12-28. Process 19448 responded to CloseMainWindow and exited; the same executable was launched again as process 14240. The new window title was TMO NEXT · Capture workspace and Responding was true.

Read-only queries of the actual production SQLite database before and after restart returned the same two events, job identity, authorization and immutable target. The count of V5CaptureScheduled remained one. No capture was deleted, recreated or rescheduled. The application was left running.

src/tmo/gui/v5_workspace.py main obtains the workspace lock, opens SQLite and starts recovery workers. src/tmo/application/v5_observation.py ObservationWorker.start_recovery and poll recover existing request identities from the event store. The actual process restart and database comparison establish durable persistence; execution at the future production target has not yet occurred.

Git source eb543d36d1bbd4abc8b1b9eaf740ff34c5dbdb2a. The production executable is the previously built conditional-corrected release. This task changed tests and reports only.
