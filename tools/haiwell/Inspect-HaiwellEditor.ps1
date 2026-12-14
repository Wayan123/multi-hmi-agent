# One-shot, read-only inspection. No self-elevation, writes, IPC, or UI actions.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 2147483647)]
    [int] $TargetProcessId,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 9223372036854775807)]
    [long] $ExpectedStartUtcTicks
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Stop-Probe([string] $Code, [int] $ExitCode) {
    [pscustomobject]@{
        schema_version = 1
        status = 'blocked'
        code = $Code
        actionsInvoked = 0
    } | ConvertTo-Json -Compress
    exit $ExitCode
}

try {
    $process = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
    if ($null -eq $process) { Stop-Probe 'TARGET_NOT_RUNNING' 3 }
    if ($process.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Stop-Probe 'TARGET_INSTANCE_MISMATCH' 3
    }

    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;

public static class HaiwellReadOnlyProbe {
    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    private static extern bool QueryFullProcessImageName(
        IntPtr process, uint flags, StringBuilder name, ref uint size);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);
    [DllImport("advapi32.dll", SetLastError=true)]
    private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError=true)]
    private static extern bool GetTokenInformation(
        IntPtr token, int kind, IntPtr data, uint size, out uint needed);
    [DllImport("advapi32.dll")]
    private static extern IntPtr GetSidSubAuthorityCount(IntPtr sid);
    [DllImport("advapi32.dll")]
    private static extern IntPtr GetSidSubAuthority(IntPtr sid, uint index);
    [DllImport("user32.dll", SetLastError=true)]
    private static extern IntPtr OpenInputDesktop(uint flags, bool inherit, uint access);
    [DllImport("user32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    private static extern bool GetUserObjectInformation(
        IntPtr handle, int kind, StringBuilder data, int size, out int needed);
    [DllImport("user32.dll")]
    private static extern bool CloseDesktop(IntPtr handle);

    public static string Image(int pid) {
        IntPtr handle = OpenProcess(0x1000, false, pid);
        if (handle == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        try {
            StringBuilder value = new StringBuilder(32768);
            uint size = (uint)value.Capacity;
            if (!QueryFullProcessImageName(handle, 0, value, ref size))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return value.ToString();
        } finally { CloseHandle(handle); }
    }

    public static int Integrity(int pid) {
        IntPtr handle = OpenProcess(0x1000, false, pid);
        if (handle == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        IntPtr token = IntPtr.Zero;
        IntPtr buffer = IntPtr.Zero;
        try {
            if (!OpenProcessToken(handle, 8, out token))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            uint needed;
            GetTokenInformation(token, 25, IntPtr.Zero, 0, out needed);
            if (needed == 0) throw new Win32Exception(Marshal.GetLastWin32Error());
            buffer = Marshal.AllocHGlobal((int)needed);
            if (!GetTokenInformation(token, 25, buffer, needed, out needed))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            IntPtr sid = Marshal.ReadIntPtr(buffer);
            byte count = Marshal.ReadByte(GetSidSubAuthorityCount(sid));
            if (count == 0) throw new InvalidOperationException("Invalid integrity SID");
            return Marshal.ReadInt32(GetSidSubAuthority(sid, (uint)(count - 1)));
        } finally {
            if (buffer != IntPtr.Zero) Marshal.FreeHGlobal(buffer);
            if (token != IntPtr.Zero) CloseHandle(token);
            CloseHandle(handle);
        }
    }

    public static string InputDesktop() {
        IntPtr desktop = OpenInputDesktop(0, false, 256);
        if (desktop == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        try {
            StringBuilder name = new StringBuilder(256);
            int needed;
            if (!GetUserObjectInformation(desktop, 2, name, name.Capacity * 2, out needed))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return name.ToString();
        } finally { CloseDesktop(desktop); }
    }
}
'@

    $expectedImage = [IO.Path]::GetFullPath(
        (Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Haiwell\HaiwellScada3\Scada.Develop.exe')
    )
    $image = [HaiwellReadOnlyProbe]::Image($TargetProcessId)
    if (-not [string]::Equals($image, $expectedImage, [StringComparison]::OrdinalIgnoreCase)) {
        Stop-Probe 'TARGET_IDENTITY_MISMATCH' 3
    }

    $runnerIntegrity = [HaiwellReadOnlyProbe]::Integrity($PID)
    $targetIntegrity = [HaiwellReadOnlyProbe]::Integrity($TargetProcessId)
    if ($runnerIntegrity -ne $targetIntegrity) { Stop-Probe 'PRIVILEGE_MISMATCH' 2 }
    if ([HaiwellReadOnlyProbe]::InputDesktop() -ne 'Default') {
        Stop-Probe 'INPUT_DESKTOP_UNAVAILABLE' 4
    }

    Add-Type -AssemblyName UIAutomationClient
    $condition = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $TargetProcessId
    )
    $windows = [System.Windows.Automation.AutomationElement]::RootElement.FindAll(
        [System.Windows.Automation.TreeScope]::Children, $condition
    )
    if ($windows.Count -eq 0) { Stop-Probe 'EDITOR_WINDOW_UNAVAILABLE' 4 }

    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $queue = New-Object 'System.Collections.Generic.Queue[object]'
    foreach ($window in $windows) {
        $queue.Enqueue([pscustomobject]@{ Element = $window; Depth = 0; Parent = $null })
    }
    $rows = New-Object 'System.Collections.Generic.List[object]'
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $maxDepth = 6
    $maxControls = 500
    $maxTraversalMs = 15000
    $truncated = $false
    $actionableCount = 0

    while ($queue.Count -gt 0) {
        if ($rows.Count -ge $maxControls -or $clock.ElapsedMilliseconds -ge $maxTraversalMs) {
            $truncated = $true
            break
        }
        $item = $queue.Dequeue()
        $element = $item.Element
        if ($element.Current.ProcessId -ne $TargetProcessId) { continue }
        $type = $element.Current.ControlType.ProgrammaticName
        $patterns = @($element.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName })
        $name = $null
        # Do not collect text-entry values, document contents, or arbitrary text.
        if ($type -match '^ControlType\.(Window|MenuBar|MenuItem|Button|TabItem|ToolBar|TreeItem|CheckBox|RadioButton)$') {
            $name = $element.Current.Name
        }
        if ($type -match '^ControlType\.(MenuItem|Button|TabItem|CheckBox|RadioButton)$' -and $patterns.Count -gt 0) {
            $actionableCount++
        }
        $index = $rows.Count
        $rows.Add([pscustomobject]@{
            index = $index
            parent = $item.Parent
            depth = $item.Depth
            type = $type
            name = $name
            automationId = $element.Current.AutomationId
            className = $element.Current.ClassName
            enabled = $element.Current.IsEnabled
            offscreen = $element.Current.IsOffscreen
            patterns = $patterns
        })
        $child = $walker.GetFirstChild($element)
        if ($item.Depth -ge $maxDepth) {
            if ($null -ne $child) { $truncated = $true }
            continue
        }
        while ($null -ne $child) {
            if ($queue.Count + $rows.Count -ge $maxControls -or $clock.ElapsedMilliseconds -ge $maxTraversalMs) {
                $truncated = $true
                break
            }
            $queue.Enqueue([pscustomobject]@{ Element = $child; Depth = $item.Depth + 1; Parent = $index })
            $child = $walker.GetNextSibling($child)
        }
    }

    $after = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
    if ($null -eq $after -or $after.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Stop-Probe 'TARGET_INSTANCE_MISMATCH' 3
    }
    $status = 'observed'
    $code = 'INSPECTION_COMPLETE'
    $exitCode = 0
    if ($actionableCount -eq 0) {
        $status = 'blocked'
        $code = 'ACTIONABLE_CONTROLS_UNAVAILABLE'
        $exitCode = 5
    }
    [pscustomobject]@{
        schema_version = 1
        status = $status
        code = $code
        capturedAtUtc = [DateTime]::UtcNow.ToString('o')
        actionsInvoked = 0
        privacyReviewRequired = $true
        target = [pscustomobject]@{
            processId = $TargetProcessId
            startUtcTicks = $ExpectedStartUtcTicks.ToString()
            image = $image
            runnerIntegrityRid = $runnerIntegrity
            editorIntegrityRid = $targetIntegrity
        }
        coverage = [pscustomobject]@{
            truncated = $truncated
            maxDepth = $maxDepth
            maxControls = $maxControls
            traversalMs = $clock.ElapsedMilliseconds
            actionableControls = $actionableCount
        }
        controls = $rows.ToArray()
    } | ConvertTo-Json -Depth 8
    exit $exitCode
} catch {
    # Avoid returning exception strings that may contain unrelated UI data.
    Stop-Probe 'PROBE_FAILED' 6
}
