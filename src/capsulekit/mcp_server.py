"""The CapsuleKit MCP server: capsule inspection and verification
as tools any agent can call.

This is the discovery layer of the design. An agent that finds a
capsule anywhere can call capsule_inspect to learn, in one read,
exactly what the artifact is and claims to do, and capsule_verify
to re run its proof checks and recompute its hashes before trusting
it. Transport is MCP over stdio: newline delimited JSON-RPC 2.0,
implemented with the standard library only.
"""

from __future__ import annotations

import json
import sys

from . import __version__
from .inspect import inspect_capsule
from .model import CapsuleError
from .verify import verify_capsule

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "capsule_inspect",
        "description": (
            "Read a capsule's self description in one call: identity, exact purpose "
            "statements (does and does_not), capabilities with typed inputs and outputs, "
            "interfaces, requirements, provenance (including whether a human confirmed "
            "the claims), the proof checks it bundles, and its file inventory. Executes "
            "nothing and hashes nothing. Use this to decide whether an artifact is "
            "relevant before trusting it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the capsule directory or capsule .zip file.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "capsule_verify",
        "description": (
            "Verify a capsule: validate its manifest structure, recompute its content "
            "hashes and manifest digest, and (in full mode) re run its bundled proof "
            "checks in separate processes. Returns the verdict object: VERIFIED, FAILED, "
            "or INVALID, with per file and per check detail. Use static mode when the "
            "capsule comes from an untrusted source and its checks should not execute."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the capsule directory or capsule .zip file.",
                },
                "mode": {
                    "type": "string",
                    "enum": ["full", "static"],
                    "description": "full runs the bundled proof checks; static runs none. Default full.",
                },
            },
            "required": ["path"],
        },
    },
]


def _tool_result(payload: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "isError": is_error,
    }


def call_tool(name: str, arguments: dict) -> dict:
    """Execute one tool call. Returns an MCP tool result object."""
    path = (arguments or {}).get("path")
    if not path or not isinstance(path, str):
        return _tool_result({"error": "argument 'path' (string) is required"}, is_error=True)
    try:
        if name == "capsule_inspect":
            return _tool_result(inspect_capsule(path))
        if name == "capsule_verify":
            mode = (arguments or {}).get("mode", "full")
            if mode not in ("full", "static"):
                return _tool_result({"error": "mode must be 'full' or 'static'"}, is_error=True)
            return _tool_result(verify_capsule(path, mode=mode))
    except CapsuleError as exc:
        return _tool_result({"error": "; ".join(exc.errors)}, is_error=True)
    except (OSError, ValueError) as exc:
        return _tool_result({"error": str(exc)}, is_error=True)
    return _tool_result({"error": f"unknown tool: {name}"}, is_error=True)


def handle_message(message: dict) -> dict | None:
    """One JSON-RPC message in, one response out (None for
    notifications)."""
    if not isinstance(message, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
    method = message.get("method")
    msg_id = message.get("id")
    if method is None:
        return None
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "capsulekit", "version": __version__},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params") or {}
        result = call_tool(params.get("name", ""), params.get("arguments") or {})
    else:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def serve(stdin=None, stdout=None) -> int:
    """Run the server loop over stdio until EOF."""
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
            continue
        response = handle_message(message)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
    return 0
