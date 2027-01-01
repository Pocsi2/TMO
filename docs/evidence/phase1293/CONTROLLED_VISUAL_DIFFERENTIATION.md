# Gate 12.9.3.3 — Controlled visual differentiation

PHASE STATUS: PASS (local controlled fixture)
IMPLEMENTATION REVIEW: APPROVED (separate AI source and artifact review)
PRODUCT OWNER AUTHORIZATION: PENDING for 12.9.3.4

Base HEAD 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Changes remain uncommitted.

## Evidence

scripts/verify_phase1293_visual.py builds a 64x64 four-color image with an asymmetric marker. It calls the production create_pixel_projection and replay_pixel_projection paths. Expected images are computed independently by direct coordinate mapping, not by the model under test.

Local artifacts: work/phase1293_visual_run3/ (ignored by Git). source.png, *.expected.png, *.actual.png, *.manifest.json, comparison.json and store/ region/version artifacts. Regenerate with an empty output directory:

    $env:PYTHONPATH='src'
    $env:QT_QPA_PLATFORM='offscreen'
    python scripts/verify_phase1293_visual.py --output work/phase1293_visual_new
    python -m unittest discover -s tests/unit -p test_phase1293_visual_fixture.py -v

## Results

- Preservation and swap before effective time: identical source pixels.
- Swap at and after effective time: exact exchanged halves.
- Reflection at effective time: exact horizontal reflection.
- All five cases: zero mismatched pixels across 4096 pixels and four quadrants; replay reproduces bytes and evidence.
- Unsupported model and missing model ID: UNAVAILABLE. An omitted optional model specification retains the legacy preservation default.
- Source file unchanged. Selected model, operations and target checked against execution evidence.
- Canonical PNG hashes normalize RGBA and resolution metadata. Preservation 2b02ac913ece92233c63df2532c51e405252c36404707ff418266c6d037b0f6d; swap bd1ecc6ac805fbcad1fd2d549a1ec1c5671a410d580e5571be31a411981a7c99; reflection 0d494b3d03173c9d0acd9625eb2197212e5721d66b07ac788deb356ae2b5b960.
- Raw source and output PNG hashes can differ due to encoding metadata despite equal pixels. Raw and canonical hashes are both recorded in comparison.json.
- Run2 and run3 comparison.json SHA-256 match FFE79AAA3E8F0FD6EB0673592DA9D64CBB7CA47B8C31E60D5DBE188B3D3BD8BD.
- New unittest 1/1 passed, including two independent temporary runs. Previous gate full regression 394/394; full suite not rerun after adding this fixture.

## Scope and review

Separate AI reviewer approved local synthetic evidence and inspected the script, outputs and tests. Final additional assertions check model provenance. No human certification, external website prediction or native GUI validation is claimed. Qt mirrored API emits a deprecation warning.

Stop before 12.9.3.4 until Product Owner authorization.
