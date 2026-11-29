"""The MCP server: protocol shape and both tools, exercised in
process and over real stdio."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from capsulekit.mcp_server import call_tool, handle_message  # noqa: E402
from tests.helpers import make_tiny_capsule  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "src"


def rpc(method, params=None, msg_id=1):
    message = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        message["params"] = params
    return handle_message(message)


class TestProtocol(unittest.TestCase):
    def test_initialize(self):
        response = rpc("initialize")
        self.assertEqual(response["result"]["serverInfo"]["name"], "capsulekit")
        self.assertIn("protocolVersion", response["result"])

    def test_notification_gets_no_response(self):
        self.assertIsNone(handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method_is_an_error(self):
        response = rpc("bogus/method")
        self.assertEqual(response["error"]["code"], -32601)

    def test_tools_list(self):
        response = rpc("tools/list")
        names = [t["name"] for t in response["result"]["tools"]]
        self.assertEqual(names, ["capsule_inspect", "capsule_verify"])
        for tool in response["result"]["tools"]:
            self.assertIn("path", tool["inputSchema"]["properties"])


class TestTools(unittest.TestCase):
    def test_inspect_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            result = call_tool("capsule_inspect", {"path": str(root)})
            self.assertFalse(result["isError"])
            payload = json.loads(result["content"][0]["text"])
            self.assertEqual(payload["identity"]["id"], "test/tinycalc")
            self.assertEqual(payload["files"]["count"], 3)

    def test_verify_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            result = call_tool("capsule_verify", {"path": str(root)})
            payload = json.loads(result["content"][0]["text"])
            self.assertEqual(payload["verdict"], "VERIFIED")

    def test_verify_tool_static_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            result = call_tool("capsule_verify", {"path": str(root), "mode": "static"})
            payload = json.loads(result["content"][0]["text"])
            self.assertEqual(payload["checks"][0]["result"], "skipped")

    def test_missing_path_argument_is_an_error_result(self):
        result = call_tool("capsule_inspect", {})
        self.assertTrue(result["isError"])

    def test_unknown_tool_is_an_error_result(self):
        result = call_tool("capsule_explode", {"path": "/tmp"})
        self.assertTrue(result["isError"])


class TestStdioServer(unittest.TestCase):
    def test_server_over_stdio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tiny_capsule(Path(tmp) / "cap")
            lines = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "capsule_verify", "arguments": {"path": str(root), "mode": "static"}},
                },
            ]
            proc = subprocess.run(
                [sys.executable, "-m", "capsulekit", "serve"],
                input="\n".join(json.dumps(x) for x in lines) + "\n",
                capture_output=True,
                text=True,
                env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
                timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            responses = [json.loads(line) for line in proc.stdout.strip().splitlines()]
            self.assertEqual([r["id"] for r in responses], [1, 2, 3])
            verdict = json.loads(responses[2]["result"]["content"][0]["text"])
            self.assertEqual(verdict["verdict"], "VERIFIED")


if __name__ == "__main__":
    unittest.main()
