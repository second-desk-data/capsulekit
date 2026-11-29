"""CapsuleKit command line (open core).

    capsulekit inspect <capsule>            read its self description
    capsulekit verify <capsule> [--static]  prove it (exit 0/1/2)
    capsulekit seal <capsule> [--confirm]   rebind hashes and digest
    capsulekit serve                        run the MCP server (stdio)

Exit codes for verify: 0 VERIFIED, 1 FAILED, 2 INVALID, 3 usage or
IO error. Every command prints exactly one JSON object to stdout,
so the CLI is itself machine readable in one read.

The open core covers inspecting, verifying, sealing, and serving
capsules. Drafting a capsule from an existing codebase (the packer)
is part of the full CapsuleKit package; see the README for where to
get it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .inspect import inspect_capsule
from .mcp_server import serve
from .model import CapsuleError, capsule_root, load_manifest, seal
from .verify import verify_capsule

EXIT_CODES = {"VERIFIED": 0, "FAILED": 1, "INVALID": 2}


def _print(payload: dict) -> None:
    print(json.dumps(payload, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="capsulekit", description="Self describing artifact capsules: inspect, verify, seal, serve.")
    parser.add_argument("--version", action="version", version=f"capsulekit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="read a capsule's self description (executes nothing)")
    p_inspect.add_argument("capsule")

    p_verify = sub.add_parser("verify", help="verify structure, hashes, digest, and proof checks")
    p_verify.add_argument("capsule")
    p_verify.add_argument("--static", action="store_true", help="do not run the bundled checks")

    p_seal = sub.add_parser("seal", help="recompute file hashes and the manifest digest after edits")
    p_seal.add_argument("capsule")
    p_seal.add_argument("--confirm", action="store_true", help="mark provenance.confirmation as confirmed")

    sub.add_parser("serve", help="run the MCP server over stdio")

    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            _print(inspect_capsule(args.capsule))
            return 0
        if args.command == "verify":
            verdict = verify_capsule(args.capsule, mode="static" if args.static else "full")
            _print(verdict)
            return EXIT_CODES.get(verdict["verdict"], 3)
        if args.command == "seal":
            root = capsule_root(args.capsule)
            manifest = load_manifest(root)
            sealed = seal(root, manifest, confirmation="confirmed" if args.confirm else None)
            _print(
                {
                    "capsule": str(root),
                    "id": (sealed.get("identity") or {}).get("id"),
                    "files": len(sealed.get("files", [])),
                    "digest": (sealed.get("digest") or {}).get("value"),
                    "confirmation": (sealed.get("provenance") or {}).get("confirmation"),
                }
            )
            return 0
        if args.command == "serve":
            return serve()
    except CapsuleError as exc:
        _print({"error": exc.errors})
        return 3
    except (OSError, ValueError) as exc:
        _print({"error": [str(exc)]})
        return 3
    return 3


if __name__ == "__main__":
    sys.exit(main())
