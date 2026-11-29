"""Schema validation: a valid manifest passes, and each broken
field produces a precise, located error."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from capsulekit.model import seal, write_manifest  # noqa: E402
from capsulekit.schema import validate_manifest  # noqa: E402
from tests.helpers import make_tiny_capsule, tiny_manifest  # noqa: E402

import tempfile  # noqa: E402


def sealed_manifest() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tiny_capsule(Path(tmp) / "cap")
        from capsulekit.model import load_manifest

        return load_manifest(root)


class TestValidManifest(unittest.TestCase):
    def test_tiny_capsule_manifest_is_valid(self):
        self.assertEqual(validate_manifest(sealed_manifest()), [])

    def test_draft_confirmation_is_structurally_valid(self):
        manifest = sealed_manifest()
        manifest["provenance"]["confirmation"] = "draft"
        self.assertEqual(validate_manifest(manifest), [])


class TestBrokenManifests(unittest.TestCase):
    def setUp(self):
        self.manifest = sealed_manifest()

    def errors_after(self, mutate) -> list[str]:
        broken = copy.deepcopy(self.manifest)
        mutate(broken)
        return validate_manifest(broken)

    def test_wrong_format_version(self):
        errors = self.errors_after(lambda m: m.update({"capsule_format": "9.9"}))
        self.assertTrue(any(e.startswith("capsule_format") for e in errors))

    def test_bad_identity_id(self):
        errors = self.errors_after(lambda m: m["identity"].update({"id": "Not A Slug!"}))
        self.assertTrue(any("identity.id" in e for e in errors))

    def test_bad_semver(self):
        errors = self.errors_after(lambda m: m["identity"].update({"version": "1.0"}))
        self.assertTrue(any("identity.version" in e for e in errors))

    def test_bad_kind(self):
        errors = self.errors_after(lambda m: m["identity"].update({"kind": "gadget"}))
        self.assertTrue(any("identity.kind" in e for e in errors))

    def test_empty_does(self):
        errors = self.errors_after(lambda m: m["purpose"].update({"does": []}))
        self.assertTrue(any("purpose.does" in e for e in errors))

    def test_unknown_primitive_type(self):
        def mutate(m):
            m["capabilities"][0]["inputs"] = {"a": "blob"}

        errors = self.errors_after(mutate)
        self.assertTrue(any("unknown type" in e for e in errors))

    def test_duplicate_capability_id(self):
        def mutate(m):
            m["capabilities"].append(copy.deepcopy(m["capabilities"][0]))

        errors = self.errors_after(mutate)
        self.assertTrue(any("duplicate capability id" in e for e in errors))

    def test_check_file_outside_checks_dir(self):
        errors = self.errors_after(lambda m: m["proof"]["checks"][0].update({"file": "src/evil.py"}))
        self.assertTrue(any("must live under checks/" in e for e in errors))

    def test_check_file_not_listed(self):
        errors = self.errors_after(lambda m: m["proof"]["checks"][0].update({"file": "checks/nope.py"}))
        self.assertTrue(any("not listed in files" in e for e in errors))

    def test_bad_file_hash_shape(self):
        errors = self.errors_after(lambda m: m["files"][0].update({"sha256": "xyz"}))
        self.assertTrue(any("sha256" in e for e in errors))

    def test_path_traversal_in_files(self):
        errors = self.errors_after(lambda m: m["files"][0].update({"path": "../escape.py"}))
        self.assertTrue(any("without '..'" in e for e in errors))

    def test_missing_digest(self):
        errors = self.errors_after(lambda m: m.pop("digest"))
        self.assertTrue(any("not sealed" in e for e in errors))

    def test_bad_confirmation_value(self):
        errors = self.errors_after(lambda m: m["provenance"].update({"confirmation": "maybe"}))
        self.assertTrue(any("provenance.confirmation" in e for e in errors))

    def test_timeout_out_of_range(self):
        errors = self.errors_after(lambda m: m["proof"]["checks"][0].update({"timeout_seconds": 99999}))
        self.assertTrue(any("timeout_seconds" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
