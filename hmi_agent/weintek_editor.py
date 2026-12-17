"""Windows adapter for the pinned English EasyBuilder Pro SixLamp layout only."""
import ctypes as ct
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import time

import win32api as api
import win32con as C
import win32event
import win32gui as gui
import win32process
import win32security
import win32ts
import win32ui
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.uia_element_info import UIAElementInfo

from .weintek_writer import clean_counts, verify_lamp

EXE = Path(r'C:\EBpro\EasyBuilder Pro.exe')
VERSION = 'EasyBuilder Pro V6.10.01.371s'
TITLE = VERSION + ' : SixLamp - [10 - WINDOW_010 ]'
NEW_TITLE = TITLE.replace('SixLamp', 'EBProject1')
ORIGIN = (309, 177)
QT = 'Qt5QWindowIcon'
USER = ct.windll.user32
USER.OpenInputDesktop.restype = ct.c_void_p
# Local RGB crops, not screen coordinates. Refuse a changed theme, scale or command layout.
RIBBON = {
    'Project': ((216, 6, 257, 20), '5a58f2bcce20e7387229e2a1'),
    'Object': ((284, 6, 322, 20), '659f7ec6f5024235c515e56b'),
    'Bit Lamp': ((213, 63, 246, 94), 'd522811c2fcceed6b86d59ef'),
    'Toggle': ((411, 32, 488, 48), '564d29b76543705a5392b9b6'),
    'Set Bit': ((316, 64, 337, 92), '8d840453f3cc178f7474641a'),
    'Numeric': ((633, 63, 682, 79), '69cbf9c94d5c9360d473cfcd'),
    'Text': ((111, 59, 125, 74), '563c430f3aae4ec615fc7530'),
    'Shape': ((154, 57, 189, 70), '61a03ce60740f5a03fee642d'),
    'Offline Simulation': ((253, 62, 343, 94), '87dfdff2244f261e69c3cf6f'),
    'Macro': ((740, 63, 778, 78), 'db498dd634b3fc00aa1b0ad5'),
    'Save': ((59, 4, 73, 20), '0eb96fe2f181fe358980fe11'),
    'Compile': ((143, 63, 192, 78), 'cc3cc0cebcf0b32218f3e277'),
}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def unique(items, name):
    found = list(items)
    require(len(found) == 1, f'Expected one {name}, found {len(found)}')
    return found[0]


def input_stamp():
    info = (ct.c_uint * 2)(8, 0)
    require(USER.GetLastInputInfo(ct.byref(info)), 'Input state unavailable')
    return info[1]


def normal_desktop():
    desktop = ct.c_void_p(USER.OpenInputDesktop(0, False, 1))
    require(desktop.value, 'Input desktop unavailable')
    try:
        name = ct.create_unicode_buffer(128)
        require(USER.GetUserObjectInformationW(desktop, 2, name, ct.sizeof(name), ct.byref(ct.c_uint()))
                and name.value == 'Default', 'Not on Default desktop')
    finally:
        USER.CloseDesktop(desktop)


def medium(pid, *, synchronize=False):
    rights = 0x1000 | (C.SYNCHRONIZE if synchronize else 0)
    handle = api.OpenProcess(rights, False, pid)
    token = win32security.OpenProcessToken(handle, 8)
    sid = win32security.GetTokenInformation(token, 25)[0]
    require(sid.GetSubAuthority(sid.GetSubAuthorityCount() - 1) == 8192, 'Medium integrity required')
    return handle


def editors():
    return [pid for _, pid, name, _ in win32ts.WTSEnumerateProcesses(None, 1, 0)
            if name and name.lower() == EXE.name.lower()]


def children(parent):
    result = []
    gui.EnumChildWindows(parent, lambda h, _: result.append(h) if gui.IsWindowVisible(h) else None, None)
    return result


def controls(parent, number):
    return [q for q in children(parent) if gui.GetDlgCtrlID(q) == number]


def field(parent, number):
    return unique(controls(parent, number), f'control {number}')


def text(q):
    size = gui.SendMessage(q, C.WM_GETTEXTLENGTH, 0, 0)
    require(0 <= size < 6000, 'Unexpected field length')
    buf = ct.create_unicode_buffer(size + 2)
    USER.SendMessageW(q, C.WM_GETTEXT, size + 2, buf)
    return buf.value.replace('\r', '').strip()


def checked(q):
    require(gui.GetClassName(q) == 'Button', 'Not a checkbox or radio')
    return gui.SendMessage(q, C.BM_GETCHECK, 0, 0)


def elements(h, kind):
    return [e for e in UIAWrapper(UIAElementInfo(h)).descendants(control_type=kind) if e.is_visible()]


def signature(h, rect, *, hit_target=None):
    _, _, width, height = gui.GetClientRect(h)
    l, t, r, b = rect
    require(0 <= l < r <= width and 0 <= t < b <= height, 'Crop outside control')
    # Qt can return a solid white PrintWindow bitmap. Read only the visible, owned patch.
    x, y = gui.ClientToScreen(h, (l, t))
    width, height = r - l, b - t
    require(all(gui.WindowFromPoint((x + dx, y + dy)) == (hit_target or h) for dx in (0, width // 2, width - 1)
                for dy in (0, height // 2, height - 1)), 'Obscured patch')
    dc = gui.GetDC(0)
    src = win32ui.CreateDCFromHandle(dc)
    mem, bmp = src.CreateCompatibleDC(), win32ui.CreateBitmap()
    try:
        bmp.CreateCompatibleBitmap(src, width, height)
        mem.SelectObject(bmp)
        mem.BitBlt((0, 0), (width, height), src, (x, y), C.SRCCOPY)
        bits = bmp.GetBitmapBits(True)
        require(len(bits) == width * height * 4, 'Expected 32-bit display')
        rgb = bytearray()
        for i in range(0, len(bits), 4):
            rgb.extend((bits[i + 2], bits[i + 1], bits[i]))
        return sha256(rgb).hexdigest()[:24]
    finally:
        mem.DeleteDC()
        src.DeleteDC()
        gui.ReleaseDC(0, dc)
        gui.DeleteObject(bmp.GetHandle())


class Desktop:
    def __enter__(self):
        self.lock = win32event.CreateMutex(None, False, r'Local\HMI-AI-SixLamp')
        require(api.GetLastError() != 183, 'Another writer is active')
        medium(os.getpid())
        normal_desktop()
        self.engineering_exits = {}
        self.stamp = input_stamp()
        require((api.GetTickCount() - self.stamp) % 2**32 >= 10000, 'PC must be idle for ten seconds')
        require(not editors(), 'Close EasyBuilder Pro before starting')
        return self

    def __exit__(self, *_):
        self.lock.Close()

    def wait(self, fn, state, seconds=6):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            require(input_stamp() == self.stamp, 'Operator input detected; stopped')
            result = fn()
            if result:
                return result
            time.sleep(.08)
        raise TimeoutError(state)

    def owns(self, q):
        return q and self.proc.poll() is None and win32process.GetWindowThreadProcessId(q)[1] == self.proc.pid

    def focused(self, h):
        fg = gui.GetForegroundWindow()
        if fg == h:
            return True
        # Close can leave focus on the invisible owned updater until the first property opens.
        return (h in (self.main, self.wizard) and fg == self.dismissed and self.owns(fg) and not gui.IsWindowVisible(fg)
                and gui.GetWindowText(fg) == 'Software Update')

    def modals(self):
        dialogs = []
        def collect(q, _):
            if self.owns(q) and gui.IsWindowVisible(q) and gui.GetClassName(q) == '#32770':
                dialogs.append(q)
        gui.EnumWindows(collect, None)
        return dialogs

    def startup(self):
        self.dismissed = None
        # The update notice can arrive after the wizard has already accepted New.
        deadline = time.monotonic() + (10 if self.wizard else 4)
        while time.monotonic() < deadline:
            require(input_stamp() == self.stamp, 'Operator input detected; stopped')
            dialogs = [h for h in self.modals() if h != self.wizard]
            if dialogs:
                h = unique(dialogs, 'startup dialog')
                require(gui.GetWindowText(h) == 'Software Update', 'Unexpected startup dialog')
                buttons = self.wait(lambda: elements(h, 'Button'), 'Software Update controls')
                require(sorted(b.element_info.name for b in buttons) == ['Close', 'Download Now'], 'Unexpected update controls')
                close = next(b for b in buttons if b.element_info.name == 'Close')
                require(close.element_info.process_id == self.proc.pid and close.is_enabled(), 'Unknown Close control')
                fg = gui.GetForegroundWindow()
                require(fg in (self.wizard or self.main, h), 'Startup focus changed')
                self.guard(fg, fg)
                close.invoke()
                self.wait(lambda: not gui.IsWindowVisible(h), 'Update dismissal')
                self.dismissed = h
                return
            time.sleep(.1)

    def guard(self, h, q):
        normal_desktop()
        require(self.owns(h) and self.owns(q) and editors() == [self.proc.pid], 'Editor ownership changed')
        require(self.focused(h) and gui.GetAncestor(q, 2) == h and gui.IsWindowVisible(q)
                and gui.IsWindowEnabled(q) and gui.IsWindowEnabled(h), 'Focus, control or modal changed')
        # Selecting a tree item removes the space before the closing bracket until Save.
        require(gui.GetWindowText(self.main).replace('*', '') in (self.title, self.title.replace(' ]', ']'))
                and USER.GetDpiForWindow(h) == 96,
                'Unexpected project, version or scaling')
        require(input_stamp() == self.stamp, 'Operator input detected; stopped')

    def dialog(self, title):
        def ready():
            h = gui.GetForegroundWindow()
            if self.owns(h) and gui.GetWindowText(h) == title and gui.GetClassName(h) == '#32770' and gui.IsWindowEnabled(h):
                return h
        return self.wait(ready, title)

    def home(self):
        self.wait(lambda: self.focused(self.main) and gui.IsWindowEnabled(self.main) and not self.modals(), 'Editor focus')
        self.guard(self.main, self.main)

    def open(self, project=None):
        normal_desktop()
        require(not editors() and input_stamp() == self.stamp, 'Editor already open or operator input')
        self.title = TITLE if project else VERSION
        self.wizard = None
        command = [str(EXE), str(project)] if project else [str(EXE)]
        self.proc = subprocess.Popen(command, cwd=EXE.parent, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pid = self.proc.pid
        handle = medium(pid)
        path = ct.create_unicode_buffer(2048)
        require(ct.windll.kernel32.QueryFullProcessImageNameW(ct.c_void_p(int(handle)), 0, path, ct.byref(ct.c_uint(2048)))
                and Path(path.value) == EXE and win32ts.ProcessIdToSessionId(pid) == win32ts.ProcessIdToSessionId(os.getpid()),
                'Unexpected executable or session')

        def loaded():
            require(self.proc.poll() is None, 'Editor exited')
            h = gui.FindWindow('EasyBuilderPro', self.title)
            return h if self.owns(h) and gui.IsWindowVisible(h) else None
        self.main = self.wait(loaded, 'Open English EasyBuilder Pro 6.10.01.371s', 18)
        if not project:
            self.wizard = self.wait(lambda: next((h for h in self.modals() if not gui.GetWindowText(h)), None),
                                    'New/Open dialog')
        self.startup()
        if self.wizard:
            self.new_project()
        self.home()
        self.ribbon = unique((q for q in children(self.main) if gui.GetClassName(q) == QT
                              and gui.GetClassName(gui.GetParent(q)).startswith('EBRibbonBar:')), 'Ribbon')
        self.canvas = unique((q for q in controls(self.main, 59665) if gui.GetClassName(q) == 'AfxFrameOrView140u'), 'Canvas')
        # Client messages exclude the two 17 px scrollbars.
        self.wait(lambda: gui.GetClientRect(self.canvas) == (0, 0, 1418, 835)
                  and gui.GetWindowRect(self.canvas)[:2] == gui.ClientToScreen(self.canvas, (0, 0))
                  and gui.GetClientRect(self.ribbon) == (0, 0, 1920, 122), 'Expected maximized 1920x1080 layout')

    def wizard_control(self, kind, name):
        return unique((e for e in elements(self.wizard, kind) if e.element_info.name == name
                       and e.element_info.process_id == self.proc.pid and e.is_enabled()), name)

    def wizard_click(self, kind, name):
        h = self.wizard
        previous = None

        def ready():
            nonlocal previous
            require(self.modals() == [h], 'Unexpected wizard dialog')
            self.guard(h, h)
            r = self.wizard_control(kind, name).rectangle()
            left, top, right, bottom = gui.GetWindowRect(h)
            bounds = (r.left, r.top, r.right, r.bottom)
            stable = previous == bounds
            previous = bounds
            if stable and left <= r.left < r.right <= right and top <= r.top < r.bottom <= bottom:
                return ((r.left + r.right) // 2, (r.top + r.bottom) // 2)

        pt = self.wait(ready, f'Waiting for stable wizard control: {name}')
        q = gui.WindowFromPoint(pt)
        require(q and gui.GetClassName(q) == QT and gui.GetAncestor(q, 2) == h,
                f'Expected Qt wizard at {name} {pt}, got {gui.GetClassName(q) if q else "no window"}')
        self.point(h, q, *gui.ScreenToClient(q, pt))

    def new_project(self):
        self.wizard_click('TabItem', 'New')
        self.wait(lambda: elements(self.wizard, 'RadioButton'), 'New project settings')
        self.wizard_click('TreeItem', 'cMT3071')
        template = 'Use template (template_800x480.cmtp)'
        self.wait(lambda: any(e.element_info.name == template for e in elements(self.wizard, 'CheckBox')), '800x480')
        if not self.wizard_control('RadioButton', 'Landscape').iface_selection_item.CurrentIsSelected:
            self.wizard_click('RadioButton', 'Landscape')
        if self.wizard_control('CheckBox', template).iface_toggle.CurrentToggleState:
            self.wizard_click('CheckBox', template)
        self.wait(lambda: self.wizard_control('CheckBox', template).iface_toggle.CurrentToggleState == 0
                  and self.wizard_control('RadioButton', 'Landscape').iface_selection_item.CurrentIsSelected,
                  'Blank landscape project')
        self.wizard_control('Text', 'cMT3071')
        self.wizard_click('Button', 'OK Enter')
        h = self.dialog('System Parameter Settings')
        self.wizard = None
        self.title = NEW_TITLE
        devices = self.wait(lambda: elements(h, 'TreeItem'), 'Device list')
        require([e.element_info.name for e in devices] ==
                ['Local HMI', 'Local HMI', 'Local', 'cMT3071 (800 x 480)', '-', '-', '1'], 'Expected only Local HMI')
        self.button(h, 1, 'OK')

    def save_blank(self, project):
        self.command('Save')
        h = self.dialog('Save As')
        # The breadcrumb toolbar also has ID 1001 in the Windows file dialog.
        entries = self.wait(lambda: [e for e in elements(h, 'Edit') if e.element_info.name == 'File name:'],
                            'File name field')
        entry = unique(entries, 'File name')
        q = entry.element_info.handle
        require(q in controls(h, 1001) and gui.GetClassName(q) == 'Edit' and
                gui.GetClassName(gui.GetParent(q)) == 'ComboBox' and entry.has_keyboard_focus() and text(q) == 'EBProject1',
                'Unexpected Save As selection')
        self.guard(h, q)
        gui.SendMessage(q, C.EM_SETSEL, 0, -1)
        USER.SendMessageW(q, C.EM_REPLACESEL, 1, ct.c_wchar_p(str(project)))
        require(entry.has_keyboard_focus() and text(q) == entry.get_value() == str(project)
                and project.parent.resolve() == project.parent and not any(project.parent.iterdir()), 'Unsafe save path')
        self.button(h, 1, 'Save')
        self.wait(lambda: gui.GetWindowText(self.main) == TITLE and project.is_file() and project.stat().st_size,
                  'Saved empty project', 12)
        self.title = TITLE
        self.home()
        return sha256(project.read_bytes()).hexdigest()

    def close(self, *, verified_project=None, source_hash=None):
        try:
            declined = self.close_window(verified_project=verified_project, source_hash=source_hash)
        finally:
            self.engineering_exits[str(self.proc.pid)] = self.proc.poll()
        require(self.proc.returncode == 0, f'Editor PID {self.proc.pid} exited with code {self.proc.returncode}')
        return declined

    def close_window(self, *, verified_project=None, source_hash=None):
        self.home()
        gui.PostMessage(self.main, C.WM_CLOSE, 0, 0)
        self.wait(lambda: self.proc.poll() is not None or self.modals(), 'Editor did not close cleanly', 12)
        declined = False
        if self.proc.poll() is None:
            require(verified_project is not None, 'Close prompt needs operator review')
            h = self.dialog('EasyBuilder Pro')
            require(self.modals() == [h] and gui.GetWindowText(self.main) in (TITLE, TITLE.replace(' ]', ']')) and
                    [text(q) for q in children(h) if gui.GetClassName(q) == 'Static' and text(q)] ==
                    ['Save changes to SixLamp?'] and
                    [(gui.GetDlgCtrlID(q), text(q)) for q in children(h) if gui.GetClassName(q) == 'Button'] ==
                    [(6, '&Yes'), (7, '&No'), (2, 'Cancel')], 'Unknown close prompt')
            require(sha256(verified_project.read_bytes()).hexdigest() == source_hash, 'Source changed during readback')
            self.button(h, 7, 'No')
            declined = True
            self.wait(lambda: self.proc.poll() is not None, 'Readback editor did not exit', 12)
        return declined

    def button(self, h, number, name):
        q = field(h, number)
        require(gui.GetClassName(q) == 'Button' and text(q).replace('&', '') == name.replace('&', ''),
                f'Unexpected button {number}, expected {name}')
        self.guard(h, q)
        gui.PostMessage(q, C.BM_CLICK, 0, 0)

    def point(self, h, q, x, y, double=False):
        require(gui.WindowFromPoint(gui.ClientToScreen(q, (x, y))) == q, 'Obscured target')
        self.guard(h, q)
        events = [C.WM_LBUTTONDOWN, C.WM_LBUTTONUP]
        if double:
            events.extend([C.WM_LBUTTONDBLCLK, C.WM_LBUTTONUP])
        for msg in events:
            require(self.owns(q) and input_stamp() == self.stamp, 'Input or target changed')
            gui.PostMessage(q, msg, 0 if msg == C.WM_LBUTTONUP else C.MK_LBUTTON, api.MAKELONG(x, y))

    def command(self, name):
        self.home()
        rect, digest = RIBBON[name]
        selected = {'Project': '3271258521bac2ff602dc38e', 'Object': '5799f7fda62e6f0d5e226f44'}
        if name in selected and signature(self.ribbon, rect) == selected[name]:
            return
        self.wait(lambda: signature(self.ribbon, rect) == digest, f'Ribbon command not recognized: {name}', 3)
        l, t, r, b = rect
        self.point(self.main, self.ribbon, (l + r) // 2, (t + b) // 2)

    def change(self, h, number, cls, value):
        q = field(h, number)
        require(gui.GetClassName(q).startswith(cls), f'Wrong editor for {number}')
        self.guard(h, q)
        USER.SendMessageW(q, C.WM_SETTEXT, 0, ct.c_wchar_p(value))
        require(text(q) == value, f'Edit rejected at {number}')

    def tab(self, h, name):
        q = field(h, 12320)
        require(gui.GetClassName(q) == 'SysTabControl32', 'Unexpected property tabs')
        tab = unique((e for e in elements(q, 'TabItem') if e.element_info.name == name), name)
        if not tab.is_selected():
            r = tab.rectangle()
            self.point(h, q, *gui.ScreenToClient(q, ((r.left + r.right) // 2, (r.top + r.bottom) // 2)))
            self.wait(tab.is_selected, name)

    def tree_items(self):
        tree = unique((q for q in children(self.main) if gui.GetClassName(q) == QT and
                       gui.GetClientRect(q) == (0, 0, 212, 855)), 'Window tree')
        names = [e.element_info.name for e in elements(tree, 'TreeItem')]
        require('10 : WINDOW_010' in names, 'Window 10 not present')
        return names

    def tree_lamps(self):
        return [n for n in self.tree_items() if 'BL_' in n]

    def select_value(self, h, number, value):
        q = field(h, number)
        require(gui.GetClassName(q) == 'ComboBox', f'Expected selector {number}')
        self.guard(h, q)
        index = USER.SendMessageW(q, C.CB_FINDSTRINGEXACT, -1, ct.c_wchar_p(value))
        require(index >= 0 and gui.SendMessage(q, C.CB_SETCURSEL, index, 0) == index, f'{value} unavailable')
        gui.SendMessage(gui.GetParent(q), C.WM_COMMAND, api.MAKELONG(number, C.CBN_SELCHANGE), q)
        require(text(q) == value, f'Selection rejected at {number}')

    def address_type(self, h, kind, group_name):
        _, top, _, bottom = gui.GetWindowRect(field(h, 2510))
        widget = unique((q for q in children(h) if gui.GetClassName(q) == QT and gui.GetClientRect(q) == (0, 0, 134, 21)
                         and top <= gui.GetWindowRect(q)[1] + 10 <= bottom), 'address type')
        group = gui.WindowFromPoint(gui.ClientToScreen(widget, (8, 10)))
        require(self.owns(widget) and self.owns(group) and gui.GetAncestor(group, 2) == h and
                gui.GetClassName(group) == 'Button' and text(group) == group_name, 'Address group changed')
        digest = {'LB': '863819576ad69507f23710cf', 'LW': '5842cdda9ac1be1cf699679c'}[kind]
        self.wait(lambda: signature(widget, (3, 4, 22, 18), hit_target=group) == digest, f'Expected {kind}', 3)

    def lamp(self, i, expected, target):
        creating = expected is None
        if creating:
            self.command('Object')
            self.command('Bit Lamp')
            h = self.dialog('New Bit Lamp/Toggle Switch')
        else:
            self.home()
            x = ORIGIN[0] + expected.get('x', 100 + 106 * i) + 34
            y = ORIGIN[1] + expected.get('y', 240) + 34
            self.wait(lambda: signature(self.canvas, (x-23, y-8, x-15, y+9)) == 'e0c333ff9aa4b07b7e334dc1',
                      f'Unrecognized lamp {i + 1}')
            self.point(self.main, self.canvas, x, y, double=True)
            h = self.dialog("Bit Lamp/Toggle Switch's Properties")
        self.wait(lambda: controls(h, 12320), 'Property tabs')
        self.tab(h, 'General')
        self.wait(lambda: controls(h, 2510), 'Address')
        if creating:
            self.change(h, 1174, 'Edit', f'Lamp {i+1:02}')
        require([text(field(h, n)) for n in (1174, 1037, 1646, 1153)] ==
                [f'Lamp {i+1:02}', 'Bit Lamp', 'Local HMI', 'None'] and
                [checked(field(h, n)) for n in (1037, 1038, 1856)] == [1, 0, 0], 'Unexpected lamp type, order or device')
        self.address_type(h, 'LB', 'Read')
        observed = {'address': 'LB' + text(field(h, 2510)), 'labels': []}
        if not creating:
            require(observed['address'] == expected['address'], 'Address mismatch')
        if target:
            self.change(h, 2510, 'Edit', target['address'][2:])
        self.tab(h, 'Label')
        self.wait(lambda: controls(h, 1272), 'Label settings')
        if creating and not checked(field(h, 1272)):
            self.button(h, 1272, 'Use label')
        self.wait(lambda: controls(h, 1283), 'Label editor')
        if creating and text(field(h, 1208)) == '1':
            self.button(h, 1665, '0')
            self.wait(lambda: text(field(h, 1208)) == '0', 'First lamp state')
        require(checked(field(h, 1272)) == 1 and text(field(h, 1208)) == '0', 'Unexpected label state')
        observed['labels'].append(text(field(h, 1283)))
        if not target and 'x' in expected:
            require(text(field(h, 1547)) == 'Arial', 'First label font mismatch')
        if target:
            if creating:
                self.select_value(h, 1547, 'Arial')
            else:
                require(observed['labels'][0] == expected['labels'][0], 'Unexpected original label')
            self.change(h, 1283, 'RichEdit20W', target['labels'][0])
            self.button(h, 1602, 'Duplicate this label to every state')
        self.button(h, 1666, '1')
        self.wait(lambda: text(field(h, 1208)) == '1', 'Second lamp state')
        observed['labels'].append(text(field(h, 1283)))
        if target:
            require(observed['labels'][1] == target['labels'][1], 'Second state label not updated')
            if creating:
                self.select_value(h, 1547, 'Arial')
            self.button(h, 1, 'OK')
        else:
            if 'x' in expected:
                require(text(field(h, 1547)) == 'Arial', 'Second label font mismatch')
                self.tab(h, 'Profile')
                self.wait(lambda: controls(h, 1050), 'Object geometry')
                for key, number in [('x', 1050), ('y', 1052), ('width', 1045), ('height', 1044)]:
                    observed[key] = int(text(field(h, number)))
            verify_lamp(expected, observed)
            self.button(h, 2, 'Cancel')
        self.home()
        if creating:
            self.point(self.main, self.canvas, ORIGIN[0] + target['x'], ORIGIN[1] + target['y'])
            row = f"[Lamp {i+1:02}] BL_{i} (LB-{target['address'][2:]})"
            self.wait(lambda: any(n.removesuffix(' (Back)') == row for n in self.tree_lamps()), 'Inserted lamp in tree')
        return observed

    def macro(self, expected, target, receipt, *, periodic=True):
        name = 'LampCycle' if periodic else 'ShowSample'
        self.command('Project')
        self.command('Macro')
        manager = self.dialog('Macro Manager')
        if expected is None:
            self.wait(lambda: controls(manager, 1012), 'New macro')
            require(not gui.IsWindowEnabled(field(manager, 3)), 'Expected no existing macro')
            self.button(manager, 1012, 'New...')
        else:
            self.wait(lambda: controls(manager, 3) and gui.IsWindowEnabled(field(manager, 3)), 'Edit macro')
            self.button(manager, 3, 'Edit')
        h = self.dialog('Work Space')
        self.wait(lambda: controls(h, 1019) and controls(h, 2728), 'Macro properties')
        if expected is None:
            require(text(field(h, 1003)) == 'macro_0' and not checked(field(h, 2728))
                    and text(field(h, 1019)) == 'macro_command main()\n\n\nend macro_command', 'Expected empty new macro')
            self.change(h, 1003, 'Edit', name)
            if periodic:
                self.button(h, 2728, 'Periodical execution')
        if periodic:
            self.wait(lambda: controls(h, 2727), 'Macro interval')
        require(text(field(h, 1003)) == name and [checked(field(h, n)) for n in (2728, 2731, 1653)] == [int(periodic), 0, 0],
                'Unexpected macro or triggers')
        source = text(field(h, 1019))
        period = int(text(field(h, 2727))) * 100 if periodic else None
        if expected:
            require(source == expected['macro'] and period == expected.get('period_ms'), 'Stored macro or interval mismatch')
        if target:
            if periodic:
                self.change(h, 2727, 'Edit', str(target['period_ms'] // 100))
            self.change(h, 1019, 'BCGPEditCtrl:', target['macro'])
            lb = field(h, 1007)
            require(gui.GetClassName(lb) == 'ListBox' and gui.SendMessage(lb, C.LB_GETCOUNT, 0, 0) == 0,
                    'Unexpected macro output before compile')
            self.button(h, 1011, 'Save && Compile')
            self.wait(lambda: gui.SendMessage(lb, C.LB_GETCOUNT, 0, 0) > 0, 'Macro compiler output')
            lines = []
            for i in range(gui.SendMessage(lb, C.LB_GETCOUNT, 0, 0)):
                require(0 <= gui.SendMessage(lb, C.LB_GETTEXTLEN, i, 0) < 1024, 'Invalid diagnostic')
                buf = ct.create_unicode_buffer(1024)
                USER.SendMessageW(lb, C.LB_GETTEXT, i, buf)
                lines.append(buf.value)
            receipt['macro_compile'] = clean_counts(lines)
        else:
            receipt['readback']['macro'] = source
            if periodic:
                receipt['readback']['period_ms'] = period
        self.button(h, 1012, 'Exit')
        self.button(self.dialog('Macro Manager'), 2, 'Exit')
        self.home()

    def compile(self, project, receipt):
        dest = project.with_suffix('.cxob')
        self.command('Compile')
        h = self.dialog('Compile')
        self.wait(lambda: controls(h, 2477), 'Full compiler')
        require(text(field(h, 1224)) == str(project) and text(field(h, 1232)) == str(dest) and not dest.exists(),
                'Compile paths do not match the fresh copy')
        fonts = field(h, 2477)
        if not checked(fonts):
            self.button(h, 2477, 'Build font files')
        self.wait(lambda: checked(fonts) == 1, 'Build font files')
        self.button(h, 1297, 'Compile')

        def output():
            if gui.IsWindowEnabled(field(h, 1)):
                lines = [e.element_info.name for q in children(h) if gui.GetClassName(q) == QT for e in elements(q, 'ListItem')]
                if any(re.search(r'\bfailed\b', line, re.I) for line in lines):
                    reason = 'Compiler reported failure'
                    if any('[Event log]' in line and 'does not support SD card' in line for line in lines):
                        reason += ': Event log SD card unsupported by this model'
                    raise RuntimeError(reason)
                if dest.is_file() and dest.stat().st_size and any(re.search(r'\bsucceeded\b', line, re.I) for line in lines):
                    return lines
        lines = self.wait(output, 'Missing fresh output or compiler success', 30)
        receipt['full_compile'] = dict(clean_counts(lines), fonts=True, path=str(dest), sha256=sha256(dest.read_bytes()).hexdigest())
        self.button(h, 1, 'Close')
        self.home()

    def finish_blank(self, wanted, receipt):
        self.command('Project')
        self.wait(lambda: signature(self.ribbon, RIBBON['Compile'][0]) == RIBBON['Compile'][1], 'Project tab')

    def read_blank(self, wanted, receipt):
        receipt['readback_lamp_count'] = len(self.tree_lamps())
        require(receipt['readback_lamp_count'] == len(wanted['lamps']), 'Reopened lamp count mismatch')

    def run(self, project, wanted, original, receipt, allow_readback_no):
        receipt['stage'] = 'launch'
        if original is None:
            receipt['stage'] = 'new cMT3071'
            self.open()
            receipt['stage'] = 'save empty window 10'
            require(not self.tree_lamps(), 'Expected a new window without lamps')
            initial = self.save_blank(project)
            receipt.update(blank_sha256=initial, template_used=False, initial_lamp_count=0)
        else:
            initial = receipt['template_sha256']
            require(sha256(project.read_bytes()).hexdigest() == initial, 'Copy changed')
            self.open(project)
        receipt['editor_pid'] = self.proc.pid
        before = project.stat().st_mtime_ns
        for i, lamp in enumerate(wanted['lamps']):
            receipt['stage'] = f'create lamp {i+1}' if original is None else f'edit lamp {i+1}'
            self.lamp(i, original['lamps'][i] if original else None, lamp)
        if original:
            receipt['stage'] = 'edit macro'
            self.macro(original, wanted, receipt)
        else:
            require(len(self.tree_lamps()) == len(wanted['lamps']), 'Unexpected Bit Lamp count')
            self.finish_blank(wanted, receipt)
        self.save_build_reopen(project, before, initial, receipt)
        receipt['readback'] = {'lamps': []}
        for i, lamp in enumerate(wanted['lamps']):
            receipt['stage'] = f'read lamp {i+1}'
            receipt['readback']['lamps'].append(self.lamp(i, lamp, None))
        if original:
            receipt['stage'] = 'read macro'
            self.macro(wanted, None, receipt)
        else:
            self.read_blank(wanted, receipt)
        receipt['stage'] = 'close verified source'
        require(receipt['readback'] == wanted, 'Incomplete or different readback')
        self.close_verified(project, receipt, allow_readback_no)

    def save_build_reopen(self, project, before, initial, receipt):
        receipt['stage'] = 'save'
        self.command('Save')
        self.wait(lambda: project.is_file() and project.stat().st_mtime_ns != before and project.stat().st_size, 'Saved copy')
        receipt['stage'] = 'full compile'
        self.compile(project, receipt)
        receipt['stage'] = 'close saved source'
        self.close()
        receipt['source_sha256'] = sha256(project.read_bytes()).hexdigest()
        require(receipt['source_sha256'] != initial, 'Source unchanged')
        receipt['stage'] = 'reopen'
        self.open(project)
        receipt['readback_pid'] = self.proc.pid

    def close_verified(self, project, receipt, allow_readback_no):
        receipt['readback_save_declined'] = self.close(
            verified_project=project if allow_readback_no else None, source_hash=receipt['source_sha256'])
