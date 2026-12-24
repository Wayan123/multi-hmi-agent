# One-shot, read-only inspection. No self-elevation, writes, IPC, or UI actions.
[CmdletBinding(DefaultParameterSetName = 'SingleEditor')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Explicit')]
    [ValidateRange(1, 2147483647)]
    [int] $TargetProcessId,

    [Parameter(Mandatory = $true, ParameterSetName = 'Explicit')]
    [ValidateRange(1, 9223372036854775807)]
    [long] $ExpectedStartUtcTicks,

    [Parameter(Mandatory = $true, ParameterSetName = 'SingleEditor')]
    [Parameter(ParameterSetName = 'Explicit')]
    [switch] $StartPage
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

function Assert-StartPage($Editor) {
    $Editor.Refresh()
    if ($Editor.HasExited -or $Editor.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Stop-Probe 'TARGET_INSTANCE_MISMATCH' 3
    }
    if ($Editor.SessionId -ne (Get-Process -Id $PID).SessionId -or
        $Editor.MainWindowHandle -eq [IntPtr]::Zero -or
        $Editor.MainWindowTitle -cne 'Haiwell Cloud Scada[3.50.1.19]' -or
        [HaiwellReadOnlyProbe]::InputDesktop() -ne 'Default') {
        Stop-Probe 'START_PAGE_UNAVAILABLE' 4
    }
}

try {
    if ($PSCmdlet.ParameterSetName -eq 'SingleEditor') {
        $editors = @(Get-Process -Name Scada.Develop -ErrorAction SilentlyContinue)
        if (-not $StartPage -or $editors.Count -ne 1) { Stop-Probe 'SINGLE_EDITOR_REQUIRED' 3 }
        $TargetProcessId = $editors[0].Id
        $ExpectedStartUtcTicks = $editors[0].StartTime.ToUniversalTime().Ticks
    }
    $process = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
    if ($null -eq $process) { Stop-Probe 'TARGET_NOT_RUNNING' 3 }
    if ($process.StartTime.ToUniversalTime().Ticks -ne $ExpectedStartUtcTicks) {
        Stop-Probe 'TARGET_INSTANCE_MISMATCH' 3
    }

    Add-Type -ReferencedAssemblies 'Accessibility.dll', 'System.dll' -TypeDefinition @'
using System;
using Accessibility;
using System.Collections.Generic;
using System.Diagnostics;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;

public sealed class StartPageInventory {
    public int windows, visible, buttons, nodes, errors, actionsInvoked;
    public bool truncated;
    public readonly List<string> win32 = new List<string>();
    public readonly List<string> msaa = new List<string>();

    private readonly Stopwatch clock = Stopwatch.StartNew();
    private readonly int pid;
    private readonly IntPtr root;
    private delegate bool Visit(IntPtr hwnd, IntPtr data);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr parent, Visit visit, IntPtr data);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out int owner);
    [DllImport("user32.dll")] private static extern bool IsChild(IntPtr parent, IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsWindowEnabled(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int size);
    [DllImport("user32.dll")] private static extern IntPtr GetMenu(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern int GetMenuItemCount(IntPtr menu);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    private static extern int GetMenuString(IntPtr menu, uint index, StringBuilder text, int size, uint flags);
    [DllImport("oleacc.dll")]
    private static extern int AccessibleObjectFromWindow(IntPtr hwnd, uint id, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out IAccessible obj);
    [DllImport("oleacc.dll")]
    private static extern int WindowFromAccessibleObject(IAccessible obj, out IntPtr hwnd);
    [DllImport("oleacc.dll")]
    private static extern int AccessibleChildren(IAccessible obj, int first, int count,
        [Out, MarshalAs(UnmanagedType.LPArray, SizeParamIndex=2)] object[] children, out int obtained);

    private StartPageInventory(IntPtr hwnd, int owner) { root = hwnd; pid = owner; }

    private bool Owned(IntPtr hwnd) {
        int owner;
        return hwnd != IntPtr.Zero && GetWindowThreadProcessId(hwnd, out owner) != 0 &&
            owner == pid && (hwnd == root || IsChild(root, hwnd));
    }

    private bool Ready() {
        return Owned(root) && IsWindowVisible(root) && IsWindowEnabled(root) && !IsIconic(root);
    }

    private static readonly string[] Menus = { "Project", "Edit", "View", "Debug", "Tool", "General", "Help" };
    private static void Remember(List<string> found, string text) {
        if (String.IsNullOrEmpty(text) || text.Length > 32) return;
        text = text.Replace("&", "").Replace(" ", "");
        foreach (string menu in Menus) {
            if ((text == menu || text == menu + "(" + menu[0] + ")") && !found.Contains(menu))
                found.Add(menu);
        }
    }

    private void StandardMenu() {
        IntPtr menu = GetMenu(root);
        if (menu == IntPtr.Zero) return;
        int count = GetMenuItemCount(menu);
        if (count < 0) { errors++; return; }
        if (count > 64) truncated = true;
        StringBuilder text = new StringBuilder(128);
        for (uint i = 0; i < Math.Min(64, count); i++) {
            if (GetMenuString(menu, i, text, text.Capacity, 0x400) > 0)
                Remember(win32, text.ToString());
        }
    }

    private bool WithinBudget() {
        if (nodes < 500 && clock.ElapsedMilliseconds < 15000) return true;
        truncated = true;
        return false;
    }

    private void Walk(IAccessible obj, int id, int depth, IntPtr source) {
        if (!WithinBudget()) return;
        nodes++;
        try {
            IntPtr container;
            if (id == 0) {
                if (WindowFromAccessibleObject(obj, out container) != 0 || !Owned(container)) {
                    errors++; return;
                }
                // Other HWNDs get their own pass; only descend into virtual children here.
                if (container != source) return;
            }
            object role = obj.get_accRole(id);
            if (!(role is int)) { errors++; return; }
            if ((int)role == 12 || (int)role == 43) { // menu item or push button
                object state = obj.get_accState(id);
                if (state is int && ((int)state & 0x20018001) == 0)
                    Remember(msaa, obj.get_accName(id));
                return;
            }
            // Do not traverse lists of recent projects, trees, documents or text fields.
            if (id != 0) return;
            switch ((int)role) {
                case 2: case 9: case 10: case 11: case 16: case 20: case 22: break;
                default: return;
            }
            int count = obj.accChildCount;
            if (count <= 0) return;
            if (depth >= 6 || !WithinBudget()) { truncated = true; return; }
            int take = Math.Min(count, 500 - nodes);
            if (take < count) truncated = true;
            object[] children = new object[take];
            int obtained;
            if (AccessibleChildren(obj, 0, take, children, out obtained) < 0) { errors++; return; }
            if (obtained != take) truncated = true;
            for (int i = 0; i < obtained && WithinBudget(); i++) {
                IAccessible child = children[i] as IAccessible;
                if (child != null) Walk(child, 0, depth + 1, source);
                else if (children[i] is int && (int)children[i] > 0)
                    Walk(obj, (int)children[i], depth + 1, source);
                else errors++;
            }
        } catch (COMException) { errors++; }
          catch (ArgumentException) { errors++; }
          catch (NotImplementedException) { errors++; }
    }

    public static StartPageInventory Inspect(IntPtr hwnd, int pid) {
        StartPageInventory result = new StartPageInventory(hwnd, pid);
        if (!result.Ready()) throw new InvalidOperationException();
        var handles = new List<IntPtr> { hwnd };
        EnumChildWindows(hwnd, delegate(IntPtr child, IntPtr data) {
            if (handles.Count >= 500 || result.clock.ElapsedMilliseconds >= 15000) {
                result.truncated = true; return false;
            }
            if (result.Owned(child)) handles.Add(child);
            return true;
        }, IntPtr.Zero);
        result.StandardMenu();
        Guid iid = typeof(IAccessible).GUID;
        var name = new StringBuilder(256);
        foreach (IntPtr h in handles) {
            if (!result.Owned(h)) { result.truncated = true; continue; }
            result.windows++;
            if (!IsWindowVisible(h)) continue;
            result.visible++;
            if (GetClassName(h, name, name.Capacity) == 0) { result.errors++; continue; }
            string kind = name.ToString();
            if (kind == "Button" || kind.StartsWith("WindowsForms10.BUTTON.")) result.buttons++;
            if (!result.WithinBudget() || !IsWindowEnabled(h)) continue;
            IAccessible obj;
            if (AccessibleObjectFromWindow(h, 0xFFFFFFFC, ref iid, out obj) != 0 || obj == null) {
                result.errors++; continue;
            }
            result.Walk(obj, 0, 0, h);
        }
        if (!result.Ready()) throw new InvalidOperationException();
        return result;
    }
}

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

    if ($StartPage) {
        Assert-StartPage $process
        $root = $process.MainWindowHandle
        $inventory = [StartPageInventory]::Inspect($root, $TargetProcessId)
        Assert-StartPage $process
        if ($root -ne $process.MainWindowHandle) { Stop-Probe 'EDITOR_WINDOW_CHANGED' 4 }
        [pscustomobject]@{ native = $inventory } | ConvertTo-Json -Depth 4 -Compress
        if ($inventory.win32.Count + $inventory.msaa.Count -eq 0) { exit 5 }
        exit 0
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
