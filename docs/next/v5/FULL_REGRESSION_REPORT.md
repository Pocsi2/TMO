# v5 full regression

Final regression evidence is recorded in [PHASE_5_REGRESSION.json](PHASE_5_REGRESSION.json). The command runs the complete unittest discovery suite, including real local Chromium integration, process interruption, temporal horizon and existing legacy regressions.

No external network is required. Tests use isolated temporary workspaces and controlled local HTTP fixtures. The legacy runner's run_id retains its original name.
