"""Run the actual PowerShell probe against this test's non-Haiwell process.

Requires Windows PowerShell (Windows or WSL interoperability). No elevation,
editor interaction, mocks, or vendor installation is needed for these refusals.
"""

import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools" / "haiwell" / "Inspect-HaiwellEditor.ps1"


def windows_path(path):
    if shutil.which("wslpath") and path.as_posix().startswith("/"):
        result = subprocess.run(
            ["wslpath", "-w", str(path)],
            check=True, capture_output=True, text=True,
        )
        return result.stdout.strip()
    return str(path)


@unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell not available (Linux CI)")
class NativeProbeRefusalTests(unittest.TestCase):
    def run_probe_against_self(self, ticks):
        powershell = shutil.which("powershell.exe")
        self.assertIsNotNone(powershell, "Windows PowerShell is required")
        script = windows_path(RUNNER).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; "
            "$ownTicks=(Get-Process -Id $PID).StartTime.ToUniversalTime().Ticks; "
            f"& '{script}' -TargetProcessId $PID "
            f"-ExpectedStartUtcTicks {ticks}; exit $LASTEXITCODE"
        )
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.stderr, "", result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_refuses_other_application_without_exposing_controls(self):
        # Removing the exact-image guard would let a privileged probe inspect
        # an unrelated application instead of the approved Haiwell editor.
        status, report = self.run_probe_against_self("$ownTicks")
        self.assertEqual(status, 3)
        self.assertEqual(report["code"], "TARGET_IDENTITY_MISMATCH")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["actionsInvoked"], 0)
        self.assertNotIn("controls", report)

    def test_refuses_reused_process_id_before_inspection(self):
        # A PID can point to a new process after the owned editor exits.
        status, report = self.run_probe_against_self("($ownTicks-1)")
        self.assertEqual(status, 3)
        self.assertEqual(report["code"], "TARGET_INSTANCE_MISMATCH")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["actionsInvoked"], 0)
        self.assertNotIn("controls", report)


if __name__ == "__main__":
    unittest.main()
