"""No editor access: target the test PowerShell process, never a real project."""
import json
import shutil
import subprocess
import unittest

from test_native_probe import ROOT, windows_path


@unittest.skipUnless(shutil.which('powershell.exe'), 'Windows PowerShell required')
class PcRunnerTests(unittest.TestCase):
    def invoke(self, mode='', extra=''):
        path = windows_path(ROOT / 'tools/haiwell/New-HaiwellOfflinePC.ps1').replace("'", "''")
        command = f"& '{path}' {mode} -TargetProcessId $PID; $rc=$LASTEXITCODE; {extra} exit $rc"
        run = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                             text=True, capture_output=True, timeout=20)
        self.assertEqual(run.stderr, '')
        self.assertEqual(run.returncode, 3, run.stdout)
        return [json.loads(line) for line in run.stdout.splitlines()]

    def test_ok_requires_exact_profile_and_two_unchecked_lan_readings(self):
        _, matches = self.invoke(extra=(
            "$v=@('CP2E_Ping_Pong_Offline','PC','1920x1080','0',0,0); "
            "$cases=@('Other','IPC','1024x768','90',1,16); "
            "@(foreach ($i in -1..5) { $t=$v.Clone(); if ($i -ge 0) { $t[$i]=$cases[$i] }; "
            "[OfflinePC]::Exact($t[0],$t[1],$t[2],$t[3],$t[4],$t[5]) }) | ConvertTo-Json -Compress;"
        ))
        self.assertEqual(matches, [True, False, False, False, False, False, False])

    def test_pending_dialogs_never_establish_project_creation(self):
        _, statuses = self.invoke(extra=(
            "@('Font replacement','Add device','Font replacement - Other','Overwrite') | "
            "ForEach-Object { [OfflinePC]::Pending($_) } | ConvertTo-Json -Compress;"
        ))
        self.assertEqual(statuses, ['FONT_REPLACEMENT_PENDING', 'ADD_DEVICE_PENDING',
                                    'UNEXPECTED_DIALOG', 'UNEXPECTED_DIALOG'])

    def test_cannot_configure_non_editor(self):
        for mode in ('', '-Mode Inspect', '-Mode Configure', '-Mode Create'):
            with self.subTest(mode=mode):
                result, = self.invoke(mode)
                self.assertEqual(result['code'], 'TARGET_IDENTITY_MISMATCH')
                self.assertEqual(result['attempts'], 0)
                self.assertFalse(result['okAttempted'])
                self.assertNotIn('controls', result)
