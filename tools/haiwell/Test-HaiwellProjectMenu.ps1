# Attended diagnostic only. Never invoked by the MCP server.
[CmdletBinding()]
param(
    [ValidateSet('Preview', 'OpenMenu', 'OpenDialog')][string] $Mode = 'Preview',
    [ValidateRange(1, 2147483647)][int] $TargetProcessId
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$report = [ordered]@{ code = 'LOAD_FAILED'; attempts = 0; project = $null; submenu = $null; dialog = $false }
$menu = $null
function Finish([string] $Code, [int] $Status) {
    $report.code = $Code
    [pscustomobject]$report | ConvertTo-Json -Depth 4 -Compress
    exit $Status
}

try {
    if ('HaiwellMenu' -as [type] -or 'HaiwellReadOnlyProbe' -as [type]) { Finish 'FRESH_SHELL_REQUIRED' 6 }
    Add-Type -ReferencedAssemblies 'Accessibility.dll', 'System.dll' -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Accessibility;

public sealed class HaiwellMenu {
    private delegate bool Visit(IntPtr hwnd, IntPtr param);
    [DllImport("user32.dll")] private static extern bool EnumThreadWindows(uint thread, Visit callback, IntPtr param);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr hwnd, Visit callback, IntPtr param);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out int owner);
    [DllImport("user32.dll")] private static extern IntPtr GetWindow(IntPtr hwnd, uint relation);
    [DllImport("user32.dll")] private static extern bool IsWindowEnabled(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool IsChild(IntPtr parent, IntPtr hwnd);
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetWindowText(IntPtr hwnd, StringBuilder title, int size);
    [DllImport("user32.dll")] private static extern bool GetLastInputInfo(ref InputInfo info);
    [StructLayout(LayoutKind.Sequential)] private struct InputInfo { public uint size, last; }
    [DllImport("oleacc.dll")] private static extern int AccessibleObjectFromWindow(IntPtr hwnd, uint id, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out IAccessible obj);
    [DllImport("oleacc.dll")] private static extern int WindowFromAccessibleObject(IAccessible obj, out IntPtr hwnd);
    [DllImport("oleacc.dll")] private static extern int AccessibleChildren(IAccessible parent, int start, int count,
        [Out, MarshalAs(UnmanagedType.LPArray, SizeParamIndex=2)] object[] items, out int actual);

    private static readonly string[] Top = { "Project", "Edit", "View", "Debug", "Tool", "General", "Help" };
    private static readonly string[] Sub = { "New project", "Open project", "Recent project", "Quit" };
    private static readonly string[] Keys = { "W", "O", "R", "Q" };
    private readonly int pid;
    private readonly IntPtr root;
    private readonly uint thread;
    private uint last;
    private readonly List<IntPtr> before = new List<IntPtr>();
    private List<IntPtr> originalChildren;
    public int newWindows, shadowWindows, newChildren;
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int size);
    private readonly Stopwatch clock = new Stopwatch();
    private volatile bool failed;
    private int gate;
    public string waitingFor = "foreground";
    public bool sawForeground;
    public volatile int attempts;

    public HaiwellMenu(IntPtr window, int processId) {
        root = window; pid = processId;
        int owner;
        thread = GetWindowThreadProcessId(root, out owner);
        if (root == IntPtr.Zero || thread == 0 || owner != pid) throw new InvalidOperationException();
    }
    private bool Owned(IntPtr hwnd) {
        int owner;
        return hwnd != IntPtr.Zero && GetWindowThreadProcessId(hwnd, out owner) == thread && owner == pid;
    }
    private static string Title(IntPtr hwnd) {
        var text = new StringBuilder(128);
        GetWindowText(hwnd, text, text.Capacity);
        return text.ToString();
    }
    private static uint Input() {
        InputInfo info = new InputInfo { size = 8 };
        if (!GetLastInputInfo(ref info)) throw new InvalidOperationException();
        return info.last;
    }
    private bool EditorReady() {
        return Owned(root) && IsWindowVisible(root) && IsWindowEnabled(root) && !IsIconic(root) &&
            Title(root) == "Haiwell Cloud Scada[3.50.1.19]";
    }
    public bool Arm() {
        last = Input();
        waitingFor = "foreground";
        IntPtr active = GetForegroundWindow();
        if (active != root) {
            if (Owned(active)) waitingFor = "other_editor_window";
            return false;
        }
        sawForeground = true;
        waitingFor = "idle";
        if (unchecked((uint)Environment.TickCount - last) < 2000) return false;
        waitingFor = "start_page";
        if (!EditorReady()) return false;
        before.Clear();
        before.AddRange(Windows(false));
        waitingFor = "single_window";
        if (before.Count != 1 || before[0] != root) return false;
        originalChildren = Windows(true);
        clock.Restart();
        return true;
    }
    public bool Undisturbed() { return Input() == last && clock.ElapsedMilliseconds < 20000; }
    private List<IntPtr> Windows(bool children) {
        var found = new List<IntPtr>();
        Visit visit = delegate(IntPtr h, IntPtr ignored) {
            if (Owned(h) && IsWindowVisible(h)) found.Add(h);
            return found.Count <= 500;
        };
        if (children) EnumChildWindows(root, visit, IntPtr.Zero);
        else if (!EnumThreadWindows(thread, visit, IntPtr.Zero)) throw new InvalidOperationException();
        if (found.Count > 500) throw new InvalidOperationException();
        return found;
    }
    public static string Label(string name, int role, int state) {
        if (String.IsNullOrEmpty(name) || name.Length > 48 || (role != 12 && role != 43) ||
            (state & 0x20018801) != 0) return "";
        string label = name.Replace("&", "").Trim();
        if (label.EndsWith("...", StringComparison.Ordinal)) label = label.Substring(0,label.Length-3).TrimEnd();
        foreach (string item in Top)
            if (label == item || label == item + "(" + item[0] + ")") return item;
        for (int i = 0; i < Sub.Length; i++)
            if (label == Sub[i] || label == Sub[i] + "(" + Keys[i] + ")") return Sub[i];
        return "";
    }
    [StructLayout(LayoutKind.Sequential)] private struct Rect { public int left, top, right, bottom; }
    [DllImport("user32.dll")] private static extern bool GetWindowRect(IntPtr hwnd, out Rect rect);
    private IntPtr bar;
    private bool InMenu(IAccessible item, int id, IntPtr popup) {
        Rect rect;
        if (!Owned(popup) || !GetWindowRect(popup, out rect)) return false;
        int x, y, width, height;
        item.accLocation(out x, out y, out width, out height, id);
        return width > 0 && height > 0 && x >= rect.left && y >= rect.top &&
            (long)x + width <= rect.right && (long)y + height <= rect.bottom;
    }
    private bool ReadItem(IAccessible item, int id, IntPtr source, out int role, out string label) {
        role = 0; label = "";
        IntPtr hwnd;
        if (WindowFromAccessibleObject(item, out hwnd) != 0 || !Owned(hwnd)) return false;
        bool virtualChild = hwnd != source;
        if (virtualChild && (bar == IntPtr.Zero || hwnd != bar || source == bar)) return false;
        object kind = item.get_accRole(id);
        if (!(kind is int)) return false;
        role = (int)kind;
        if (role != 12 && role != 43) return false;
        object state = item.get_accState(id);
        if (!(state is int) || ((int)state & 0x20018801) != 0) return false;
        label = Label(item.get_accName(id), role, (int)state);
        return label != "" && (!virtualChild || InMenu(item, id, source));
    }
    public sealed class Selector {
        public int matches, parentRole, role, popupRole, popupChildren, projectChildren;
        public bool defaultAction;
        public readonly List<string> peers = new List<string>();
        internal IntPtr window;
        internal IAccessible item;
        internal int id;
    }
    private void Inspect(IntPtr h, bool popup, Selector result) {
        Guid iid = typeof(IAccessible).GUID;
        IAccessible parent;
        if (AccessibleObjectFromWindow(h, 0xFFFFFFFC, ref iid, out parent) != 0 || parent == null) return;
        IntPtr source;
        if (WindowFromAccessibleObject(parent, out source) != 0 || !Owned(source) ||
            (source != h && !(popup && source == bar))) return;
        object kind = parent.get_accRole(0);
        if (!(kind is int)) return;
        int role = (int)kind;
        if (popup) result.popupRole = role;
        if (role != 2 && role != 22 && role != 11 && !(popup && role == 10)) return;
        if (popup) result.popupChildren = parent.accChildCount;
        InspectItems(parent, role, h, popup, result);
    }
    private void InspectItems(IAccessible parent, int role, IntPtr h, bool popup, Selector result) {
        int count = parent.accChildCount;
        if (count < 2 || count > 128) return;
        object[] children = new object[count];
        int actual;
        if (AccessibleChildren(parent, 0, count, children, out actual) != 0 || actual != count) return;
        string target = popup ? "New project" : "Project";
        var names = new List<string>();
        for (int i = 0; i < count; i++) {
            var item = children[i] as IAccessible;
            int id = 0;
            if (item == null) {
                if (!(children[i] is int) || (int)children[i] <= 0) continue;
                item = parent; id = (int)children[i];
            }
            int itemRole; string name;
            if (!ReadItem(item, id, h, out itemRole, out name)) continue;
            names.Add(name);
            if (name != target) continue;
            result.matches++;
            result.window = h; result.parentRole = role; result.role = itemRole;
            result.item = item; result.id = id;
            result.defaultAction = !String.IsNullOrWhiteSpace(item.get_accDefaultAction(id));
        }
        if (popup || names.Contains(target)) result.peers.AddRange(names);
    }
    private static bool Shadow(IntPtr h) {
        var text = new StringBuilder(64);
        return GetClassName(h, text, text.Capacity) > 0 && text.ToString() == "SysShadow";
    }
    private List<IntPtr> Popups() {
        var windows = Windows(false);
        windows.RemoveAll(before.Contains);
        newWindows = windows.Count;
        shadowWindows = windows.RemoveAll(Shadow);
        if (windows.Count == 0) {
            var children = Windows(true);
            children.RemoveAll(originalChildren.Contains);
            newChildren = children.Count;
            foreach (IntPtr child in children) {
                if (!children.Exists(delegate(IntPtr p) { return IsChild(p, child); })) windows.Add(child);
            }
        }
        return windows;
    }
    public Selector Find(bool popup) {
        if (!EditorReady()) throw new InvalidOperationException();
        Selector result = new Selector();
        var windows = popup ? Popups() : Windows(true);
        if (popup && windows.Count != 1) return result;
        foreach (IntPtr h in windows) {
            if (Owned(h) && IsWindowEnabled(h)) Inspect(h, popup, result);
        }
        // A WinForms drop-down can expose its items on the parent menu item
        // rather than on the new pop-up's OBJID_CLIENT.
        if (popup && result.matches == 0 && result.peers.Count == 0 && IsWindowEnabled(windows[0])) {
            Selector project = Find(false);
            if (Unique(project, false) && project.window == bar && project.id == 0 && project.role == 12) {
                result.projectChildren = project.item.accChildCount;
                InspectItems(project.item, 12, windows[0], true, result);
            }
        }
        return result;
    }
    public static bool Unique(Selector s, bool popup) {
        if (s.matches != 1 || !s.defaultAction || (s.role != 12 && s.role != 43)) return false;
        if (popup) return (s.parentRole == 11 || s.parentRole == 22 || s.parentRole == 2 || s.parentRole == 12 ||
            (s.parentRole == 10 && s.peers.Contains("Quit"))) &&
            s.peers.Count >= 2 && s.peers[0] == "New project" && s.peers[1] == "Open project";
        if ((s.parentRole != 2 && s.parentRole != 22) || s.peers.Count != Top.Length) return false;
        for (int i = 0; i < Top.Length; i++) if (s.peers[i] != Top[i]) return false;
        return true;
    }
    private bool Current(Selector s, bool popup) {
        IntPtr foreground = GetForegroundWindow();
        if (!Unique(s, popup) || !Owned(s.window) || !IsWindowVisible(s.window) || !IsWindowEnabled(s.window) ||
            !(foreground == root || (popup && foreground == s.window))) return false;
        var open = Popups();
        if (popup ? (open.Count != 1 || open[0] != s.window) : (open.Count != 0 || !IsChild(root, s.window))) return false;
        int role; string label;
        return ReadItem(s.item, s.id, s.window, out role, out label) && role == s.role &&
            label == (popup ? "New project" : "Project") && EditorReady() && Undisturbed();
    }
    public bool Open(Selector expected, bool popup) {
        int step = popup ? 1 : 0;
        if (attempts != step || !Current(expected, popup)) return false;
        if (!popup) bar = expected.window;
        // Either menu can block its caller. A returned HRESULT is not evidence of a transition.
        var worker = new Thread(delegate() {
            try {
                var fresh = Find(popup);
                if (fresh.window != expected.window || !Current(fresh, popup)) { failed = true; return; }
                if (Interlocked.CompareExchange(ref gate, step + 1, step) != step) return;
                attempts = step + 1;
                fresh.item.accDoDefaultAction(fresh.id);
            } catch (COMException) { failed = true; }
              catch (InvalidOperationException) { failed = true; }
              catch (ArgumentException) { failed = true; }
              catch (NotImplementedException) { failed = true; }
              catch (UnauthorizedAccessException) { failed = true; }
              catch (InvalidComObjectException) { failed = true; }
        });
        worker.IsBackground = true;
        worker.SetApartmentState(ApartmentState.STA);
        worker.Start();
        var timeout = Stopwatch.StartNew();
        try {
            while (Undisturbed() && timeout.ElapsedMilliseconds < 5000) {
                if (!popup && attempts == 1 && EditorReady() && Popups().Count == 1) return true;
                IntPtr dialog = GetForegroundWindow();
                if (popup && attempts == 2 && Owned(dialog) && dialog != root && !before.Contains(dialog) &&
                    dialog != expected.window && IsWindowVisible(dialog) && IsWindowEnabled(dialog) &&
                    Owned(root) && !IsWindowEnabled(root) && GetWindow(dialog, 4) == root && Title(dialog) == "New project") return true;
                if (failed && attempts == step) break;
                Thread.Sleep(60);
            }
        } finally {
            Interlocked.CompareExchange(ref gate, -1, step);
        }
        return false;
    }
}
'@
    $report.code = 'PIN_CHECK_FAILED'
    $probe = Join-Path $PSScriptRoot 'Inspect-HaiwellEditor.ps1'
    # Only the reviewed inspector, with LF or CRLF checkout line endings.
    $pins = @('c1ba68d19b3c70bfa8e2f792127f3e7ff5e726f2645370401f48774bd8890caf',
              '75cb4b0a5314b05b3aa9c296c49352891c1411caec6eecec0c332427f33e2b83')
    # Get-FileHash does not load when PowerShell 7 passes its PSModulePath to 5.1.
    $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($probe))).Replace('-', '')
    if ($hash -notin $pins) { Finish 'PROBE_CHANGED' 3 }
    $report.code = 'IDENTITY_CHECK_FAILED'
    if ($PSBoundParameters.ContainsKey('TargetProcessId')) {
        $editor = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
        if ($null -eq $editor -or $editor.ProcessName -ne 'Scada.Develop') { Finish 'TARGET_IDENTITY_MISMATCH' 3 }
    }
    $editors = @(Get-Process -Name Scada.Develop -ErrorAction SilentlyContinue)
    if ($editors.Count -ne 1 -or ($TargetProcessId -and $editors[0].Id -ne $TargetProcessId)) { Finish 'SINGLE_EDITOR_REQUIRED' 3 }
    $editor = $editors[0]
    $ticks = $editor.StartTime.ToUniversalTime().Ticks
    $root = $editor.MainWindowHandle
    $report.code = 'INSPECTION_FAILED'
    $preflight = (& $probe -StartPage -TargetProcessId $editor.Id -ExpectedStartUtcTicks $ticks | Out-String | ConvertFrom-Json)
    if ($LASTEXITCODE -ne 0) {
        if ($LASTEXITCODE -eq 5) { Finish 'NO_MENU' 5 }
        Finish $preflight.code $LASTEXITCODE
    }
    if ($preflight.native.truncated -or $preflight.native.errors -or $preflight.native.msaa.Count -ne 7) { Finish 'PARTIAL_START_PAGE' 5 }
    $report.code = 'WINDOW_BIND_FAILED'
    $menu = [HaiwellMenu]::new($root, $editor.Id)
    function Check-Editor {
        $editor.Refresh()
        if ($editor.HasExited -or $editor.StartTime.ToUniversalTime().Ticks -ne $ticks -or
            [HaiwellReadOnlyProbe]::InputDesktop() -ne 'Default' -or -not $menu.Undisturbed()) {
            Finish 'SESSION_CHANGED' 7
        }
    }
    Write-Host '1/4: Checking Project and its siblings.'
    $report.code = 'PROJECT_SCAN_FAILED'
    $project = $menu.Find($false)
    $report.project = $project
    if (-not [HaiwellMenu]::Unique($project, $false)) { Finish 'PROJECT_NOT_UNIQUE_OR_UNAVAILABLE' 5 }
    if ($Mode -eq 'Preview') { Finish 'PROJECT_IDENTIFIED' 0 }
    $report.code = 'ARM_FAILED'
    Write-Host '2/4: Click the blank Haiwell title bar once within 45 seconds. Then hands off.'
    $wait = [Diagnostics.Stopwatch]::StartNew()
    while (-not $menu.Arm()) {
        if ($wait.ElapsedMilliseconds -gt 45000) {
            $report['waitingFor'] = $menu.waitingFor
            $report['sawForeground'] = $menu.sawForeground
            Finish 'FOREGROUND_IDLE_REQUIRED' 7
        }
        Start-Sleep -Milliseconds 100
    }
    Check-Editor
    $report.code = 'PROJECT_ACTION_UNCONFIRMED'
    Write-Host '3/4: Opening Project once and checking the popup.'
    $opened = $menu.Open($project, $false)
    $report.attempts = $menu.attempts
    $report['popup'] = @{ windows = $menu.newWindows; shadows = $menu.shadowWindows; children = $menu.newChildren }
    if (-not $opened) {
        if (-not $menu.Undisturbed()) { Finish 'INPUT_OR_DEADLINE_CHANGED' 7 }
        Finish 'PROJECT_ACTION_UNCONFIRMED' 7
    }
    $report.code = 'SUBMENU_SCAN_FAILED'
    $wait.Restart()
    do {
        Check-Editor
        $sub = $menu.Find($true)
        if ($sub.matches -gt 0) { break }
        Start-Sleep -Milliseconds 80
    } while ($wait.ElapsedMilliseconds -lt 3500)
    $report.submenu = $sub
    if (-not [HaiwellMenu]::Unique($sub, $true)) { Finish 'NEW_PROJECT_NOT_UNIQUE_OR_UNAVAILABLE' 5 }
    if ($Mode -eq 'OpenMenu') { Finish 'SUBMENU_IDENTIFIED' 0 }
    Check-Editor
    $report.code = 'DIALOG_UNCONFIRMED'
    Write-Host '4/4: Opening New project once. Do not press OK.'
    $report.dialog = $menu.Open($sub, $true)
    $report.attempts = $menu.attempts
    if (-not $report.dialog) { Finish 'DIALOG_UNCONFIRMED' 7 }
    Finish 'NEW_PROJECT_DIALOG_OBSERVED' 0
} catch {
    $report['line'] = $_.InvocationInfo.ScriptLineNumber
    $report['reason'] = $_.Exception.GetBaseException().GetType().Name
    if ($null -ne $menu) { $report.attempts = $menu.attempts }
    Finish $report.code 6
}
