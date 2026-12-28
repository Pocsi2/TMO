# Artifact integrity report

The verified local test artifact is work/runtime-execution-proof-reviewed/captures/2026/12/28/fc20f14e-a184-401e-9626-989b748ae8a3/Observed.png.

- File size 10317 bytes
- Format PNG, 1280 x 800
- Readability and PNG chunk integrity PASS through inspect_png and Qt decoding
- SHA-256 3f13b23543c04085dfcb66df80dec088ee59d6adec4ccbed6ab1bc5feb3b9ed1
- Manifest is manifest.json in the same directory; observation.json records actual capture time, target and hash.
- Stored PNG hash matches both observation metadata and manifest artifact entry.

The separately rendered UI evidence is work/runtime-execution-proof-reviewed/filesystem-ui.png, 14967 bytes, 1396 x 740, SHA-256 93b47890a0e5b6f88fe096fb6984aa90dfd6df7ee08ec000271a8fcc3fdd8e83. It is an offscreen Qt view of the verified test image. Runtime-proof.json links the evidence.

No production PNG exists yet for capture 41a71614. The local test artifact cannot substitute for that future observation. Evidence files are retained locally and excluded from Git.
