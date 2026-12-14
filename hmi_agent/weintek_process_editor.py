"""Native cMT3071 tank trainer, confined to the fresh project owned by this writer."""
import ctypes as ct
import gc
from threading import Thread
import time

import pythoncom
import win32api as api
import win32con as C
import win32gui as gui

from .weintek_editor import (ORIGIN, TITLE, USER, checked, children, controls, elements,
                             field, require, signature, text, unique)
from .weintek_industrial_editor import IndustrialEditor


TOOLS = {
    'sample': ((25,32,57,63), 'fd58f63efc828a8717a6c2fb'),
    'trend': ((90,32,164,44), 'a188d7ae4f2c56430b1b8274'),
    'recipe': ((545,33,568,63), 'd482d2960e39152f8aa5eab1'),
    'alarm': ((315,56,393,68), '80d5ca6532d303980eabc9da'),
    'event': ((320,77,390,89), '280c7e6f5586e7553c2b9a73'),
    'recipeview': ((593,75,625,91), '322836207a926f046301a6d9'),
    'lang': ((85,30,117,62), 'efbf77a4179f2fe1aa406852'),
}


class ProcessEditor(IndustrialEditor):
    def modal(self, title):
        h = self.dialog(title)
        # The parent and the child editor can have identical titles while animating.
        self.wait(lambda: gui.IsWindowVisible(h) and gui.IsWindowEnabled(h)
                  and (controls(h,1) or elements(h,'Button')), 'Ready '+title)
        self.guard(h,h)
        return h

    def press(self, h, name):
        buttons = [q for q in children(h) if gui.GetClassName(q)=='Button' and gui.IsWindowVisible(q)
                   and gui.IsWindowEnabled(q) and text(q).replace('&','')==name]
        if buttons:
            # Recipe Database has two controls with ID 2: New and Cancel.
            q = unique(buttons,name)
            self.guard(h,q)
            gui.PostMessage(q,C.BM_CLICK,0,0)
        else:
            button = unique((a for a in elements(h,'Button') if a.element_info.name==name and a.is_enabled()),name)
            require(button.element_info.process_id == self.proc.pid, 'Unexpected button owner')
            self.guard(h,h)
            button.invoke()
        time.sleep(.24)

    def data_tool(self, key, title):
        self.finish_project()
        if key != 'lang':
            self.tool('history')
        if key == 'events':
            self.tool(key)
        else:
            rect, expected = TOOLS[key]
            self.wait(lambda: signature(self.ribbon, rect) == expected, 'Data/History: ' + key)
            l,t,r,b = rect
            self.point(self.main, self.ribbon, (l+r)//2, (t+b)//2)
        return self.modal(title)

    def combo(self, h, old, new):
        a = unique((a for a in elements(h, 'ComboBox') if a.legacy_properties()['Value'] == old), old)
        r = a.rectangle()
        point = r.right-9, r.mid_point().y
        q = gui.WindowFromPoint(point)
        self.point(h,q,*gui.ScreenToClient(q,point))
        popup = self.wait(self.popup, 'Choice list')
        # Qt exposes rows while the popup is still animating.
        time.sleep(.4)
        item = unique((a for a in elements(h,'ListItem') if a.element_info.name == new),new)
        p = item.rectangle().mid_point()
        point = p.x, p.y

        def guard_choice():
            self.guard(h,h)
            require(self.popup() == popup and self.owns(popup)
                    and item.element_info.process_id == self.proc.pid
                    and gui.WindowFromPoint(point) == popup, 'Choice list changed')

        # Qt can highlight a row on mouse release without committing the choice.
        guard_choice()
        gui.PostMessage(popup,C.WM_MOUSEMOVE,0,api.MAKELONG(*gui.ScreenToClient(popup,point)))
        self.wait(lambda: item.is_selected() and item.has_keyboard_focus(), 'Highlight '+new)
        guard_choice()
        require(item.element_info.name == new and item.is_selected() and item.has_keyboard_focus(),
                'Choice focus changed')
        gui.PostMessage(popup,C.WM_KEYDOWN,C.VK_RETURN,1 | (api.MapVirtualKey(C.VK_RETURN,0)<<16))
        self.wait(lambda: not self.popup() and a.legacy_properties()['Value'] == new, new)

    def inline(self, h, number, value):
        def ready():
            edits = [q for q in controls(h,number) if gui.GetClassName(q)=='Edit' and gui.IsWindowVisible(q)]
            return unique(edits,'Inline edit') if edits else None
        q = self.wait(ready,'Visible inline edit')
        self.guard(h,q)
        USER.SendMessageW(q,C.WM_SETTEXT,0,ct.c_wchar_p(value))
        require(text(q)==value, 'Inline edit rejected')
        self.guard(h,q)
        gui.PostMessage(q,C.WM_KEYDOWN,C.VK_RETURN,1 | (api.MapVirtualKey(C.VK_RETURN,0)<<16))
        self.wait(lambda: not gui.IsWindowVisible(q), 'Commit inline value')

    def cell(self, h, row, column, value=None):
        name = f'Row {row}, Column {column}'
        def find():
            return unique((a for a in elements(h,'DataItem') if a.element_info.name==name),name)
        a = find()
        if value is not None:
            r = a.rectangle().mid_point()
            q = unique((q for q in children(h) if gui.GetClassName(q).startswith('BCGPGridCtrl:') and gui.IsWindowVisible(q)), 'Grid')
            # A transparent group box can be on top of the grid within this same dialog.
            require(gui.GetAncestor(gui.WindowFromPoint((r.x,r.y)),2)==h and a.element_info.process_id==self.proc.pid,
                    'Unowned cell')
            x,y = gui.ScreenToClient(q,(r.x,r.y))
            require(0 <= x < gui.GetClientRect(q)[2] and 0 <= y < gui.GetClientRect(q)[3], 'Cell not visible')
            for m in (C.WM_LBUTTONDOWN,C.WM_LBUTTONUP,C.WM_LBUTTONDBLCLK,C.WM_LBUTTONUP):
                self.guard(h,q)
                gui.PostMessage(q,m,int(m!=C.WM_LBUTTONUP),api.MAKELONG(x,y))
            time.sleep(.2)
            self.inline(h,1,value)
            require(find().legacy_properties()['Value']==value, 'Grid did not persist edit')
        return find().legacy_properties()['Value']

    def alarm(self, plan, create):
        h = self.data_tool('events','Event (Alarm) Log')
        self.page(h,'History/Control')
        if create and not checked(field(h,1744)):
            self.button(h,1744,'Enable')
            note = self.modal('Easy Builder Pro')
            require(any(a.element_info.name.startswith('Flash memory has a limited write lifespan') for a in elements(note,'Text'))
                    and not unique(elements(note,'CheckBox'),'Preference').get_toggle_state(), 'Unknown flash notice')
            self.press(note,'OK Enter')
        require([checked(field(h,n)) for n in (1744,1534,1746,2849,1025)] == [1,1,0,0,1]
                and text(field(h,1534))==plan['history'], 'Unexpected history storage or remote control')
        self.page(h,'Event')
        require(text(field(h,1292)) == ('All [0]' if create else 'All [1]'), 'Unexpected event count')
        self.button(h,4 if create else 3,'New...' if create else 'Settings...')
        self.wait(lambda: gui.GetForegroundWindow()!=h,'Event editor')
        d = self.modal('Event (Alarm) Log')
        self.page(d,'General')
        if create:
            self.change(d,2510,'Edit',plan['level'][2:])
            self.select_value(d,1797,'>')
            self.change(d,1817,'Edit',str(plan['threshold']))
        actual = [text(field(d,n)) for n in (1646,2510,1797,1817)]
        require(actual==['Local HMI','410','>','70'] and [checked(field(d,n)) for n in (1055,1611,1811,1056,1809)]==[1,1,0,0,0]
                and any(a.legacy_properties()['Value']=='LW' for a in elements(d,'ComboBox')), 'Unexpected event condition')
        self.page(d,'Message')
        if create:
            self.change(d,1283,'Edit','HIGH LEVEL')
            self.button(d,1558,'Language && Font...')
            fonts = self.modal('Language & Font')
            self.page(fonts,'Language')
            self.cell(fonts,1,3,'Arial')
            gc.collect()
            self.button(fonts,1,'OK')
            self.wait(lambda: gui.GetForegroundWindow()==d,'Event text')
        message = text(field(d,1283))
        require(message=='HIGH LEVEL' and text(field(d,1294))=='11','Unexpected message or acknowledgement')
        self.button(d,1 if create else 2,'OK' if create else 'Cancel')
        self.wait(lambda: gui.GetForegroundWindow()==h and gui.IsWindowEnabled(h),'Event log')
        self.button(h,1,'Exit')
        self.home()
        return dict(condition=actual, message=message, history=plan['history'])

    def sampler(self, plan, create):
        h = self.data_tool('sample','Data Sampling')
        require(text(field(h,1289))==('0 / 40' if create else '1 / 40'), 'Sampling count')
        self.button(h,4 if create else 3,'New...' if create else 'Settings...')
        self.wait(lambda: gui.GetForegroundWindow()!=h,'Group settings')
        d = self.modal('Data Sampling')
        if create:
            self.change(d,1174,'Edit','Tank level')
        group = text(field(d,1174))
        require(group=='Tank level' and text(field(d,1930))=='1 second(s)' and
                [checked(field(d,n)) for n in (1700,1744,1896,2092)]==[1,0,0,0], 'Unexpected sampling configuration')
        self.button(d,1357,'Settings...')
        data = self.modal('Data')
        if create:
            self.press(data,'New... Enter')
            channel = self.modal('Channel')
            self.change(channel,2510,'Edit',plan['level'][2:])
            self.combo(channel,'16-bit BCD','16-bit Unsigned')
            self.press(channel,'OK Enter')
        self.wait(lambda: gui.GetForegroundWindow()==data and elements(data,'DataItem'), 'Sampling row')
        values = [a.element_info.name.strip() for a in elements(data,'DataItem')]
        require(values==['1','16-bit Unsigned','LW-410','16-bit Unsigned','1 word(s)'] and
                any(a.legacy_properties()['Value']=='Local HMI' for a in elements(data,'ComboBox')), 'Nonlocal or mismatched sampling channel')
        gc.collect()
        self.press(data,'Exit')
        self.button(d,1 if create else 2,'OK' if create else 'Cancel')
        self.wait(lambda: gui.GetForegroundWindow()==h and gui.IsWindowEnabled(h),'Sampling list')
        self.button(h,2,'Exit')
        self.home()
        return dict(group=group,channel=values,interval_ms=1000)

    def recipes(self, plan, create):
        h = self.data_tool('recipe','Recipe Database')
        self.page(h,'Definition')
        if create:
            require(not elements(h,'ListItem'), 'Expected no existing definitions')
            self.press(h,'New')
            self.inline(h,0,'TankLevels')
            self.wait(lambda: any(a.element_info.name=='1. TankLevels' for a in elements(h,'ListItem')), 'Recipe name')
            self.button(h,5,'New')
            self.wait(lambda: elements(h,'DataItem'), 'Recipe item')
            self.cell(h,1,1,'Level')
            self.cell(h,1,2,'16-bit Unsigned')
        require([a.element_info.name for a in elements(h,'ListItem')]==['1. TankLevels'] and
                [self.cell(h,1,i) for i in (1,2,3)]==['Level','16-bit Unsigned','1'], 'Recipe definition mismatch')
        # Release the grid's accessibility objects before the tab destroys them.
        gc.collect()
        self.page(h,'Data')
        if create:
            for i,value in enumerate(plan['recipes'],1):
                self.button(h,4,'New')
                self.wait(lambda: len(elements(h,'DataItem'))==i,'Inserted recipe row')
                self.cell(h,i,1,str(value))
        rows = [int(a.legacy_properties()['Value']) for a in elements(h,'DataItem')]
        require(rows==plan['recipes'] and [a.element_info.name for a in elements(h,'ListItem')]==['TankLevels (3)'], 'Recipe records differ')
        gc.collect()
        self.press(h,'OK' if create else 'Cancel')
        self.home()
        return rows

    def window_row(self, label):
        return unique((a for a in elements(self.tree(),'TreeItem') if a.element_info.name==label),label)

    def new_window(self, n):
        tree = self.tree()
        point = self.window_row(str(n)).rectangle().mid_point()
        x,y = gui.ScreenToClient(tree,(point.x,point.y))
        require(gui.WindowFromPoint((point.x,point.y))==tree,'Obscured window tree')
        for m in (C.WM_RBUTTONDOWN,C.WM_RBUTTONUP):
            self.guard(self.main,tree)
            gui.PostMessage(tree,m,C.MK_RBUTTON if m==C.WM_RBUTTONDOWN else 0,api.MAKELONG(x,y))
        popup = self.wait(self.popup,'Window menu')
        require(self.window_row(str(n)).is_selected(),'Wrong new window target')
        # This Qt menu dismisses itself on posted clicks. UIA Invoke blocks
        # until Window Settings closes; do not share wrappers across threads.
        def invoke_new():
            item = unique((a for a in elements(popup,'MenuItem') if a.is_enabled()),'New window')
            require(item.element_info.name=='New' and item.element_info.process_id==self.proc.pid
                    and self.owns(popup),'Unexpected window menu')
            self.guard(self.main,tree)
            item.iface_invoke.Invoke()

        completed = []
        def invoke():
            pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
            try:
                invoke_new()
                completed.append(True)
            finally:
                pythoncom.CoUninitialize()

        worker = Thread(target=invoke,daemon=True)
        worker.start()
        h = self.modal('Window Settings')
        require([text(field(h,i)) for i in (1329,1045,1044)]==[f'Window_{n:03}','800','480'],
                'Unexpected window number or resolution')
        self.button(h,1,'OK')
        worker.join(5)
        require(not worker.is_alive() and completed,'Window creation did not return')
        self.home()

    def switch(self,n):
        self.home()
        name = 'WINDOW_010' if n==10 else f'Window_{n:03}'
        label = f'{n} : {name}'
        tree = self.tree()
        row = self.window_row(label)
        r = row.rectangle()
        self.point(self.main,tree,*gui.ScreenToClient(tree,(r.left+39,r.mid_point().y)),double=True)
        self.title = TITLE.split('[')[0] + f'[{n} - {name} ]'
        self.wait(lambda: gui.GetWindowText(self.main).replace('*','') in (self.title,self.title.replace(' ]',']')),
                  'Active window '+label)
        self.home()
        def canvas():
            return next((q for q in controls(self.main,59665) if gui.GetClassName(q)=='AfxFrameOrView140u'
                         and gui.GetClientRect(q)==(0,0,1418,835)
                         and gui.WindowFromPoint(gui.ClientToScreen(q,(310,178)))==q), None)
        self.canvas = self.wait(canvas,'Foreground drawing surface')
        self.window_label = label

    def item(self,key):
        tree = self.tree()
        root = self.window_row(self.window_label)
        if not root.legacy_properties()['State'] & 0x200:
            r = root.rectangle()
            self.point(self.main,tree,*gui.ScreenToClient(tree,(r.left-11,r.mid_point().y)))
            self.wait(lambda: self.window_row(self.window_label).legacy_properties()['State'] & 0x200,'Expanded tree')
        inside = False
        found = []
        for row in elements(tree,'TreeItem'):
            name = row.element_info.name
            if name == self.window_label:
                inside = True
            elif inside and name[:1].isdigit():
                break
            elif inside and name.split(' ')[0]==key:
                found.append(row)
        return unique(found,key)

    def property_dialog(self,key,title):
        r = self.item(key).rectangle()
        tree = self.tree()
        self.point(self.main,tree,*gui.ScreenToClient(tree,(r.left+20,r.mid_point().y)),double=True)
        return self.modal(title+"'s Properties")

    def drop(self,h,key,title,box):
        x,y,width,height = box
        self.press(h,'OK')
        self.home()
        self.point(self.main,self.canvas,ORIGIN[0]+x,ORIGIN[1]+y)
        time.sleep(.55)
        h = self.property_dialog(key,title)
        self.page(h,'Profile')
        require([text(field(h,i)) for i in (1050,1052)]==[str(x),str(y)],'Placement mismatch')
        self.change(h,1045,'Edit',str(width))
        self.change(h,1044,'Edit',str(height))
        self.press(h,'OK')
        self.home()

    def finish_item(self,h,key,title,box,create):
        if create:
            self.drop(h,key,title,box)
        else:
            self.page(h,'Profile')
            actual = [int(text(field(h,i))) for i in (1050,1052,1045,1044)]
            require(actual==list(box),f'{key} geometry differs: {actual}')
            self.press(h,'Cancel')
            self.home()

    def action(self,index,name,target,box,create):
        key = f'FK_{index}'
        if create:
            self.finish_project()
            h = self.new_object('function')
            time.sleep(.4)
        else:
            h = self.property_dialog(key,'Function Key')
        if target:
            destination = '10. WINDOW_010' if target==10 else f'{target}. Window_{target:03}'
            def values():
                return {a.element_info.name:a.legacy_properties()['Value'] for a in elements(h,'ComboBox')}
            current = values()
            require(current.get('Attribute Down')=='Window' and current.get('Window Down')=='Change full-screen window',
                    'Expected base window action')
            if create and current[' Down']!=destination:
                self.combo(h,current[' Down'],destination)
            require(values()[' Down']==destination,'Wrong window target')
        else:
            if create:
                self.combo(h,'Window','Execute macro')
            require({a.element_info.name:a.legacy_properties()['Value'] for a in elements(h,'ComboBox')} ==
                    {'Attribute Down':'Execute macro', 'Execute macro Down':'[ID:000] ShowSample'},
                    'Unexpected recipe action')
        require(all(not a.get_toggle_state() or a.element_info.name=='Activate after button is released'
                    for a in elements(h,'CheckBox')), 'Unexpected trigger option')
        self.page(h,'Label')
        if create:
            if not checked(field(h,1272)):
                self.button(h,1272,'Use label')
            self.wait(lambda: controls(h,1547),'Action label')
            self.select_value(h,1547,'Arial')
            self.change(h,1283,'RichEdit20W',name)
            self.button(h,1602,'Duplicate this label to every state')
            time.sleep(.2)
            self.button(h,1666,'1')
            self.wait(lambda: text(field(h,1208))=='1','Second state')
            self.select_value(h,1547,'Arial')
        require(text(field(h,1283))==name and checked(field(h,1272)), 'Wrong action label')
        self.finish_item(h,key,'Function Key',box,create)
        return dict(label=name,target=target or 'ShowSample')

    def display(self,kind,box,create):
        key,title = {'alarm':('AL_0','Alarm Display'), 'event':('ED_0','Event Display'),
                     'trend':('TD_0','Trend Display'), 'recipeview':('RV_0','Recipe View')}[kind]
        h = self.data_tool(kind,'New '+title) if create else self.property_dialog(key,title)
        if kind in ('alarm','event'):
            if create:
                if kind=='alarm' and not checked(field(h,1857)):
                    self.button(h,1857,'Enable')
                self.wait(lambda: controls(h,2510),'Acknowledgement register')
                self.change(h,2510,'Edit','411')
            require(text(field(h,1646))=='Local HMI' and text(field(h,2510))=='411' and
                    any(a.legacy_properties()['Value']=='LW' for a in elements(h,'ComboBox')),'Wrong acknowledgement')
        elif kind=='trend':
            if create:
                self.change(h,1993,'Edit','24')
            require(text(field(h,1097))=='1. Tank level' and text(field(h,1993))=='24','Unexpected trend binding')
            self.page(h,'Channel')
            require([text(field(h,n)) for n in (1297,1298)]==['0','100'] and not checked(field(h,1688)),
                    'Unexpected trend range')
        else:
            require(any(a.legacy_properties()['Value']=='TankLevels' for a in elements(h,'ComboBox')) and
                    not unique((a for a in elements(h,'CheckBox') if a.element_info.name=='Allow in-cell editing'),
                               'Recipe control').get_toggle_state(), 'Unexpected recipe list')
        if kind != 'trend':
            if kind != 'recipeview':
                self.page(h, 'Alarm' if kind == 'alarm' else 'Event Display')
            caption = unique((a for a in elements(h,'CheckBox') if a.element_info.name == 'Use caption'),
                             'Table caption')
            if create and caption.get_toggle_state():
                self.guard(h,h)
                caption.iface_toggle.Toggle()
                self.wait(lambda: not caption.get_toggle_state(), 'Hide table caption')
            require(not caption.get_toggle_state(), 'Unexpected table caption')
        if kind == 'event':
            self.page(h,'Sort')
            if create:
                self.combo(h,'Ascending','Descending')
            order = [a.legacy_properties()['Value'] for a in elements(h,'ComboBox')]
            require(order[:2]==['Time','Descending'], 'Expected most recent event first')
        self.finish_item(h,key,title,box,create)
        return key

    def fonts(self):
        h = self.data_tool('lang','Language & Font')
        self.page(h,'Font Management')
        if any(a.element_info.name=='Bahnschrift' for a in elements(h,'DataItem')):
            self.select_value(h,1064,'Bahnschrift')
            self.select_value(h,1548,'Arial')
            self.button(h,1606,'Replace')
            msg = self.modal('EasyBuilder Pro')
            require([text(q) for q in children(msg) if gui.GetClassName(q)=='Static' and text(q)]==['finished'],
                    'Unexpected font notification')
            self.button(msg,2,'OK')
            self.wait(lambda: gui.GetForegroundWindow()==h,'Fonts')
        gc.collect()
        self.button(h,1,'OK')
        self.home()

    def close_tab(self,n):
        # Tear down each secondary MDI view while the owning editor is still
        # running. Keep window 10 open throughout authoring and readback.
        frame = gui.GetParent(gui.GetParent(self.canvas))
        require(gui.GetClassName(gui.GetParent(frame))=='MDIClient'
                and text(self.canvas)==text(frame)==f'{n} - Window_{n:03}'
                and any(text(q)=='10 - WINDOW_010' for q in controls(self.main,59665)
                        if gui.GetClassName(q)=='AfxFrameOrView140u'), 'Unexpected MDI view')
        self.guard(self.main,frame)
        gui.PostMessage(frame,C.WM_CLOSE,0,0)
        self.wait(lambda:not gui.IsWindow(frame),'Close secondary tab')
        self.title = TITLE
        self.home()

    def screens(self,create,receipt):
        result = {}
        for n in (11,12,13,10):
            receipt['stage'] = f'{"Build" if create else "Inspect"} window {n}'
            if create and n!=10:
                self.new_window(n)
            self.switch(n)
            result[str(n)] = self.screen(n,create,receipt)
            if n != 10:
                self.close_tab(n)
        return result

    def screen(self,n,create,receipt):
        page = dict(texts=[],actions=[],displays=[])
        names = {10:'Tank overview',11:'Alarms and events',12:'Level trend   /   1 s',13:'Level recipes'}
        captions = [(names[n],30,12,22),('LOCAL SIMULATION',560,20,12)]
        if n==10:
            captions.extend([('Level  /  %',36,106,17),('High alarm  >  70 %',365,106,16),
                             ('Touch the value to change the level',36,231,14)])
        if n==11:
            captions.append(('Event log',30,183,12))
        if n==12:
            captions.append(('Level  /  0 to 100 %',418,413,14))
        if n==13:
            captions.extend([('Active level  /  %',455,82,15),('Select a row, then Apply',30,350,14)])
        for i,(s,x,y,size) in enumerate(captions):
            self.finish_project()
            receipt['stage'] = f'{n} label {s}'
            page['texts'].append(self.caption(i,dict(content=s,x=x,y=y,size=size),create))
        if n in (10,12,13):
            self.finish_project()
            x,y = {10:(38,154),12:(630,405),13:(458,135)}[n]
            receipt['stage'] = f'{n} level'
            spec = dict(mode='Display' if n==13 else 'Input',address='LW410',x=x,y=y,width=112,height=40)
            if n != 13:
                spec['maximum'] = 100
            page['level'] = self.control(spec,create)
        displays = {10:[('alarm',(365,150,400,175))],
                    11:[('alarm',(30,65,740,112)),('event',(30,210,740,175))],
                    12:[('trend',(30,65,740,308))],13:[('recipeview',(30,75,375,265))]}
        for kind,box in displays[n]:
            receipt['stage'] = f'{n} {kind}'
            page['displays'].append(self.display(kind,box,create))
        actions = [('Home',10,(30,404,160,54))]
        if n==10:
            actions = [(name,11+i,(30+250*i,404,210,54)) for i,name in enumerate(('Alarms','Trend','Recipes'))]
        if n==13:
            actions.append(('Apply',None,(455,230,200,64)))
        for i,(name,target,box) in enumerate(actions):
            receipt['stage'] = f'{n} {name}'
            page['actions'].append(self.action(i,name,target,box,create))
        return page

    def configure(self,plan,create,receipt):
        results = {}
        for name in ('alarm','sampler','recipes'):
            receipt['stage'] = ('Configure ' if create else 'Inspect ')+name
            results[name] = getattr(self,name)(plan,create)
        return results

    def run_process(self,project,wanted,receipt,allow_no):
        receipt['stage'] = 'new cMT3071'
        self.open()
        receipt['editor_pid'] = self.proc.pid
        initial = self.save_blank(project)
        receipt.update(blank_sha256=initial,template_used=False)
        before = project.stat().st_mtime_ns
        self.configure(wanted,True,receipt)
        receipt['stage'] = 'Apply macro'
        self.macro(None,wanted,receipt,periodic=False)
        self.screens(True,receipt)
        receipt['stage'] = 'Project fonts'
        self.fonts()
        self.finish_project()
        self.save_build_reopen(project,before,initial,receipt)
        receipt['readback'] = self.configure(wanted,False,receipt)
        receipt['readback']['windows'] = self.screens(False,receipt)
        receipt['stage'] = 'Read Apply macro'
        self.macro(wanted,None,receipt,periodic=False)
        receipt['stage'] = 'close inspected source'
        self.close_verified(project,receipt,allow_no)
