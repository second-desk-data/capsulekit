"""Model behaviour: canonical digest, sealing, zip capsules."""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from capsulekit.model import (  # noqa: E402
    capsule_root,
    compute_digest,
    load_manifest,
    seal,
    write_manifest,
)
from tests.helpers import make_tiny_capsule, tiny_manifest  # noqa: E402


class TestDigest(unittest.TestCase):
    def test_digest_is_deterministic(self):
        manifest = tiny_manifest()
        self.assertEqual(compute_digest(manifest), compute_digest(json.loads(json.dumps(manifest))))

    def test_digest_ignores_the_digest_field_itself(self):
        manifest = tiny_manifest()
        before = compute_digest(manifest)
        manifest["digest"] = {"algorithm": "sha256", "value": "0" * 64}
        self.assertEqual(compute_digest(manifest), before)

    def test_digest_changes_when_a_claim_changes(self):
        manifest = tiny_manifest()
        before = compute_digest(manifest)
        manifest["purpose"]["does"] = ["Does something else entirely."]
        self.assertNotEqual(compute_digest(manifest), before)

    def test_digest_is_key_order_insensitive(self):
        manifest = tiny_manifest()
        shuffled = {k: manifest[k] for k in reversed(list(manifest))}
        self.assertEqual(compute_digest(manifest), compute_digest(shuffled))


class TestSeal(unittest.TestCase):
    def test_seal_records_every_payload_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            manifest = load_manifest(root)
            paths = {entry["path"] for entry in manifest["files"]}
            self.assertIn("src/tinycalc/core.py", paths)
            self.assertIn("checks/check_ok.py", paths)
            self.assertNotIn("capsule.json", paths)

    def test_resal_keeps_file_hashes_but_refreshes_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            before = load_manifest(root)
            seal(root, load_manifest(root))
            after = load_manifest(root)
            # sealed_at is digest covered, so the digest may change
            # on a re-seal; the file hashes must not.
            self.assertEqual(
                {e["path"]: e["sha256"] for e in before["files"]},
                {e["path"]: e["sha256"] for e in after["files"]},
            )

    def test_seal_can_flip_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cap"
            manifest = tiny_manifest()
            manifest["provenance"]["confirmation"] = "draft"
            root.mkdir(parents=True)
            (root / "src").mkdir()
            (root / "src" / "x.py").write_text("X = 1\n", encoding="utf-8")
            (root / "checks").mkdir()
            (root / "checks" / "check_ok.py").write_text("print('{}')\n", encoding="utf-8")
            write_manifest(root, manifest)
            seal(root, manifest, confirmation="confirmed")
            self.assertEqual(load_manifest(root)["provenance"]["confirmation"], "confirmed")


class TestZipCapsules(unittest.TestCase):
    def test_zip_capsule_resolves_to_extracted_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            zpath = Path(tmp) / "cap.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        zf.write(f, f.relative_to(root))
            resolved = capsule_root(zpath)
            self.assertEqual(load_manifest(resolved)["identity"]["id"], "test/tinycalc")

    def test_missing_path_raises_capsule_error(self):
        from capsulekit.model import CapsuleError

        with self.assertRaises(CapsuleError):
            capsule_root(Path("/nonexistent/capsule"))


if __name__ == "__main__":
    unittest.main()
