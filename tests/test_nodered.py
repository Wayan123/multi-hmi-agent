"""The nodered_build_flows tool over real MCP stdio, with the real flow generator."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class NodeRedToolTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.csv = self.folder / "line 1=a.csv"
        self.csv.write_text("signal,reference,data_type,role\nMotor,Y0,BOOL,output\nLevel,D100,INT,\nSpare,Z1,BOOL,\n", encoding="utf-8")

    def call(self, arguments, *flags):
        messages = [{"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "nodered_build_flows", "arguments": arguments}}]
        run = subprocess.run([sys.executable, "-m", "hmi_agent", *flags], cwd=ROOT, input="\n".join(map(json.dumps, messages)),
                             capture_output=True, text=True, encoding="utf-8", timeout=60)
        listed, called = map(json.loads, run.stdout.splitlines())
        tool, = [t for t in listed["result"]["tools"] if t["name"] == "nodered_build_flows"]
        return tool["annotations"]["readOnlyHint"], called["result"]["isError"], called["result"]["structuredContent"]

    def test_previews_without_writing(self):
        read_only, error, report = self.call({"lists": {"delta": str(self.csv)}})
        self.assertEqual((read_only, error, report["written"]), (True, False, None))
        plc, = report["plcs"]
        self.assertEqual((plc["signals"], plc["reads"], [s["name"] for s in plc["skipped"]]), (2, 2, ["Spare"]))
        self.assertEqual(list(self.folder.iterdir()), [self.csv])

    def test_writes_one_new_file_only_in_the_chosen_folder(self):
        arguments = {"lists": {"delta": str(self.csv)}, "name": "line1"}
        read_only, error, report = self.call(arguments, "--nodered-output", str(self.folder))
        self.assertEqual((read_only, error), (False, False))
        written = self.folder.resolve() / "live-flows-line1.json"
        self.assertEqual(Path(report["written"]).resolve(), written)
        before = written.read_bytes()
        self.assertIn(b"modbus-flex-getter", before)
        _, error, report = self.call(arguments, "--nodered-output", str(self.folder))
        self.assertTrue(error)
        self.assertIn("already exists", report["error"])
        self.assertEqual(written.read_bytes(), before)

    def test_refuses_bad_arguments_and_unreadable_lists(self):
        for arguments, reason in [({}, "Choose from"), ({"lists": {"plc5": "a.csv"}}, "Choose from"),
                                  ({"lists": {"delta": str(self.csv)}, "name": "../out"}, "name may use"),
                                  ({"lists": {"delta": str(self.folder / "none.csv")}}, "ENOENT"),
                                  ({"lists": {"siemens": str(self.csv)}}, "none of the signals can be read")]:
            with self.subTest(arguments=arguments):
                _, error, report = self.call(arguments, "--nodered-output", str(self.folder))
                self.assertTrue(error)
                self.assertIn(reason, report["error"])
        self.assertEqual(list(self.folder.iterdir()), [self.csv])


if __name__ == "__main__":
    unittest.main()
