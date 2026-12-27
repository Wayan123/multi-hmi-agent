"""Speak real MCP JSON-RPC over stdio to the server process."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
OMRON = Path("/mnt/c/Program Files (x86)/OMRON/NB-Designer/project/DemoProject_NB7W/DemoProject_NB7W.nbp")


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "hmi_agent"], cwd=ROOT,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        self.next_id = 0

    def tearDown(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)
        self.proc.stdout.close()
        self.proc.stderr.close()

    def rpc(self, method, params=None):
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            message["params"] = params
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        self.assertEqual(reply["id"], self.next_id)
        return reply

    def handshake(self):
        reply = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "test", "version": "0"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        return reply

    def test_lists_only_read_only_tools(self):
        self.assertEqual(self.handshake()["result"]["serverInfo"]["name"], "hmi-agent")
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertTrue({"hmi_check_layout", "hmi_list_backends", "hmi_read_project"}.issubset(tools))
        for tool in tools.values():
            self.assertTrue(tool["annotations"]["readOnlyHint"])

    def test_haiwell_observations_are_not_editor_authority(self):
        self.handshake()
        def inspect(**args):
            return self.rpc("tools/call", {"name": "haiwell_assess_start_page", "arguments": args})["result"]

        native = {"windows": 46, "visible": 40, "buttons": 2, "nodes": 12, "errors": 0,
                  "truncated": False, "actionsInvoked": 0, "win32": [], "msaa": ["Project", "Edit"]}
        visual = inspect(ocr=["Project", "Help"])["structuredContent"]
        self.assertEqual(visual["evidence"], "visual_only")
        self.assertEqual(visual["agreement"], [])
        self.assertEqual(inspect(native=dict(native, msaa=[]))["structuredContent"]["evidence"], "no_menu")
        partial = inspect(native=dict(native, truncated=True), ocr=["Project", "Help"])["structuredContent"]
        self.assertEqual(partial["agreement"], ["Project"])
        self.assertTrue(partial["partial"])
        self.assertFalse(partial["invocation_verified"])
        self.assertEqual(inspect(native=native)["structuredContent"]["evidence"], "native_labels")
        for bad in ({}, {"path": "PRIVATE"}, {"ocr": ["Project", "Project"]}, {"ocr": [["PRIVATE"]]},
                    {"native": dict(native, actionsInvoked=False)}, {"native": dict(native, actionsInvoked=1)},
                    {"native": dict(native, visible=47)}, {"native": dict(native, nodes=0)},
                    {"native": dict(native, pid=123)}, {"native": dict(native, msaa=["PRIVATE"])}):
            with self.subTest(bad=bad):
                result = inspect(**bad)
                self.assertTrue(result["isError"])
                self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(self.rpc("ping")["result"], {})

    def test_weintek_offline_contract_over_stdio(self):
        self.handshake()
        def call(name, arguments):
            return self.rpc("tools/call", {"name": "weintek_" + name, "arguments": arguments})["result"]

        definition = call("trainer", {})["structuredContent"]
        self.assertEqual(definition["lamps"][-1]["address"], "LB105")
        self.assertTrue(call("trainer", {"download": True})["isError"])
        self.assertTrue(call("trainer", [])["isError"])
        self.assertTrue(call("check_trace", {"samples": [0] * 54})["isError"])
        self.assertTrue(call("inspect_lamps", {"lamps": [], "path": "file.cmtp"})["isError"])
        lamps = definition["lamps"]
        lamps[2]["type"] = "Toggle Switch"
        report = call("inspect_lamps", {"lamps": lamps})["structuredContent"]
        self.assertEqual(report["incorrect_lamps"], [3])
        trace = call("check_trace", {"samples": [0] * 55})["structuredContent"]
        self.assertEqual(trace["first_mismatch"]["sample"], 1)

    @unittest.skipUnless(OMRON.exists(), "NB-Designer demo not installed")
    def test_check_layout_returns_a_verdict_for_a_real_project(self):
        self.handshake()
        reply = self.rpc("tools/call", {"name": "hmi_check_layout",
                                        "arguments": {"path": str(OMRON), "screen": "Check3", "render": False}})
        result = reply["result"]
        self.assertFalse(result["isError"])
        report = result["structuredContent"]
        self.assertEqual(report["backend"], "omron-nb")
        self.assertEqual([s["screen"] for s in report["screens"]], ["Check3"])
        self.assertIn(report["verdict"], ("pass", "fail"))

    def test_unread_screen_file_fails_unless_another_screen_is_selected(self):
        self.handshake()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "A.whe").write_text('<?xml version="1.0"?><HMI><Window Name="A"/></HMI>', encoding="utf-8")
            path = root / "p.nbp"
            path.write_text('<NBProject><HMI URL=".\\A.whe"/><HMI URL=".\\B.whe"/></NBProject>', encoding="utf-8")

            def check(**extra):
                arguments = {"path": str(path), "render": False, **extra}
                return self.rpc("tools/call", {"name": "hmi_check_layout", "arguments": arguments})["result"]["structuredContent"]

            report = check()
            self.assertEqual((report["verdict"], report["errors"][0]["items"]), ("fail", [".\\B.whe"]))
            selected = check(screen="A")
            self.assertEqual((selected["verdict"], selected["errors"]), ("pass", []))
            self.assertIn("B.whe", selected["notes"][0])

    def test_missing_file_is_a_tool_error_not_a_crash(self):
        self.handshake()
        reply = self.rpc("tools/call", {"name": "hmi_read_project",
                                        "arguments": {"path": str(ROOT / "no-such.hwExport")}})
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(self.rpc("ping")["result"], {})

    def test_unknown_method_returns_json_rpc_error(self):
        self.handshake()
        self.assertEqual(self.rpc("resources/delete")["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
