# One-shot NB-Designer discovery. UIA requires the operator's exact process instance.
[CmdletBinding(DefaultParameterSetName = 'Discover')]
param(
    [Parameter(ParameterSetName = 'Inspect', Mandatory = $true)]
    [ValidateRange(1, 2147483647)] [int] $TargetProcessId,
    [Parameter(ParameterSetName = 'Inspect', Mandatory = $true)]
    [ValidateRange(1, 9223372036854775807)] [long] $ExpectedStartUtcTicks
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$report = [ordered]@{
    schema_version = 1
    status = 'blocked'
    code = $null
    capturedAtUtc = [DateTime]::UtcNow.ToString('o')
    runnerSession = [Diagnostics.Process]::GetCurrentProcess().SessionId
    actionsInvoked = 0
}
function Finish([string] $Code, [int] $ExitCode) {
    $report.code = $Code
    if ($ExitCode -eq 0) { $report.status = 'observed' }
    [pscustomobject]$report | ConvertTo-Json -Depth 5 -Compress
    exit $ExitCode
}

try {
    $expected = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'OMRON\NB-Designer\NB-Designer.exe'
    $report.installedAtExpectedPath = Test-Path -LiteralPath $expected -PathType Leaf
    $inspect = $PSCmdlet.ParameterSetName -eq 'Inspect'
    $instances = @(Get-Process -Name 'NB-Designer' -ErrorAction SilentlyContinue)
    $report.editorCount = $instances.Count
    if ($inspect) {
        $target = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
        if ($null -eq $target) { Finish 'TARGET_NOT_RUNNING' 3 }
        if ($target.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
            Finish 'TARGET_INSTANCE_MISMATCH' 3
        }
        if ($target.ProcessName -ne 'NB-Designer') { Finish 'TARGET_IDENTITY_MISMATCH' 3 }
    }
    if ($instances.Count -gt 1) { Finish 'MULTIPLE_EDITORS' 3 }
    if (-not ('NBInspection' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
public static class NBInspection {
    [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int id);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(IntPtr process, uint flags, StringBuilder path, ref int size);
    public static string Image(int id) {
        // Process.Path can be empty across integrity levels even when limited queries work.
        IntPtr process = OpenProcess(0x1000, false, id);
        if (process == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        try {
            var path = new StringBuilder(32768);
            int size = path.Capacity;
            if (!QueryFullProcessImageName(process, 0, path, ref size))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return path.ToString();
        } finally { CloseHandle(process); }
    }
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool OpenProcessToken(IntPtr h, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool GetTokenInformation(IntPtr h, int kind, IntPtr buf, int size, out int needed);
    [DllImport("advapi32.dll")] static extern IntPtr GetSidSubAuthorityCount(IntPtr sid);
    [DllImport("advapi32.dll")] static extern IntPtr GetSidSubAuthority(IntPtr sid, uint index);
    [DllImport("user32.dll")] static extern IntPtr OpenInputDesktop(uint flags, bool inherit, uint access);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern bool GetUserObjectInformation(IntPtr h, int which, StringBuilder name, int size, out int needed);
    [DllImport("user32.dll")] static extern bool CloseDesktop(IntPtr h);
    public static bool InteractiveDesktop() {
        IntPtr h = OpenInputDesktop(0, false, 1);
        if (h == IntPtr.Zero) return false;
        try {
            int needed;
            var name = new StringBuilder(256);
            return GetUserObjectInformation(h, 2, name, name.Capacity*2, out needed) && name.ToString() == "Default";
        } finally { CloseDesktop(h); }
    }
    public static int Integrity(int id) {
        IntPtr process = OpenProcess(0x1000, false, id);
        if (process == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        IntPtr token = IntPtr.Zero, buffer = IntPtr.Zero;
        try {
            if (!OpenProcessToken(process, 8, out token)) throw new Win32Exception(Marshal.GetLastWin32Error());
            int size;
            GetTokenInformation(token, 25, IntPtr.Zero, 0, out size);
            if (size <= 0) throw new Win32Exception(Marshal.GetLastWin32Error());
            buffer = Marshal.AllocHGlobal(size);
            if (!GetTokenInformation(token, 25, buffer, size, out size)) throw new Win32Exception(Marshal.GetLastWin32Error());
            IntPtr sid = Marshal.ReadIntPtr(buffer);
            byte count = Marshal.ReadByte(GetSidSubAuthorityCount(sid));
            if (count == 0) throw new InvalidOperationException();
            return Marshal.ReadInt32(GetSidSubAuthority(sid, (uint)(count-1)));
        } finally {
            if (buffer != IntPtr.Zero) Marshal.FreeHGlobal(buffer);
            if (token != IntPtr.Zero) CloseHandle(token);
            CloseHandle(process);
        }
    }
}
'@
    }
    $report.runnerIntegrityRid = [NBInspection]::Integrity($PID)
    $report.defaultDesktop = [Environment]::UserInteractive -and [NBInspection]::InteractiveDesktop()
    if ($instances.Count -eq 0) {
        if (-not $report.installedAtExpectedPath) { Finish 'INSTALLATION_NOT_FOUND' 3 }
        Finish 'TARGET_NOT_RUNNING' 3
    }
    if (-not $inspect) { $target = $instances[0] }
    if ($instances[0].Id -ne $target.Id) { Finish 'TARGET_INSTANCE_MISMATCH' 3 }
    $report.targetSession = $target.SessionId
    if ($target.SessionId -ne $report.runnerSession) { Finish 'SESSION_MISMATCH' 4 }
    try {
        $image = [NBInspection]::Image($target.Id)
    } catch {
        Finish 'TARGET_IDENTITY_UNAVAILABLE' 6
    }
    if (-not $report.installedAtExpectedPath -or -not [string]::Equals(
        $image, $expected, [StringComparison]::OrdinalIgnoreCase)) {
        Finish 'TARGET_IDENTITY_MISMATCH' 3
    }
    $report.processId = $target.Id
    $report.startUtcTicks = $target.StartTime.ToUniversalTime().Ticks.ToString()
    $report.editorIntegrityRid = [NBInspection]::Integrity($target.Id)
    if ($report.runnerIntegrityRid -ne $report.editorIntegrityRid) { Finish 'PRIVILEGE_MISMATCH' 2 }
    if ($report.runnerIntegrityRid -ne 8192) { Finish 'STANDARD_INTEGRITY_REQUIRED' 2 }
    if (-not $report.defaultDesktop) {
        Finish 'INPUT_DESKTOP_UNAVAILABLE' 4
    }
    if (-not $inspect) { Finish 'INSTANCE_IDENTIFIED' 0 }
    $target.Refresh()
    if ($target.HasExited -or $target.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Finish 'TARGET_INSTANCE_MISMATCH' 3
    }
    Add-Type -AssemblyName UIAutomationClient
    $filter = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $target.Id)
    $windows = [System.Windows.Automation.AutomationElement]::RootElement.FindAll(
        [System.Windows.Automation.TreeScope]::Children, $filter)
    if ($windows.Count -ne 1 -or $windows[0].Current.NativeWindowHandle -ne $target.MainWindowHandle.ToInt64()) {
        Finish 'UNEXPECTED_WINDOW_SET' 4
    }
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $queue = New-Object 'System.Collections.Generic.Queue[object]'
    $queue.Enqueue($windows[0])
    $controls = @{}
    $seen = 0
    $watch = [Diagnostics.Stopwatch]::StartNew()
    while ($queue.Count -gt 0) {
        if ($watch.ElapsedMilliseconds -gt 10000) { Finish 'INSPECTION_LIMIT' 5 }
        $element = $queue.Dequeue()
        $seen++
        if ($element.Current.ProcessId -ne $TargetProcessId) { continue }
        $type = $element.Current.ControlType.ProgrammaticName
        if ($type -in 'ControlType.MenuItem','ControlType.Button') {
            # Only return known menu words, never user text, paths, titles or raw IDs.
            $name = ($element.Current.Name -replace '&','' -replace '\t.*$','' -replace '\.\.\.$','').Trim()
            if ($name -in 'File','New','New Project','Open','Save','Save As','Compile','Tools','Offline test','Bit Lamp') {
                $patterns = $element.GetSupportedPatterns()
                if ($element.Current.IsEnabled -and -not $element.Current.IsOffscreen -and
                    ($patterns -contains [System.Windows.Automation.InvokePattern]::Pattern -or
                     $patterns -contains [System.Windows.Automation.ExpandCollapsePattern]::Pattern)) {
                    $key = "$type/$name"
                    $controls[$key] = 1 + [int]$controls[$key]
                }
            }
        }
        $child = $walker.GetFirstChild($element)
        while ($null -ne $child) {
            if ($seen + $queue.Count -ge 500 -or $watch.ElapsedMilliseconds -gt 10000) {
                Finish 'INSPECTION_LIMIT' 5
            }
            $queue.Enqueue($child)
            $child = $walker.GetNextSibling($child)
        }
    }
    $after = Get-Process -Name 'NB-Designer' -ErrorAction SilentlyContinue
    if (@($after).Count -ne 1 -or $after.Id -ne $TargetProcessId -or
        $after.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Finish 'TARGET_INSTANCE_MISMATCH' 3
    }
    if ($controls.Count -eq 0) { Finish 'NO_RECOGNIZED_ACTIONABLE_CONTROLS' 5 }
    $report.controls = $controls
    Finish 'CONTROL_INVENTORY_ONLY' 0
} catch {
    Finish 'INSPECTION_UNAVAILABLE' 6
}
