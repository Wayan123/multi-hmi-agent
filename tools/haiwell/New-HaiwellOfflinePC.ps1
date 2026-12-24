# Attended Haiwell 3.50.1.19 diagnostic. Fresh Windows PowerShell 5.1 only.
[CmdletBinding()]
param(
    [ValidateSet('Inspect','Configure','Create')][string] $Mode = 'Inspect',
    [ValidateRange(1, 2147483647)][int] $TargetProcessId
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$result = [ordered]@{code='LOAD_FAILED'; attempts=0; okAttempted=$false}
function Finish([string] $Code, [int] $Status) {
    $result.code = $Code
    [pscustomobject]$result | ConvertTo-Json -Depth 6 -Compress
    exit $Status
}
try {
    if ('OfflinePC' -as [type] -or 'HaiwellMenu' -as [type]) { Finish 'FRESH_SHELL_REQUIRED' 6 }
    Add-Type -ReferencedAssemblies 'Accessibility.dll','System.dll' -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
using System.Diagnostics;
using System.Threading;
using Accessibility;

public sealed class OfflinePC {
    private delegate bool Visit(IntPtr h, IntPtr data);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr root, Visit callback, IntPtr data);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32.dll")] private static extern IntPtr GetWindow(IntPtr h, uint relation);
    [DllImport("user32.dll")] private static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] private static extern bool IsChild(IntPtr parent, IntPtr h);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] private static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetClassName(IntPtr h, StringBuilder text, int size);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetWindowText(IntPtr h, StringBuilder text, int size);
    [DllImport("oleacc.dll")] private static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out IAccessible obj);
    [DllImport("oleacc.dll")] private static extern int WindowFromAccessibleObject(IAccessible obj, out IntPtr h);
    [DllImport("user32.dll")] private static extern bool GetLastInputInfo(ref InputInfo info);
    [StructLayout(LayoutKind.Sequential)] private struct InputInfo { public uint size, last; }
    private readonly IntPtr root, dialog;
    private readonly int pid;
    private readonly uint thread, last;
    private readonly Stopwatch clock = Stopwatch.StartNew();
    private const string Project = "CP2E_Ping_Pong_Offline";
    private const string Resolution = "1920x1080";
    public string stage = "BIND_FIELDS";
    public bool okAttempted, configured;
    public OfflinePC(IntPtr window, int processId, uint lastInput) {
        root = window; pid = processId; last = lastInput;
        int owner;
        thread = GetWindowThreadProcessId(root, out owner);
        dialog = GetForegroundWindow();
        Guard();
    }
    public static uint Input() {
        var info = new InputInfo { size = 8 };
        if (!GetLastInputInfo(ref info)) throw new InvalidOperationException();
        return info.last;
    }
    private bool Owned(IntPtr h) {
        int owner;
        return h != IntPtr.Zero && GetWindowThreadProcessId(h, out owner) == thread && thread != 0 && owner == pid;
    }
    private static string Title(IntPtr h) {
        var text = new StringBuilder(256);
        GetWindowText(h, text, text.Capacity);
        return text.ToString();
    }
    public void Guard() {
        if (clock.ElapsedMilliseconds > 20000 || !Owned(root) || !Owned(dialog) ||
            GetForegroundWindow() != dialog || GetWindow(dialog,4) != root ||
            !IsWindowEnabled(dialog) || !IsWindowVisible(dialog) || IsWindowEnabled(root) ||
            Title(root) != "Haiwell Cloud Scada[3.50.1.19]" || Title(dialog) != "New project" || Input() != last)
            throw new InvalidOperationException("Dialog changed");
    }
    private static readonly string[] Labels = { "Project name", "Runtime platform", "Screen resolution", "Angle", "Angle(\u00b0)",
        "Open LAN access", "OK", "Cancel", "PC", "1920x1080", "0", "Project properties" };
    private static string Known(string name) {
        if (String.IsNullOrEmpty(name)) return "";
        string s = name.Trim().TrimEnd(':').Replace("&", "");
        return Array.IndexOf(Labels, s) >= 0 ? s : "";
    }
    public sealed class Field {
        public string kind, label;
        public int index, parent, role, count;
        public bool enabled;
        internal IntPtr h;
        internal IAccessible item;
    }
    public List<Field> Scan() {
        Guard();
        var handles = new List<IntPtr> {dialog};
        EnumChildWindows(dialog, delegate(IntPtr h, IntPtr unused) {
            if (Owned(h) && IsWindowVisible(h)) handles.Add(h);
            return handles.Count <= 128;
        }, IntPtr.Zero);
        if (handles.Count > 128) throw new InvalidOperationException();
        var fields = new List<Field>();
        var name = new StringBuilder(256);
        Guid iid = typeof(IAccessible).GUID;
        for (int i=1; i<handles.Count; i++) {
            IntPtr h = handles[i], actual;
            if (!Owned(h) || !IsChild(dialog,h) || GetClassName(h,name,name.Capacity)==0) throw new InvalidOperationException();
            string kind = name.ToString().Split('.')[0];
            if (kind == "WindowsForms10") kind = name.ToString().Split('.')[1];
            switch (kind) {
                case "EDIT": case "LISTBOX": case "COMBOBOX": case "BUTTON": case "STATIC": case "SysListView32": break;
                default: kind = "container"; break;
            }
            var f = new Field {index=i, parent=handles.IndexOf(GetParent(h)), h=h, kind=kind, enabled=IsWindowEnabled(h), label=""};
            fields.Add(f);
            if (!f.enabled || AccessibleObjectFromWindow(h,0xFFFFFFFC,ref iid,out f.item)!=0 || f.item==null ||
                WindowFromAccessibleObject(f.item,out actual)!=0 || actual!=h) { f.item=null; continue; }
            object role = f.item.get_accRole(0);
            object state = f.item.get_accState(0);
            if (!(role is int) || !(state is int) || ((int)state & 0x20018801)!=0) { f.item=null; continue; }
            f.role=(int)role; f.count=f.item.accChildCount;
            f.label=Known(f.item.get_accName(0));
        }
        Guard();
        return fields;
    }

    private Field groupBox, name, platform, resolution, angle, lan, ok;
    public int resolutionChoices = -1;
    private static Field One(List<Field> fields, int parent, string kind, int role, string label) {
        Field found = null;
        foreach (Field field in fields) {
            if (field.parent != parent || field.kind != kind || field.role != role || field.label != label) continue;
            if (found != null) throw new InvalidOperationException();
            found = field;
        }
        if (found == null || found.item == null || !found.enabled) throw new InvalidOperationException();
        return found;
    }
    private void Bind() {
        var fields = Scan();
        var tabs = One(fields,0,"container",60,"");
        groupBox = One(fields,tabs.index,"container",10,"Project properties");
        int group = groupBox.index;
        if (fields.Count != 16 || fields.FindAll(delegate(Field f) {return f.parent==group;}).Count!=12)
            throw new InvalidOperationException();
        One(fields,group,"STATIC",41,"Angle(\u00b0)");
        name = One(fields,group,"EDIT",42,"Project name");
        platform = One(fields,group,"LISTBOX",33,"Runtime platform");
        resolution = One(fields,group,"COMBOBOX",46,"Screen resolution");
        angle = One(fields,group,"COMBOBOX",46,"");
        lan = One(fields,group,"BUTTON",44,"Open LAN access");
        ok = One(fields,0,"BUTTON",43,"OK");
        One(fields,0,"BUTTON",43,"Cancel");
    }
    private void Check(Field f) {
        Guard();
        IntPtr owner;
        if (!Owned(f.h) || !IsChild(dialog,f.h) || !IsWindowVisible(f.h) || !IsWindowEnabled(f.h) ||
            WindowFromAccessibleObject(f.item,out owner)!=0 || owner!=f.h ||
            (int)f.item.get_accRole(0)!=f.role || ((int)f.item.get_accState(0) & 0x20018801)!=0 ||
            Known(f.item.get_accName(0))!=f.label) throw new InvalidOperationException();
    }
    [DllImport("user32.dll", EntryPoint="SendMessageTimeoutW", CharSet=CharSet.Unicode)]
    private static extern IntPtr Send(IntPtr h, uint msg, IntPtr w, string text, uint flags, uint ms, out IntPtr value);
    private int Message(Field f, uint msg, int w, string text) {
        Check(f);
        IntPtr value;
        if (Send(f.h,msg,new IntPtr(w),text,0x22,750,out value)==IntPtr.Zero) throw new TimeoutException();
        return unchecked((int)value.ToInt64());
    }
    private int Choice(Field f, string text) {
        // LB_FINDSTRINGEXACT / CB_FINDSTRINGEXACT wrap around after the last item.
        uint msg = f==platform ? 0x1A2u : 0x158u;
        int index = Message(f,msg,-1,text);
        if (index<0 || Message(f,msg,index,text)!=index) throw new InvalidOperationException();
        return index;
    }
    private int Selected(Field f) { return Message(f,f==platform ? 0x188u : 0x147u,0,null); }
    [DllImport("user32.dll")] private static extern int GetDlgCtrlID(IntPtr h);
    [DllImport("user32.dll", EntryPoint="SendMessageTimeoutW")]
    private static extern IntPtr Notify(IntPtr h, uint msg, IntPtr w, IntPtr child, uint flags, uint ms, out IntPtr value);
    private void SelectChoice(Field f, int index) {
        if (f!=platform && f!=resolution && f!=angle) throw new InvalidOperationException();
        if (Selected(f)==index) return;
        // LB_SETCURSEL and CB_SETCURSEL do not send the parent's SELCHANGE.
        if (Message(f,f==platform ? 0x186u : 0x14Eu,index,null)!=index || Selected(f)!=index)
            throw new InvalidOperationException();
        Check(groupBox);
        Check(f);
        if (GetParent(f.h)!=groupBox.h) throw new InvalidOperationException();
        int notification = (1<<16) | (GetDlgCtrlID(f.h)&0xffff);
        IntPtr ignored;
        if (Notify(groupBox.h,0x111,new IntPtr(notification),f.h,0x22,1500,out ignored)==IntPtr.Zero)
            throw new TimeoutException();
    }
    private string Value(Field f) {
        Check(f);
        return f.item.get_accValue(0);
    }
    private void Offline() {
        stage = "LAN_NOT_VERIFIED_OFF";
        if (Message(lan,0xF0,0,null)!=0 || ((int)lan.item.get_accState(0) & 0x30)!=0)
            throw new InvalidOperationException();
    }
    public static bool Exact(string name, string platform, string resolution, string angle, int check, int state) {
        return name==Project && platform=="PC" && resolution==Resolution && angle=="0" && check==0 && (state & 0x30)==0;
    }
    public void Configure() {
        Bind();
        Offline();
        stage = "PC_SELECTION_FAILED";
        int pc = Choice(platform,"PC");
        SelectChoice(platform,pc);
        stage = "PC_READBACK_FAILED";
        if (Selected(platform)!=pc) throw new InvalidOperationException();
        Bind();
        Offline();
        stage = "RESOLUTION_LIST_UNAVAILABLE";
        var wait = Stopwatch.StartNew();
        while (true) {
            resolutionChoices = Message(resolution,0x146,0,null);
            if (resolutionChoices>0 && Message(resolution,0x158,-1,Resolution)>=0) break;
            if (wait.ElapsedMilliseconds>=2500) throw new InvalidOperationException();
            Thread.Sleep(80);
        }
        stage = "RESOLUTION_SELECTION_FAILED";
        SelectChoice(resolution,Choice(resolution,Resolution));
        stage = "ANGLE_SELECTION_FAILED";
        SelectChoice(angle,Choice(angle,"0"));
        stage = "NAME_ENTRY_FAILED";
        Check(name);
        if (((int)name.item.get_accState(0)&64)!=0) throw new InvalidOperationException();
        name.item.set_accValue(0,Project);
        Verify();
        configured=true;
    }
    private void Verify() {
        stage = "DIALOG_CHANGED";
        Bind();
        Offline();
        stage = "PC_READBACK_FAILED";
        if (Selected(platform)!=Choice(platform,"PC")) throw new InvalidOperationException();
        stage = "RESOLUTION_READBACK_FAILED";
        if (Selected(resolution)!=Choice(resolution,Resolution) || Value(resolution)!=Resolution)
            throw new InvalidOperationException();
        stage = "ANGLE_READBACK_FAILED";
        if (Selected(angle)!=Choice(angle,"0") || Value(angle)!="0") throw new InvalidOperationException();
        stage = "PROFILE_READBACK_FAILED";
        if (!Exact(Value(name),"PC",Value(resolution),Value(angle),Message(lan,0xF0,0,null),
                   (int)lan.item.get_accState(0))) throw new InvalidOperationException();
        Guard();
    }
    public static string Pending(string title) {
        if (title=="Font replacement") return "FONT_REPLACEMENT_PENDING";
        if (title=="Add device") return "ADD_DEVICE_PENDING";
        return "UNEXPECTED_DIALOG";
    }
    public string Create() {
        if (!configured || okAttempted) throw new InvalidOperationException();
        Verify();
        stage = "OK_UNAVAILABLE";
        Check(ok);
        if (String.IsNullOrWhiteSpace(ok.item.get_accDefaultAction(0))) throw new InvalidOperationException();
        Guard();
        okAttempted=true;
        stage = "OK_RESULT_UNKNOWN";
        // A modal Add device prompt can block a synchronous default action.
        // Bound the single BM_CLICK and verify the transition even on timeout.
        IntPtr ignored;
        Send(ok.h,0xF5,IntPtr.Zero,null,0x22,1500,out ignored);
        var wait = Stopwatch.StartNew();
        while (wait.ElapsedMilliseconds<8000 && Owned(root) && Input()==last) {
            IntPtr active=GetForegroundWindow();
            if (active!=IntPtr.Zero && !Owned(active)) return "FOCUS_CHANGED";
            if (!IsWindowVisible(dialog)) {
                // The title shows a temporary file even for a mismatched profile.
                if (active==root && IsWindowEnabled(root) && IsWindowVisible(root) &&
                    Title(root).StartsWith("Haiwell Cloud Scada[3.50.1.19] - ",StringComparison.Ordinal))
                    return "PROFILE_REVIEW_REQUIRED";
                if (active!=IntPtr.Zero && active!=root && IsWindowVisible(active) && GetWindow(active,4)==root)
                    return Pending(Title(active));
            }
            Thread.Sleep(80);
        }
        return "CREATION_UNCONFIRMED";
    }
}
'@
    $menu = Join-Path $PSScriptRoot 'Test-HaiwellProjectMenu.ps1'
    $pins = @('1ee0251c484f5761b5f5f88019befd1902cfaae56174a4703e671f42b1a055c9',
              '9da5bd4336b4137982d943fb46acc9abd9b00b54422e1de5720d2b409557d839')
    # Get-FileHash does not load when PowerShell 7 passes its PSModulePath to 5.1.
    $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($menu))).Replace('-', '')
    if ($hash -notin $pins) { Finish 'MENU_CHANGED' 3 }
    if ($PSBoundParameters.ContainsKey('TargetProcessId')) {
        $target = Get-Process -Id $TargetProcessId -ErrorAction SilentlyContinue
        if ($null -eq $target -or $target.ProcessName -ne 'Scada.Develop') { Finish 'TARGET_IDENTITY_MISMATCH' 3 }
    }
    $editors = @(Get-Process Scada.Develop -ErrorAction SilentlyContinue)
    if ($editors.Count -ne 1 -or ($TargetProcessId -and $editors[0].Id -ne $TargetProcessId)) { Finish 'SINGLE_EDITOR_REQUIRED' 3 }
    $editor = $editors[0]
    $root = $editor.MainWindowHandle
    $result.code = 'OPEN_DIALOG_FAILED'
    $opened = (& $menu -Mode OpenDialog -TargetProcessId $editor.Id | Out-String | ConvertFrom-Json)
    $rc = $LASTEXITCODE
    $result.attempts = $opened.attempts
    if ($rc -ne 0) { Finish $opened.code $rc }
    if (-not $opened.dialog -or $opened.code -ne 'NEW_PROJECT_DIALOG_OBSERVED' -or $editor.HasExited -or
        [HaiwellReadOnlyProbe]::InputDesktop() -ne 'Default') { Finish 'DIALOG_CHANGED' 7 }
    $result.code = 'DIALOG_SCAN_FAILED'
    $pc = [OfflinePC]::new($root,$editor.Id,[OfflinePC]::Input())
    if ($Mode -eq 'Inspect') {
        $result['controls'] = $pc.Scan()
        Finish 'DIALOG_INSPECTED' 0
    }
    Write-Host '5: Configuring the offline PC profile and checking all fields.'
    $result.code = 'PROFILE_FAILED'
    $pc.Configure()
    $result['profile'] = @{name='CP2E_Ping_Pong_Offline'; platform='PC'; resolution='1920x1080'; angle=0; lan=$false}
    if ($Mode -eq 'Configure') { Finish 'PROFILE_VERIFIED' 0 }
    if ($editor.HasExited -or [HaiwellReadOnlyProbe]::InputDesktop() -ne 'Default') { Finish 'SESSION_CHANGED' 7 }
    Write-Host '6: Confirming once. No device setup or Save.'
    $code = $pc.Create()
    $result.okAttempted = $pc.okAttempted
    Finish $code 7
} catch {
    if ($result.code -eq 'PROFILE_FAILED') {
        $result.code = $pc.stage
        $result['resolutionChoices'] = $pc.resolutionChoices
        $result.okAttempted = $pc.okAttempted
    }
    $result['line'] = $_.InvocationInfo.ScriptLineNumber
    $result['reason'] = $_.Exception.GetBaseException().GetType().Name
    Finish $result.code 6
}
