# Corrective changelog

Commits c9ba70c, 7f93bde and 5f4ea27 implement the correction.

- v5_pipeline.py separates request, reconstruction, observation, artifact and reconciliation state; persists explicit consent, handles legacy schedules and expires unauthorized requests.
- v5_observation.py gates dispatch and worker eligibility on effective consent; permits reconciliation processing after optional reconstruction is not requested.
- v5_workspace.py provides a confirmed authorization action and optional reconstruction controls. The reconstruction action also supports a previously unrequested operation.
- Tests cover unauthorized restart, consent, legacy scheduling, expiry, optional reconstruction and GUI confirmation. The existing real Chromium integration test now exercises the worker after explicit consent and restart.

The original incident database and artifacts were inspected read-only. No external site was contacted during correction. Rebuild and use the corrected executable to access the new UI.
