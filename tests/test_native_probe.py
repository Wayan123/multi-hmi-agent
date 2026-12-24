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
    def run_probe_against_self(self, ticks, mode=""):
        powershell = shutil.which("powershell.exe")
        self.assertIsNotNone(powershell, "Windows PowerShell is required")
        script = windows_path(RUNNER).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; "
            "$ownTicks=(Get-Process -Id $PID).StartTime.ToUniversalTime().Ticks; "
            f"& '{script}' {mode} -TargetProcessId $PID "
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

    def test_start_page_mode_keeps_identity_checks(self):
        for ticks, reason in (("$ownTicks", "TARGET_IDENTITY_MISMATCH"),
                              ("($ownTicks-1)", "TARGET_INSTANCE_MISMATCH")):
            with self.subTest(ticks=ticks):
                status, report = self.run_probe_against_self(ticks, "-StartPage")
                self.assertEqual(status, 3)
                self.assertEqual(report["code"], reason)
                self.assertNotIn("native", report)

    def test_attended_menu_rejects_wrong_target_before_input(self):
        script = windows_path(RUNNER.with_name("Test-HaiwellProjectMenu.ps1")).replace("'", "''")
        for mode in ("Preview", "OpenMenu", "OpenDialog"):
            with self.subTest(mode=mode):
                command = (f"& '{script}' -Mode {mode} -TargetProcessId $PID; "
                           "$rc=$LASTEXITCODE; exit $rc")
                run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                     capture_output=True, text=True, timeout=20)
                self.assertEqual(run.returncode, 3, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual(result["code"], "TARGET_IDENTITY_MISMATCH")
                self.assertEqual(result["attempts"], 0)
                self.assertNotIn("controls", result)

    def test_loaded_probe_cannot_be_reused_for_a_new_run(self):
        script = windows_path(RUNNER.with_name("Test-HaiwellProjectMenu.ps1")).replace("'", "''")
        command = (f"$null=& '{script}' -TargetProcessId $PID; "
                   f"& '{script}' -TargetProcessId $PID -Mode OpenDialog; exit $LASTEXITCODE")
        run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                             capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 6, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["code"], "FRESH_SHELL_REQUIRED")
        self.assertEqual(result["attempts"], 0)

    def test_menu_identity_excludes_near_matches_and_disabled_items(self):
        script = windows_path(RUNNER.with_name("Test-HaiwellProjectMenu.ps1")).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; "
            f"$null=& '{script}' -TargetProcessId $PID; "
            "@([HaiwellMenu]::Label('New project(W)',12,0),"
            "[HaiwellMenu]::Label('New project(W)',12,1),"
            "[HaiwellMenu]::Label('New project(W)',12,65536),"
            "[HaiwellMenu]::Label('New project(W)',42,0),"
            "[HaiwellMenu]::Label('New project(W) copy',12,0),"
            "[HaiwellMenu]::Label('&Project(P)',12,0),"
            "[HaiwellMenu]::Label('Project properties(P)',12,0)) | ConvertTo-Json -Compress; exit 0"
        )
        run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                             capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), ["New project", "", "", "", "", "Project", ""])

    def test_submenu_needs_one_actionable_match_and_sibling_context(self):
        script = windows_path(RUNNER.with_name("Test-HaiwellProjectMenu.ps1")).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; "
            f"$null=& '{script}' -TargetProcessId $PID; "
            "$s=[HaiwellMenu+Selector]::new(); $s.role=12; $s.parentRole=11; $s.matches=1; "
            "$s.peers.Add('New project'); $s.defaultAction=$true; "
            "@([HaiwellMenu]::Unique($s,$true); $s.peers.Add('Open project'); "
            "[HaiwellMenu]::Unique($s,$true); $s.matches=2; [HaiwellMenu]::Unique($s,$true); "
            "$s.matches=1; $s.defaultAction=$false; [HaiwellMenu]::Unique($s,$true); "
            "$s.defaultAction=$true; $s.parentRole=42; [HaiwellMenu]::Unique($s,$true); "
            "$s.parentRole=10; [HaiwellMenu]::Unique($s,$true); $s.peers.Add('Quit'); "
            "[HaiwellMenu]::Unique($s,$true); $s.parentRole=12; [HaiwellMenu]::Unique($s,$true); "
            "$s.peers.Reverse(); [HaiwellMenu]::Unique($s,$true)) "
            "| ConvertTo-Json -Compress; exit 0"
        )
        run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                             capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), [False, True, False, False, False, False, True, True, False])

    def test_ocr_rejects_a_full_window_before_recognition(self):
        script = windows_path(RUNNER.with_name("Read-HaiwellMenu.ps1")).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing; "
            "$png=Join-Path $env:TEMP ([guid]::NewGuid().ToString()+'.png'); "
            "$bmp=New-Object Drawing.Bitmap(1024,480); "
            "try { $bmp.Save($png,[Drawing.Imaging.ImageFormat]::Png); "
            f"& '{script}' -MenuPng $png; $rc=$LASTEXITCODE "
            "} finally { $bmp.Dispose(); Remove-Item -LiteralPath $png }; exit $rc"
        )
        run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                             capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 6, run.stderr)
        self.assertEqual(json.loads(run.stdout)["code"], "INVALID_MENU_STRIP")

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
