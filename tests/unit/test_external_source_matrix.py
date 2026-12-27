from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from check_phase_6_3_source_matrix import MATRIX, validate_matrix


class ExternalSourceMatrixTests(unittest.TestCase):
    def test_review_is_blocked_and_valid(self):
        data = json.loads(MATRIX.read_text(encoding="utf-8"))
        self.assertTrue(validate_matrix(data))
        self.assertTrue(all(s["status"] == "BLOCKED" for s in data["sources"]))

    def test_review_cannot_grant_permission_or_claim_execution(self):
        data = json.loads(MATRIX.read_text(encoding="utf-8"))
        for field, value in (("status", "PASS"), ("authorization", "AUTHORIZATION_VERIFIED"),
                             ("retention_seconds", 60)):
            modified = deepcopy(data)
            modified["sources"][0][field] = value
            with self.assertRaises(ValueError):
                validate_matrix(modified)
        modified = deepcopy(data)
        modified["execution"] = "PASS"
        with self.assertRaises(ValueError):
            validate_matrix(modified)
