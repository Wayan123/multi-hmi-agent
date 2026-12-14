"""Native UI operations limited to an owned, offline cMT project copy."""
import ctypes as ct
from hashlib import sha256
import re
import time

import win32api as api
import win32con as C
import win32gui as gui

from .weintek_editor import (EXE, ORIGIN, QT, RIBBON, USER, checked, children, controls, elements,
                             field, require, signature, text, unique)
from .weintek_industrial import OBJECTS, profile_result
from .weintek_panel_editor import PanelEditor


COMMANDS = {
    'word': ((263,36,288,64), 'dbbd9004a97beed76869d351'),
    'slider': ((524,56,564,69), '068d57d4470689174953ceca'),
    'ascii': ((691,45,718,75), '89d3a0162efefde2ca81000a'),
    'function': ((412,78,476,92), '5577e2828a36f4bb374c7af3'),
    'chart': ((742,65,770,78), '718f1b8a4f3621e7e2771f75'),
    'motion': ((784,65,838,78), '06f72421e528b4d723fd8d3f'),
    'clock': ((1215,65,1278,78), 'aec58a3983e1710fc089cd61'),
    'picture': ((145,33,191,46), '7630ce79e7d92ae71f0c2ddf'),
    'momentary': RIBBON['Set Bit'],
    'history': ((335,6,393,20), '101466275c7a1bd05c6a3424'),
    'events': ((248,32,286,65), 'f5a574e438a850810f001c94'),
    'home': ((164,7,198,20), '0186fc9851257973f17c9f28'),
    'copy': ((265,57,321,72), '73b00f65326d2a4386760132'),
}
TITLES = {'function': 'Function Key', 'ascii': 'ASCII', 'word': 'Word Lamp/Multi-State Switch',
          'momentary': 'Set Bit', 'clock': 'Date/Time', 'motion': 'Moving/Rotating Shape',
          'meter': 'Meter Display', 'bar': 'Bar Graph', 'slider': 'Slider', 'picture': 'Picture'}
COPY_TYPES = {'BL': 'Bit Lamp/Toggle Switch', 'SP': 'Shape', 'TX': 'Text/Comment',
              'TS': 'Toggle Switch/Bit Lamp', 'SB': 'Set Bit', 'NE': 'Numeric', 'ND': 'Numeric'}


def preflight():
    version = api.GetFileVersionInfo(str(EXE), r'\StringFileInfo\040904b0\FileVersion')
    return profile_result(version, api.GetSystemMetrics(0), api.GetSystemMetrics(1), USER.GetDpiForSystem())


class IndustrialEditor(PanelEditor):
    def tool(self, key):
        self.home()
        rect, expected = COMMANDS[key]
        # Qt retains a hover tint after a child menu is dismissed.
        hover = {'chart':'0547abc816206d7553d635bc', 'motion':'548b089593c7e58d7d194ab9',
                 'clock':'f8b09e8f0be6047a2a5d0537'}
        self.wait(lambda: signature(self.ribbon, rect) in (expected,hover.get(key)), 'Unrecognized command: ' + key)
        l,t,r,b = rect
        self.point(self.main, self.ribbon, (l+r)//2, (t+b)//2)

    def tree(self):
        return unique((q for q in children(self.main) if gui.GetClassName(q) == QT and
                       gui.GetClientRect(q) == (0,0,212,855)), 'window tree')

    def entries(self):
        self.home()
        tree = self.tree()
        def snapshot():
            # Multi. Copy rebuilds the Qt tree asynchronously. Never use a partial subtree.
            rows = [(a.element_info.name, a) for a in elements(tree, 'TreeItem')]
            windows = [a for name, a in rows if name == '10 : WINDOW_010']
            if windows and any(re.fullmatch(r'11(?: : .*)?', name) for name, _ in rows):
                return unique(windows, 'window 10'), rows
        root, rows = self.wait(snapshot, 'Window 10 tree')
        if not root.legacy_properties()['State'] & 0x200:
            r = root.rectangle()
            x,y = gui.ScreenToClient(tree, (r.left-11, r.mid_point().y))
            self.point(self.main, tree, x, y)
            def expanded():
                current = snapshot()
                if current and current[0].legacy_properties()['State'] & 0x200:
                    return current[1]
            rows = self.wait(expanded, 'Expanded window 10')
        found = {}
        inside = False
        for label, a in rows:
            name = label.removesuffix(' (Back)')
            if not inside:
                inside = name == '10 : WINDOW_010'
            elif re.fullmatch(r'11(?: : .*)?', name):
                return found
            else:
                m = re.fullmatch(r'(?:\[.*\] )?([A-Z]+_\d+)(?: \(([^()]+)\))?', name)
                require(m and m[1] not in found and len(found) < 40, 'Ambiguous or unsupported object tree')
                found[m[1]] = (a, m[2])
        raise RuntimeError('Incomplete window 10 tree')

    def open_item(self, key, title):
        a, address = self.entries()[key]
        r = a.rectangle()
        require(r.width() > 16 and r.height() > 0, 'Object is not visible')
        self.point(self.main, self.tree(), *gui.ScreenToClient(self.tree(), (r.left+13,r.mid_point().y)), double=True)
        h = self.dialog(title)
        self.wait(lambda: controls(h,2) and elements(h,'TabItem'), title)
        return h, address

    def page(self, h, name):
        def target():
            return unique((a for a in elements(h,'TabItem') if a.element_info.name.strip()==name), name)
        tab = target()
        if not tab.is_selected():
            r = tab.rectangle().mid_point()
            q = gui.WindowFromPoint((r.x,r.y))
            require(gui.GetClassName(q)=='SysTabControl32', 'Unexpected tab host')
            self.point(h,q,*gui.ScreenToClient(q,(r.x,r.y)))
            self.wait(lambda: target().is_selected(), 'Selected '+name)

    def inventory(self, path):
        objects, unresolved = [], []
        keys = self.entries()
        for key in keys:
            prefix = key.split('_')[0]
            if prefix not in COPY_TYPES:
                unresolved.append(key)
                continue
            h, address = self.open_item(key, COPY_TYPES[prefix]+"'s Properties")
            obj = dict(id=key)
            if address:
                self.wait(lambda: controls(h,2510),'Local address')
                kind,number = address.split('-')
                require(kind in ('LB','LW') and text(field(h,1646))=='Local HMI' and text(field(h,2510))==number,
                        'Unknown device or address')
                obj['address'] = kind + number
            if prefix == 'TX':
                content, size = text(field(h,1283)), int(text(field(h,1439)))
                require(content.isascii() and content.isprintable() and 1 <= len(content) <= 40, 'Unsupported text')
                obj.update(width=len(content)*size*4//3+6, height=size*2, estimated=True,
                           text_sha256=sha256(content.encode()).hexdigest())
            obj.update(self.profile(h, sized=prefix!='TX'))
            obj['pinned'] = bool(checked(field(h,1601)))
            self.button(h,2,'Cancel')
            self.home()
            objects.append(obj)
        return dict(source_sha256=sha256(path.read_bytes()).hexdigest(), objects=objects, unresolved=unresolved,
                    scope='window 10; text bounds estimated; not a project-wide audit')

    def select_one(self, key):
        entry = self.entries()[key][0]
        r = entry.rectangle().mid_point()
        self.point(self.main,self.tree(),*gui.ScreenToClient(self.tree(),(r.x,r.y)))
        self.wait(lambda: [k for k,(a,_) in self.entries().items() if a.is_selected()]==[key], 'Unique selection')

    def change_profile(self, obj):
        key = obj['id']
        h,_ = self.open_item(key,COPY_TYPES[key.split('_')[0]]+"'s Properties")
        old = self.profile(h, not obj.get('estimated'))
        require(not checked(field(h,1601)), 'Pinned object')
        for attr,n in [('x',1050),('y',1052),('width',1045),('height',1044)]:
            if attr in old and obj[attr]!=old[attr]:
                self.change(h,n,'Edit',str(obj[attr]))
        self.button(h,1,'OK')
        self.home()

    def apply_changes(self, plan):
        for action in plan['actions']:
            op, obj = action['op'], action['obj']
            key = obj['id']
            before = set(self.entries())
            if op == 'delete':
                self.select_one(key)
                for msg, flags in [(C.WM_KEYDOWN,1),(C.WM_KEYUP,0xc0000001)]:
                    self.guard(self.main,self.canvas)
                    gui.PostMessage(self.canvas,msg,C.VK_DELETE,flags | (api.MapVirtualKey(C.VK_DELETE,0)<<16))
                remaining = {o['id'] for o in plan['objects']}
                self.wait(lambda: set(self.entries()) == remaining, 'Unexpected inventory after deletion')
                continue
            if op == 'create':
                h = self.insert('Shape','Shape',1775)
                self.place(h,obj,key)
            if op == 'duplicate':
                self.select_one(action['source'])
                self.command('Object')
                self.tool('home')
                self.tool('copy')
                h = self.dialog('Multi. Copy')
                self.wait(lambda: controls(h,1490),'Copy quantities')
                for n,v in [(1489,'1'),(1490,'2'),(1488,'1')]:
                    self.change(h,n,'Edit',v)
                self.button(h,1,'OK')
                self.home()
            if op in ('create','duplicate'):
                self.wait(lambda: set(self.entries())==before|{key},'Exactly one inserted shape')
            self.change_profile(obj)

    def popup_click(self, popup, elem):
        p = elem.rectangle().mid_point()
        require(self.owns(popup) and gui.GetClassName(popup).startswith('Qt5QWindowPopup')
                and gui.WindowFromPoint((p.x,p.y)) == popup, 'Unexpected popup')
        x,y = gui.ScreenToClient(popup,(p.x,p.y))
        # Qt can expose menu items before it starts accepting button events.
        for msg, pause in ((C.WM_MOUSEMOVE, .18), (C.WM_LBUTTONDOWN, .09), (C.WM_LBUTTONUP, 0)):
            fg = gui.GetForegroundWindow()
            require(fg in (popup,self.main) or fg in self.modals(), 'Unexpected popup owner')
            self.guard(fg,fg)
            rect = elem.rectangle()
            require(self.owns(popup) and gui.WindowFromPoint((p.x,p.y)) == popup
                    and rect.left <= p.x < rect.right and rect.top <= p.y < rect.bottom, 'Popup item moved')
            gui.PostMessage(popup,msg,int(msg==C.WM_LBUTTONDOWN),api.MAKELONG(x,y))
            if pause:
                time.sleep(pause)

    def popup(self):
        found = []
        def visit(q,_):
            if self.owns(q) and gui.IsWindowVisible(q) and gui.GetClassName(q).startswith('Qt5QWindowPopup'):
                found.append(q)
        gui.EnumWindows(visit,None)
        return unique(found,'popup') if found else None

    def new_object(self, kind):
        self.command('Object')
        self.tool('chart' if kind in ('meter','bar') else kind)
        title = TITLES[kind]
        if kind in ('bar','meter','motion','clock'):
            popup = self.wait(self.popup, 'object menu')
            item = unique((a for a in elements(popup,'MenuItem') if a.element_info.name==title), title)
            self.popup_click(popup,item)
        h = self.dialog(title if kind in ('slider','bar') else 'New '+title)
        self.wait(lambda: controls(h,2) and elements(h,'TabItem'), title)
        return h

    def function(self, h, create):
        def combo(name):
            return unique((a for a in elements(h,'ComboBox') if a.element_info.name==name+' Down'),name)
        self.wait(lambda: elements(h,'ComboBox'), 'Function settings')
        if create:
            r = combo('Attribute').rectangle()
            pt = (r.right-9,r.mid_point().y)
            q = gui.WindowFromPoint(pt)
            self.point(h,q,*gui.ScreenToClient(q,pt))
            popup = self.wait(self.popup,'Action list')
            action = unique((a for a in elements(h,'ListItem') if a.element_info.name=='Execute macro'),'macro action')
            self.popup_click(popup,action)
        self.wait(lambda: combo('Attribute').legacy_properties()['Value']=='Execute macro', 'Manual trigger')
        require(combo('Execute macro').legacy_properties()['Value']=='[ID:000] ShowSample', 'Unexpected macro')
        require(not any(a.get_toggle_state() for a in elements(h,'CheckBox')), 'Unexpected trigger option')

    def artwork(self, h, create):
        self.wait(lambda: controls(h,1094),'Picture Library')
        if create:
            self.button(h,1094,'Picture Library...')
            manager = self.dialog('Picture Manager')
            self.wait(lambda: any(a.element_info.name=='System Background - Crystal'
                                  for a in elements(manager,'MenuItem')), 'Installed Crystal library')
            ok = unique((q for q in controls(manager,1) if gui.GetClassName(q)=='Button' and text(q)=='OK'),'Picture OK')
            self.guard(manager,ok)
            gui.PostMessage(ok,C.BM_CLICK,0,0)
            self.wait(lambda: gui.GetForegroundWindow()==h and gui.IsWindowEnabled(h),'Picture selected')
        require([text(field(h,n)) for n in (1045,1044,1529,2143)]==['280','86','9231bytes','SYSTEM'],
                'Unrecognized local picture')

    def properties_for(self, h, obj, create):
        kind = obj['kind']
        def values(expected):
            self.wait(lambda: all(controls(h,n) and text(field(h,n))==v for n,v in expected.items()),kind+' settings')
        if kind=='function':
            return self.function(h,create)
        if kind=='picture':
            return self.artwork(h,create)
        if kind=='clock':
            self.wait(lambda: controls(h,2518),'Day of week')
            if create and checked(field(h,2518)):
                self.button(h,2518,'Enable')
            values({1441:'MM/DD/YY',1442:'HH:MM:SS',1314:'Arial'})
            require([checked(field(h,n)) for n in (2517,2518,2520,2519)]==[1,0,1,0],'Clock flags')
            return
        self.wait(lambda: controls(h,2510),kind+' address')
        if kind=='ascii':
            if create and checked(field(h,1206)):
                self.button(h,1206,'Allow input')
            values({1870:'Read',1342:'1 word(s)',1110:'UTF-8 (Default)'})
            require(not any(checked(field(h,n)) for n in (1206,1204,1901)), 'ASCII byte order or input')
        host = h
        if kind=='meter':
            # The editor also exposes a second address in the hidden range configuration.
            def meter_address():
                return [q for q in controls(h,2510) if gui.GetWindowRect(q)[1]-gui.GetWindowRect(h)[1]>180]
            host = gui.GetParent(unique(self.wait(meter_address,'Meter read address'),'visible meter address'))
            limits = [a.get_value() for a in elements(h,'Edit') if a.element_info.name=='Value']
            require(limits==['0','80'],'Unexpected meter range')
        devices = controls(host,1646)
        require(devices and all(text(device)=='Local HMI' for device in devices),'External device')
        n = obj['address'][2:]
        q = field(host,2510)
        if create:
            self.guard(h,q)
            require(gui.GetClassName(q)=='Edit','Expected local address')
            USER.SendMessageW(q,C.WM_SETTEXT,0,ct.c_wchar_p(n))
        require(text(q)==n,'Register mismatch')
        if kind=='ascii':
            self.page(h,'Font')
            self.wait(lambda: controls(h,1547),'ASCII font')
            if create:
                self.select_value(h,1547,'Arial')
            values({1547:'Arial'})
        elif kind=='momentary':
            if create:
                self.select_value(h,1151,'Momentary')
            values({1151:'Momentary',1855:'Execute macro'})
            require(not checked(field(h,1855)), 'Unexpected momentary macro')
        elif kind=='word':
            values({1411:'Value',1083:'0',1209:'2'})
            require(checked(field(h,1005))==1,'Expected Word Lamp')
        elif kind=='motion':
            if create:
                self.change(h,1290,'Edit',str(obj['x']+100))
            values({1151:'X axis only',1244:'No rotate',1289:'0',1290:str(obj['x']+100),1527:'1'})
            require(not checked(field(h,1894)),'Dynamic motion limits')
        elif kind=='slider':
            if create:
                self.change(h,2231,'Edit','80')
            values({1867:'Right',1290:'1',1291:'0',2231:'80'})
            require(checked(field(h,2368))==1,'Nonconstant slider')
        elif kind=='bar':
            self.page(h,'Range')
            self.wait(lambda: controls(h,1295),'Graph limits')
            if create:
                self.change(h,1295,'Edit','80')
                if checked(field(h,1895)):
                    self.button(h,1895,'Enable')
            values({1294:'0',1295:'80'})
            require(not checked(field(h,1895)) and not checked(field(h,1896)), 'Unexpected target or alarm')

    def industrial_item(self, obj, create):
        kind = obj['kind']
        key = OBJECTS[kind][0]+'_0'
        if kind=='feedback':
            lamp = dict(address=obj['address'],labels=['PB','PB'], **{k:obj[k] for k in ('x','y','width','height')})
            observed = self.lamp(0,None if create else lamp,lamp if create else None)
            if not create:
                observed.pop('labels')
                return dict(kind=kind, **observed)
            return
        if create:
            h = self.new_object(kind)
        else:
            title = TITLES[kind] + ('' if kind in ('bar','slider') else "'s Properties")
            h, address = self.open_item(key,title)
        self.properties_for(h,obj,create)
        if create:
            self.button(h,1,'OK')
            self.home()
            self.point(self.main,self.canvas,ORIGIN[0]+obj['x'],ORIGIN[1]+obj['y'])
            self.wait(lambda: any(re.search(r'\b'+key+r'\b',s) for s in self.tree_items()),'Inserted '+kind)
        else:
            self.page(h,'Profile')
            self.wait(lambda: controls(h,1050),'Position')
            x,y,w = (int(text(field(h,n))) for n in (1050,1052,1045))
            height = w if kind=='meter' else int(text(field(h,1044)))
            # Composite charts have a separate native background and scale.
            dx,dy,want_w,want_h = {'bar': (12,12,10,201), 'slider': (10,48,301,36)}.get(
                kind,(0,0,obj['width'],obj['height']))
            require((x,y,w,height)==(obj['x']+dx,obj['y']+dy,want_w,want_h),
                    f'{kind} profile mismatch: {x},{y},{w},{height}')
            self.button(h,2,'Cancel')
            self.home()
            observed = dict(kind=kind, x=x-dx, y=y-dy, width=w, height=height)
            if address:
                observed['address'] = address.replace('-', '')
            if kind in ('bar', 'slider'):
                observed.update(width=obj['width'], height=obj['height'],
                                native_profile=dict(x=x, y=y, width=w, height=height))
            return observed

    def check_empty_log(self):
        # Visiting History/Control in a new project avoids an invalid default SD-card target.
        self.finish_project()
        self.tool('history')
        self.tool('events')
        h = self.dialog('Event (Alarm) Log')
        self.wait(lambda: controls(h,1290) and text(field(h,1290)) == '0 / 10000'
                  and text(field(h,1292)) == 'All [0]', 'Expected empty alarm log')
        self.page(h, 'History/Control')
        for number in (2849,1744):
            q = field(h,number)
            self.guard(h,q)
            require(text(q) == 'Enable' and checked(q) == 0, 'Unexpected logging or control')
        self.button(h,1,'Exit')
        self.home()

    def run_industrial(self, project, wanted, receipt, allow_no):
        self.open()
        initial = self.save_blank(project)
        receipt.update(blank_sha256=initial,template_used=False,editor_pid=self.proc.pid)
        before = project.stat().st_mtime_ns
        receipt['stage'] = 'manual macro'
        self.macro(None,wanted,receipt,periodic=False)
        for obj in wanted['objects']:
            receipt['stage'] = 'insert '+obj['kind']
            self.industrial_item(obj,True)
        for i, caption in enumerate(wanted['texts']):
            receipt['stage'] = 'label ' + caption['content']
            self.caption(i, caption, True)
        receipt['stage'] = 'check empty event log'
        self.check_empty_log()
        self.finish_project()
        self.save_build_reopen(project,before,initial,receipt)
        receipt['stage'] = 'inventory'
        entries = self.entries()
        expected = {v[0]+'_0' for v in OBJECTS.values()} | {'DS_0','DS_1','BK_0','BK_1'}
        expected.update(f'TX_{i}' for i in range(len(wanted['texts'])))
        require(set(entries)==expected, 'Unexpected saved industrial inventory')
        receipt['readback'] = {'objects': [], 'texts': []}
        for obj in wanted['objects']:
            receipt['stage'] = 'read '+obj['kind']
            address = entries[OBJECTS[obj['kind']][0]+'_0'][1]
            require((address or '').replace('-','')==obj.get('address',''),'Tree address mismatch')
            observed = self.industrial_item(obj,False)
            require(all(observed.get(k) == v for k,v in obj.items()), 'Saved industrial object differs')
            receipt['readback']['objects'].append(observed)
        for i, caption in enumerate(wanted['texts']):
            receipt['stage'] = 'read label ' + caption['content']
            receipt['readback']['texts'].append(self.caption(i, caption, False))
        receipt['stage'] = 'read manual macro'
        self.macro(wanted,None,receipt,periodic=False)
        self.close_verified(project,receipt,allow_no)

    def finish_project(self):
        self.command('Project')
        self.wait(lambda: signature(self.ribbon,RIBBON['Compile'][0])==RIBBON['Compile'][1],'Compile tab')
