from __future__ import annotations

import unittest
from pathlib import Path
from uuid import uuid4

from tmo.application.reconciliation import ReconciliationService


ROOT = Path(__file__).resolve().parents[2]


class ReconciliationIntegrityTests(unittest.TestCase):
    def test_oversized_replaced_file_is_rejected_without_loading_it(self) -> None:
        path = ROOT / "work" / f"phase06-oversized-media-{uuid4()}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as stream:
            stream.seek(32 * 1024 * 1024)
            stream.write(b"x")
        valid, findings = ReconciliationService._integrity(str(path), 10, "a" * 64)
        self.assertFalse(valid)
        self.assertEqual(findings, ("stored screenshot exceeds the supported 32 MiB integrity-check limit",))


if __name__ == "__main__":
    unittest.main()
