"""Use an unrelated real PowerShell process. Never launch or inspect an editor."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


RUNNER = Path(__file__).resolve().parents[1] / 'tools/omron/Inspect-OmronNB.ps1'


@unittest.skipUnless(shutil.which('powershell.exe'), 'Requires Windows PowerShell')
class NBInspectionTests(unittest.TestCase):
    def run_probe(self, pid, ticks):
        script = str(RUNNER)
        if shutil.which('wslpath') and script.startswith('/'):
            script = subprocess.check_output(['wslpath', '-w', script], text=True).strip()
        script = script.replace("'", "''")
        cmd = ("$ticks=(Get-Process -Id $PID).StartTime.ToUniversalTime().Ticks; "
               f"& '{script}' -TargetProcessId {pid} "
               f"-ExpectedStartUtcTicks {ticks}; exit $LASTEXITCODE")
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', cmd],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.stderr, '')
        self.assertEqual(result.returncode, 3, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'blocked')
        self.assertNotIn('controls', report)
        self.assertNotIn('image', report)
        self.assertNotIn('title', report)
        return report['code']

    def test_same_process_but_stale_start_time(self):
        self.assertEqual(self.run_probe('$PID', '($ticks-1)'), 'TARGET_INSTANCE_MISMATCH')

    def test_exact_pid_and_time_cannot_select_an_unrelated_image(self):
        self.assertEqual(self.run_probe('$PID', '$ticks'), 'TARGET_IDENTITY_MISMATCH')

    def test_missing_pid_never_falls_back_to_discovery(self):
        self.assertEqual(self.run_probe('2147483647', '1'), 'TARGET_NOT_RUNNING')
