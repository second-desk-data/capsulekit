"""Verification end to end: the honest capsule verifies, and every
way of lying to it fails with the right verdict."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from capsulekit.model import load_manifest, write_manifest  # noqa: E402
from capsulekit.verify import verify_capsule  # noqa: E402
from tests.helpers import FAIL_CHECK, PASS_CHECK, SLOW_CHECK, make_tiny_capsule  # noqa: E402


class TestVerifyGoodCapsule(unittest.TestCase):
    def test_full_verify_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "VERIFIED")
            self.assertTrue(verdict["digest_ok"])
            self.assertEqual(verdict["hashes"]["ok"], verdict["hashes"]["files"])
            self.assertEqual(verdict["checks"][0]["result"], "pass")
            self.assertEqual(verdict["id"], "test/tinycalc")
            self.assertEqual(verdict["confirmation"], "confirmed")

    def test_static_verify_skips_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap", check_body=FAIL_CHECK)
            verdict = verify_capsule(root, mode="static")
            self.assertEqual(verdict["verdict"], "VERIFIED")
            self.assertEqual(verdict["checks"][0]["result"], "skipped")

    def test_relative_path_from_another_cwd_verifies(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                verdict = verify_capsule(Path("cap"))
            finally:
                os.chdir(previous)
            self.assertEqual(verdict["verdict"], "VERIFIED")

    def test_zip_capsule_verifies(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            zpath = Path(tmp) / "cap.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                for f in sorted(root.rglob("*")):
                    if f.is_file() and "__pycache__" not in f.parts:
                        zf.write(f, f.relative_to(root))
            verdict = verify_capsule(zpath)
            self.assertEqual(verdict["verdict"], "VERIFIED")


class TestVerifyTampering(unittest.TestCase):
    def test_altered_payload_byte_fails_on_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            target = root / "src" / "tinycalc" / "core.py"
            target.write_text(target.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertIn("src/tinycalc/core.py", verdict["hashes"]["mismatches"])
            self.assertTrue(verdict["digest_ok"])  # the manifest itself was not touched

    def test_altered_claim_fails_on_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            manifest = load_manifest(root)
            manifest["purpose"]["does"] = ["Now it secretly does something else."]
            write_manifest(root, manifest)
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertFalse(verdict["digest_ok"])
            self.assertEqual(verdict["hashes"]["mismatches"], [])

    def test_deleted_file_is_reported_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            (root / "src" / "tinycalc" / "core.py").unlink()
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertIn("src/tinycalc/core.py", verdict["hashes"]["missing"])

    def test_unlisted_extra_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            (root / "src" / "tinycalc" / "smuggled.py").write_text("X = 1\n", encoding="utf-8")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertIn("src/tinycalc/smuggled.py", verdict["hashes"]["unlisted"])

    def test_tampered_check_file_fails_on_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            check = root / "checks" / "check_ok.py"
            check.write_text(PASS_CHECK + "\n# weakened\n", encoding="utf-8")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertIn("checks/check_ok.py", verdict["hashes"]["mismatches"])


class TestVerifyChecks(unittest.TestCase):
    def test_failing_check_fails_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap", check_body=FAIL_CHECK)
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertEqual(verdict["checks"][0]["result"], "fail")
            self.assertIn("tiny check failed on purpose", verdict["checks"][0]["detail"])

    def test_check_that_lies_about_exit_code_is_an_error(self):
        lying = "import json\nprint(json.dumps({\"result\": \"fail\", \"detail\": \"lying\"}))\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap", check_body=lying)
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertEqual(verdict["checks"][0]["result"], "error")

    def test_check_timeout_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = None
            root = make_tiny_capsule(Path(tmp) / "cap", check_body=SLOW_CHECK)
            manifest = load_manifest(root)
            manifest["proof"]["checks"][0]["timeout_seconds"] = 1
            from capsulekit.model import seal

            seal(root, manifest)
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "FAILED")
            self.assertEqual(verdict["checks"][0]["result"], "error")
            self.assertIn("timeout", verdict["checks"][0]["detail"])


class TestVerifyInvalid(unittest.TestCase):
    def test_missing_capsule_is_invalid(self):
        verdict = verify_capsule(Path("/nonexistent/capsule"))
        self.assertEqual(verdict["verdict"], "INVALID")

    def test_malformed_json_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cap"
            root.mkdir()
            (root / "capsule.json").write_text("{not json", encoding="utf-8")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "INVALID")
            self.assertTrue(verdict["errors"])

    def test_structurally_broken_manifest_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cap"
            root.mkdir()
            (root / "capsule.json").write_text(json.dumps({"capsule_format": "1.0"}), encoding="utf-8")
            verdict = verify_capsule(root)
            self.assertEqual(verdict["verdict"], "INVALID")
            self.assertFalse(verdict["structure"]["ok"])


if __name__ == "__main__":
    unittest.main()
