"""Shared fixture builders for the CapsuleKit test suite."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from capsulekit.model import seal, write_manifest  # noqa: E402

PASS_CHECK = '''
import json

print(json.dumps({"result": "pass", "detail": "tiny check ran"}))
'''

FAIL_CHECK = '''
import json
import sys

print(json.dumps({"result": "fail", "detail": "tiny check failed on purpose"}))
sys.exit(1)
'''

SLOW_CHECK = """
import time

time.sleep(30)
"""

TINY_INIT = '''"""TinyCalc: a tiny calculator package used as a test fixture."""

__version__ = "0.2.0"
'''

TINY_CORE = '''"""Core arithmetic for TinyCalc."""


def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


def divide(a: float, b: float) -> float:
    """Divide a by b."""
    return a / b
'''


def tiny_manifest(check_file: str = "checks/check_ok.py") -> dict:
    return {
        "capsule_format": "1.0",
        "identity": {
            "id": "test/tinycalc",
            "name": "TinyCalc",
            "version": "0.2.0",
            "kind": "library",
            "summary": "A tiny calculator package used as a test fixture.",
            "publisher": {"name": "Second Desk Test Fixtures"},
            "license": "MIT",
            "homepage": None,
        },
        "purpose": {
            "does": ["Adds and divides numbers."],
            "does_not": ["Does not persist anything."],
        },
        "capabilities": [
            {
                "id": "arithmetic",
                "description": "Adds and divides numbers.",
                "inputs": {"a": "number", "b": "number"},
                "outputs": {"result": "number"},
            }
        ],
        "interfaces": [
            {"type": "python-api", "name": "tinycalc", "entry": "tinycalc.core", "inputs": {}, "outputs": {}}
        ],
        "data_schemas": [],
        "requirements": {"runtime": "python>=3.10", "dependencies": [], "network": "none", "os": []},
        "provenance": {
            "created_by": "CapsuleKit test fixtures",
            "created_at": "2026-11-29T00:00:00Z",
            "source": "fixture",
            "confirmation": "confirmed",
        },
        "files": [],
        "proof": {
            "checks": [
                {"id": "ok", "file": check_file, "proves": "The fixture check runs and passes.", "timeout_seconds": 30}
            ]
        },
    }


def make_tiny_capsule(root: Path, check_body: str = PASS_CHECK, manifest: dict | None = None) -> Path:
    """Write a complete, sealed tiny capsule into root and return it."""
    root.mkdir(parents=True, exist_ok=True)
    pkg = root / "src" / "tinycalc"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text(TINY_INIT, encoding="utf-8")
    (pkg / "core.py").write_text(TINY_CORE, encoding="utf-8")
    checks = root / "checks"
    checks.mkdir(exist_ok=True)
    (checks / "check_ok.py").write_text(check_body, encoding="utf-8")
    manifest = manifest if manifest is not None else tiny_manifest()
    write_manifest(root, manifest)
    seal(root, manifest)
    return root
