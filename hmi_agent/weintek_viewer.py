"""Observe only the local cMT Viewer launched by the owned editor."""
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time

from win32com.client import GetObject
import win32con as C
import win32event
import win32gui as gui
import win32process
import win32ts
import win32ui

from .weintek_editor import EXE, USER, editors, input_stamp, medium, normal_desktop, require, unique
from .weintek_cp2e import compare_viewer
from .weintek_panel import simulation_status, verify_trace
from .weintek_process import verify_process


VIEWER = EXE.with_name('cMTViewer.exe')
RUNTIME = EXE.with_name('com_c30.exe')
TITLE = 'cMT Viewer ( Simulation )'


def simulator_pids(image):
    name = image.name.lower()
    return [pid for _, pid, exe, _ in win32ts.WTSEnumerateProcesses(None, 1, 0)
            if exe and exe.lower() == name]


def require_idle_simulator():
    require(not simulator_pids(VIEWER) and not simulator_pids(RUNTIME),
            'Close existing cMT Viewer and simulation runtime before starting')


def running(handle):
    return win32event.WaitForSingleObject(handle, 0) == win32event.WAIT_TIMEOUT


def owned_child(editor, processes, image, parent_pid, parent_handle):
    pid = unique(editor.wait(lambda: simulator_pids(image), image.name, 30), image.name)
    handle = medium(pid, synchronize=True)
    path = ct.create_unicode_buffer(2048)
    require(ct.windll.kernel32.QueryFullProcessImageNameW(ct.c_void_p(int(handle)), 0, path, ct.byref(ct.c_uint(2048)))
            and Path(path.value) == image and created(handle) > created(parent_handle)
            and win32ts.ProcessIdToSessionId(pid) == win32ts.ProcessIdToSessionId(os.getpid()),
            'Unexpected simulator executable, start time or session')
    record = unique(processes.ExecQuery(f'SELECT ParentProcessId FROM Win32_Process WHERE ProcessId={pid}'),
                    image.name)
    require(int(record.ParentProcessId) == parent_pid and running(handle) and running(parent_handle),
            f'Unowned or exited {image.name}')
    return pid, handle


def created(handle):
    stamp = ct.c_ulonglong()
    require(ct.windll.kernel32.GetProcessTimes(ct.c_void_p(int(handle)), ct.byref(stamp),
            *[ct.byref(ct.c_ulonglong()) for _ in range(3)]), 'Missing process start time')
    return stamp.value


def sample(h, offsets, snapshot):
    dc = gui.GetWindowDC(h)
    src = win32ui.CreateDCFromHandle(dc)
    mem, bmp = src.CreateCompatibleDC(), win32ui.CreateBitmap()
    try:
        bmp.CreateCompatibleBitmap(src, 816, 519)
        mem.SelectObject(bmp)
        require(USER.PrintWindow(h, mem.GetSafeHdc(), 2), 'Viewer capture unavailable')
        data = bmp.GetBitmapBits(True)
        if offsets is None:
            if snapshot:
                bmp.SaveBitmapFile(mem, str(snapshot))
            return data
        mask = 0
        for j, i in enumerate(offsets):
            blue, green, red = data[i:i+3]
            if not (blue >= 170 and 105 <= green <= 253 and (40 <= red <= 115 or red >= 180)):
                return None
            if red >= 180:
                mask |= 1 << j
        if snapshot and mask == 1:
            bmp.SaveBitmapFile(mem, str(snapshot))
        return mask
    finally:
        mem.DeleteDC()
        src.DeleteDC()
        gui.ReleaseDC(h, dc)
        gui.DeleteObject(bmp.GetHandle())


class Interaction:
    def __init__(self, editor, h, guard, folder):
        self.editor, self.h, self.guard, self.folder = editor,h,guard,folder

    def frame(self, name=None):
        self.guard()
        return sample(self.h,None,self.folder/(name+'.bmp') if name else None)

    @staticmethod
    def rgb(frame,x,y):
        i = 4*((y+31)*816 + x+8)
        return frame[i:i+3][::-1]

    def digest(self, frame,x,y,w,h):
        return sha256(b''.join(self.rgb(frame,i,j) for j in range(y,y+h) for i in range(x,x+w))).hexdigest()[:24]

    def observe(self, fn, label, seconds=5):
        def check():
            frame = self.frame()
            if fn(frame):
                return frame
        return self.editor.wait(check, label, seconds)

    def mouse(self,x,y,sequence='du'):
        for event in sequence:
            self.guard()
            require(gui.WindowFromPoint(gui.ClientToScreen(self.h,(x,y)))==self.h, 'Obscured viewer input')
            msg = {'d':C.WM_LBUTTONDOWN,'u':C.WM_LBUTTONUP,'m':C.WM_MOUSEMOVE}[event]
            gui.PostMessage(self.h,msg,int(event!='u'),x|(y<<16))
            time.sleep(.065)

    def enter(self, number):
        for key in [*map(ord,str(number)), C.VK_RETURN]:
            self.guard()
            scan = USER.MapVirtualKeyW(key,0)<<16
            gui.PostMessage(self.h,C.WM_KEYDOWN,key,1|scan)
            gui.PostMessage(self.h,C.WM_KEYUP,key,0xc0000001|scan)
            time.sleep(.09)

    def process(self, wanted):
        # Reference crops from the English 800x480 client, excluding timestamps.
        headers = {10:'16b01fc96a73250d231f3ccd',11:'94a47d03193332dbe8d16de7',
                   12:'421f5e6f0d47c8d8973855fe',13:'173bbba38bb2f36abedd191d'}
        digits = {0:'d31ee0d431da0dbc1c735b99',20:'55dd7e3676f95f0053fa2be2',
                  50:'65b8e3395c0d83372fdae995',70:'16baddbbf36298f772d58b1b',80:'d9d4b99a21a6e1e34a61729d'}
        colors = {'active':bytes(3),'acknowledged':bytes((209,176,0)),'recovered':bytes((30,91,57))}
        blank = '2ca58544339bcbab8ebe1b9c'
        result = dict(routes=[],transfers=[],returns=[],alarms=[],trend=[])
        start = time.monotonic()

        def page(n):
            self.observe(lambda f:self.digest(f,26,8,340,41)==headers[n], f'Window {n}')

        def navigate(src,dst):
            page(src)
            self.mouse({10:100,11:128,12:370,13:620}[dst],430)
            page(dst)
            if [src,dst] not in result['routes']:
                result['routes'].append([src,dst])

        def level(n,value):
            x,y = {10:(38,154),12:(630,405),13:(458,135)}[n]
            self.observe(lambda f:self.digest(f,x+38,y+8,36,21)==digits[value],f'Window {n}: {value}%')
            return value

        def change(value):
            page(10)
            self.mouse(90,175)
            self.observe(lambda f:all(self.rgb(f,x,162)==bytes((0,0,128)) for x in (82,103)),
                         'Selected numeric input')
            self.enter(value)
            level(10,value)

        def plateau(f,value):
            # Require a new horizontal span, not a rising edge or an older sample.
            rows = {20:311,50:219,80:127}
            right = next((x for x in range(755,45,-1)
                          if any(self.rgb(f,x,y)==bytes(3) for y in rows.values())),None)
            return right and all(self.rgb(f,x,rows[value])==bytes(3) for x in range(right-14,right+1))

        def selection(f):
            return [i for i in range(3) if self.rgb(f,130,130+32*i)==bytes((74,197,243))]

        def event(f,y,color):
            # Mask the glyphs, not the alternating row backgrounds. Link the two tables
            # by trigger time so an older recovered event cannot satisfy this cycle.
            def ink(x,width):
                pixels = bytes(self.rgb(f,i,j)==color for j in range(y,y+15) for i in range(x,x+width))
                return sha256(pixels).hexdigest()[:24] if any(pixels) else None
            if ink(305,122)=='a70e765707cb02095fafa503':
                return ink(122,98)

        page(10)
        current = level(10,0)
        for row,value in enumerate(wanted['recipes']):
            if value > wanted['threshold']:
                change(wanted['threshold'])
                time.sleep(1.2)
                self.observe(lambda f:self.digest(f,505,200,122,20)==blank,'No high alarm at threshold')
                result['alarms'].append([wanted['threshold'],'normal'])
                self.frame('normal')
                change(current)
            navigate(10,13)
            before = level(13,current)
            self.observe(lambda f:len(selection(f))==1,'Recipe data loaded')
            # The numeric field paints before Recipe View restores the selected record.
            time.sleep(.6)
            self.mouse(120,130+32*row)
            self.observe(lambda f:selection(f)==[row],'Selected recipe row')
            time.sleep(.5)
            selected = level(13,current)
            self.frame(f'selected-{value}')
            self.mouse(530,260)
            current = level(13,value)
            result['transfers'].append([row,before,selected,current])
            self.frame(f'applied-{value}')
            navigate(13,10)
            result['returns'].append([current,level(10,current)])
            navigate(10,12)
            level(12,current)
            self.observe(lambda f:plateau(f,current),f'Trend plateau {current}',8)
            result['trend'].append([round(time.monotonic()-start,3),current])
            self.frame(f'trend-{value}')
            navigate(12,10)
            level(10,current)

        self.observe(lambda f:self.digest(f,505,201,122,15)=='6a68de678545566760afe3d9','High alarm on overview')
        self.frame('high')
        navigate(10,11)
        active = self.observe(lambda f:event(f,116,colors['active']),'Live high alarm')
        trigger = event(active,116,colors['active'])
        result['trigger_signature'] = trigger
        for state,color in colors.items():
            if state=='acknowledged':
                self.mouse(235,123)
            if state=='recovered':
                navigate(11,10)
                level(10,current)
                current = wanted['recipes'][0]
                change(current)
                navigate(10,11)

            def cycle(f):
                if state=='recovered':
                    live_ok = self.digest(f,305,113,122,20)==blank
                else:
                    ink = b'\xff\xff\xff' if state=='acknowledged' else color
                    live_ok = event(f,116,ink)==trigger
                return live_ok and event(f,261,color)==trigger

            self.observe(cycle,state)
            self.frame(state)
            result['alarms'].append([current,state])
        navigate(11,10)
        level(10,current)
        self.frame('overview')
        verify_process(result)
        return result

    def manual(self, wanted):
        def toggle(frame):
            return self.rgb(frame,93,359)[0] > 135
        def digits(frame,expected):
            return all(self.digest(frame,x,382,36,21)==expected for x in (478,662))
        self.observe(lambda f:not toggle(f) and digits(f,'d31ee0d431da0dbc1c735b99'),'Initial manual state')
        on = wanted['controls'][1]['mode']=='Set ON'
        if not on:
            self.mouse(103,393)
            self.observe(toggle,'Toggle on')
        self.mouse(290,393)
        self.observe(lambda f:toggle(f)==on,'Set Bit result')
        self.frame('set-bit')
        if on:
            self.mouse(103,393)
            self.observe(lambda f:not toggle(f),'Toggle off')
        before = self.frame()
        self.mouse(496,394)
        self.observe(lambda f: self.digest(f,380,215,40,45)!=self.digest(before,380,215,40,45)
                     or self.digest(f,480,384,30,16)!=self.digest(before,480,384,30,16),'Visible keypad')
        self.enter(42)
        self.observe(lambda f:digits(f,'5c59beca439c1a098b158291'),'Numeric input and monitor show 42')
        self.frame('numeric-42')
        return dict(toggle=True,set_bit=wanted['controls'][1]['mode'],numeric=42)

    def industrial(self, wanted):
        objects = {o['kind']:o for o in wanted['objects']}
        def point(key,dx,dy):
            obj = objects[key]
            return obj['x']+dx,obj['y']+dy
        def red(f,key,dx,dy):
            r,g,b = self.rgb(f,*point(key,dx,dy))
            return r>180 and g<110 and b<135
        def gauge(f,step):
            return (red(f,'bar',17,45)==(step==2) and red(f,'bar',17,165)==(step>=1)
                    and red(f,'meter',*[(73,127),(100,64),(127,127)][step])
                    and self.rgb(f,*point('slider',28+132*step,65))[0]>200)
        def motion(f,dx):
            r,g,b = self.rgb(f,*point('motion',37+dx,37))
            return r<155 and g>175 and b>205
        def held(f):
            return self.rgb(f,*point('feedback',22,19))[0]>160
        def clock(f):
            return self.digest(f,*point('clock',21,11),206,29)
        def status(f):
            return self.rgb(f,*point('word',47,23))[0]>150
        def ascii_text(f):
            return self.digest(f,*point('ascii',38,8),36,23)
        start = self.observe(lambda f:gauge(f,0) and not held(f) and not status(f) and motion(f,0)
                             and self.rgb(f,*point('picture',120,30))==bytes((48,187,239)),'Initial industrial frame',12)
        self.frame('initial')
        self.observe(lambda f:clock(f)!=clock(start),'Clock did not advance',4)
        for step in (1,2):
            self.mouse(*point('slider',28+132*(step-1),65),'d')
            self.mouse(*point('slider',28+132*step,65),'mu')
            self.observe(lambda f:gauge(f,step),'Slider and gauges')
            self.frame('gauge-'+str(step*40))
        button = point('momentary',65,30)
        self.mouse(*button,'d')
        try:
            self.observe(held,'Momentary held')
            self.frame('held')
        finally:
            self.mouse(*button,'u')
        self.observe(lambda f:not held(f),'Momentary released')
        self.mouse(*point('function',38,20))
        changed = self.observe(lambda f:status(f) and motion(f,100) and not motion(f,0)
                               and ascii_text(f)!=ascii_text(start)
                               and ascii_text(f)=='1240b3c1f119707f8910522e','Expected motion, Word Lamp and OK')
        self.frame('result')
        return dict(slider_bar_meter=[0,40,80],feedback=[False,True,False],clock_changed=True,
                    word_changed=True,movement_px=100,picture_visible=True,ascii_text='OK',ascii_crop=ascii_text(changed))


def simulate(editor, project, wanted, receipt):
    require_idle_simulator()
    data = project.read_bytes()
    require(sha256(data).hexdigest() == receipt['source_sha256'], 'Source changed before simulation')
    receipt['engineering_verified'] = True
    processes = GetObject(r'winmgmts:\\.\root\cimv2')
    folder = Path(tempfile.mkdtemp(prefix='simulation-', dir=project.parent))
    require(folder.resolve() == folder, 'Unexpected simulation destination')
    copy = folder / project.name
    with copy.open('xb') as f:
        f.write(data)
    editor.open(copy)
    editor.command('Project')
    require_idle_simulator()
    result = receipt['simulation'] = {'folder': str(folder), 'editor_pid': editor.proc.pid, 'verified': False}
    editor.command('Offline Simulation')
    host = medium(editor.proc.pid, synchronize=True)
    pid, handle = owned_child(editor, processes, VIEWER, editor.proc.pid, host)
    result['viewer_pid'] = pid
    runtime_pid, runtime = owned_child(editor, processes, RUNTIME, pid, handle)
    result['runtime_pid'] = runtime_pid

    def rendered_window():
        # The viewer publishes its title before the new top-level window is visible.
        q = gui.GetForegroundWindow()
        if (q and gui.IsWindowVisible(q) and gui.IsWindowEnabled(q) and not gui.IsIconic(q)
                and win32process.GetWindowThreadProcessId(q)[1] == pid and gui.GetWindowText(q) == TITLE
                and gui.GetClientRect(q) == (0, 0, 800, 480)):
            return q

    h = editor.wait(rendered_window, 'Visible foreground offline viewer', 12)

    def guard():
        normal_desktop()
        require(input_stamp() == editor.stamp, 'Operator input detected; stopped')
        require(editor.proc.poll() is None and rendered_window() == h and running(handle) and running(runtime),
                'Simulator identity or focus changed')
        x, y, r, b = gui.GetWindowRect(h)
        require((r-x, b-y) == (816, 519) and USER.GetDpiForWindow(h) == 96, 'Unsupported simulator geometry')

    # In the verified frame, the upper lens is 34 px right and 19 px down inside each lamp.
    offsets = [4 * ((row['y'] + 50) * 816 + row['x'] + 42) for row in wanted.get('lamps',())]
    trace, dark_since, lit = [], None, False
    start = time.monotonic()
    snapshot = folder / 'panel.bmp'
    interaction = Interaction(editor,h,guard,folder)
    try:
        while offsets and time.monotonic() - start < 16 + (10 * wanted['trips'] + 1) * wanted['period_ms'] / 1000:
            guard()
            mask = sample(h, offsets, snapshot)
            t = round(time.monotonic() - start, 4)
            if trace or mask == 0:
                trace.append([t, mask])
                require(mask is not None, 'Unrecognized rendered lamp')
                if mask:
                    lit = True
                    if mask == 1:
                        snapshot = None
                    dark_since = None
                elif lit:
                    if dark_since is None:
                        dark_since = t
                    if t - dark_since >= 3:
                        break
            time.sleep(.09)
    finally:
        if offsets:
            with (folder / 'time_mask.json').open('x', encoding='utf-8') as f:
                json.dump(trace, f)
    if offsets:
        if 'cp2e' in receipt:
            lamps = [{'type': 'Bit Lamp', 'device': 'Local HMI', 'address': row['address']}
                     for row in receipt['readback']['lamps']]
            result.update(compare_viewer(receipt['cp2e']['model_masks'], lamps, trace))
        else:
            result.update(verify_trace(trace, wanted['period_ms'], wanted['trips']))
            result['controls'] = interaction.manual(wanted)
    elif 'windows' in wanted:
        result['controls'] = interaction.process(wanted)
    else:
        result['controls'] = interaction.industrial(wanted)
    guard()
    require(simulator_pids(VIEWER) == [pid] and simulator_pids(RUNTIME) == [runtime_pid]
            and editors() == [editor.proc.pid], 'Conflicting simulator or editor')
    guard()
    gui.PostMessage(h, C.WM_CLOSE, 0, 0)

    def exited():
        for key, child in (('viewer_exit',handle), ('runtime_exit',runtime)):
            if key not in result and not running(child):
                result[key] = win32process.GetExitCodeProcess(child)
        return 'viewer_exit' in result and 'runtime_exit' in result

    editor.wait(exited, 'Timed out waiting for viewer and runtime shutdown', 12)
    require_idle_simulator()
    editor.close_window()
    result['editor_exit'] = editor.proc.returncode
    result.update(simulation_status(result['viewer_exit'], result['editor_exit'], result['runtime_exit']))
    require(sha256(copy.read_bytes()).hexdigest() == receipt['source_sha256'], 'Simulation copy changed')
    result['verified'] = True
