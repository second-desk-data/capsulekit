"""The CLI (open core): one JSON object per command, honest exit codes.

The pack round trip test from the full suite is not included: the
packer ships in the full CapsuleKit package, not the open core.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tests.helpers import make_tiny_capsule  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "src"


def run_cli(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "capsulekit", *argv],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
        timeout=120,
    )


class TestCli(unittest.TestCase):
    def test_verify_exit_0_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            proc = run_cli("verify", str(root))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["verdict"], "VERIFIED")

    def test_verify_tampered_exit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            target = root / "src" / "tinycalc" / "core.py"
            target.write_text(target.read_text(encoding="utf-8") + "\nX = 2\n", encoding="utf-8")
            proc = run_cli("verify", str(root))
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(json.loads(proc.stdout)["verdict"], "FAILED")

    def test_verify_missing_exit_2(self):
        proc = run_cli("verify", "/nonexistent/capsule")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["verdict"], "INVALID")

    def test_inspect(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            proc = run_cli("inspect", str(root))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["identity"]["name"], "TinyCalc")
            self.assertEqual(payload["proof"][0]["id"], "ok")



if __name__ == "__main__":
    unittest.main()
