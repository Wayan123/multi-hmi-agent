"""Native cMT3071 controls, drawn objects and independent property readback."""
import ctypes as ct
import re

import win32con as C
import win32gui as gui
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.uia_element_info import UIAElementInfo

from .weintek_editor import Desktop, ORIGIN, USER, checked, controls, field, require, text
from .weintek_viewer import simulate


class PanelEditor(Desktop):
    simulate = simulate

    def insert(self, command, name, ready):
        self.command('Object')
        self.command(command)
        h = self.dialog('New ' + name)
        self.wait(lambda: controls(h, ready), name)
        return h

    def place(self, h, spec, key):
        self.button(h, 1, 'OK')
        self.home()
        self.point(self.main, self.canvas, ORIGIN[0] + spec['x'], ORIGIN[1] + spec['y'])
        self.wait(lambda: any(row.removesuffix(' (Back)').endswith(key) for row in self.tree_items()),
                  f'Missing inserted {key}')

    def properties(self, spec, title, ready, offset=None):
        self.home()
        dx, dy = offset or (spec['width'] // 2, spec['height'] // 2)
        self.point(self.main, self.canvas, ORIGIN[0] + spec['x'] + dx, ORIGIN[1] + spec['y'] + dy, double=True)
        h = self.dialog(title + "'s Properties")
        self.wait(lambda: controls(h, ready), title)
        return h

    def profile(self, h, sized=True):
        self.tab(h, 'Profile')
        self.wait(lambda: controls(h, 1050), 'Profile coordinates')
        observed = dict(x=int(text(field(h, 1050))), y=int(text(field(h, 1052))))
        if sized:
            observed.update(width=int(text(field(h, 1045))), height=int(text(field(h, 1044))))
        return observed

    def accept_readback(self, h, expected, actual):
        require(actual == expected, f'Wrong saved properties: {actual}')
        self.button(h, 2, 'Cancel')
        self.home()
        return actual

    def shape(self, spec, create):
        if create:
            h = self.insert('Shape', 'Shape', 1775)
            require(checked(field(h, 1775)) == checked(field(h, 1776)) == 1, 'Expected framed shape')
            self.place(h, spec, 'SP_0')
        h = self.properties(spec, 'Shape', 1775, (40, 40) if create else None)
        require(checked(field(h, 1775)) == checked(field(h, 1776)) == 1, 'Shape appearance changed')
        geometry = self.profile(h)
        if create:
            require(geometry == dict(spec, width=80, height=80), 'Unexpected initial shape size')
            self.change(h, 1045, 'Edit', str(spec['width']))
            self.change(h, 1044, 'Edit', str(spec['height']))
            self.button(h, 1, 'OK')
            self.home()
        else:
            return self.accept_readback(h, spec, geometry)

    def caption(self, i, spec, create):
        if create:
            h = self.insert('Text', 'Text/Comment', 1283)
        else:
            h = self.properties(spec, 'Text/Comment', 1283, (6, spec['size'] // 2))
        require(not checked(field(h, 1274)), 'A comment is not visible text')
        if create:
            self.select_value(h, 1547, 'Arial')
            self.select_value(h, 1439, str(spec['size']))
            q = field(h, 1283)
            self.guard(h, q)
            require(gui.GetClassName(q) == 'RichEdit20W', 'Unknown text editor')
            # Text/Comment persists on focus loss, not on WM_SETTEXT alone.
            page = gui.GetParent(q)
            edit = UIAWrapper(UIAElementInfo(q))
            gui.SendMessage(page, C.WM_NEXTDLGCTL, q, 1)
            self.wait(edit.has_keyboard_focus, 'Text edit focus')
            self.guard(h, q)
            gui.SendMessage(q, C.EM_SETSEL, 0, -1)
            USER.SendMessageW(q, C.EM_REPLACESEL, 1, ct.c_wchar_p(spec['content']))
            gui.SendMessage(page, C.WM_NEXTDLGCTL, field(h, 1547), 1)
            self.wait(lambda: not edit.has_keyboard_focus() and text(q) == spec['content'], 'Text commit')
            self.place(h, spec, f'TX_{i}')
        else:
            require(text(field(h, 1547)) == 'Arial', 'Unexpected text font')
            actual = dict(content=text(field(h, 1283)), size=int(text(field(h, 1439))))
            actual.update(self.profile(h, sized=False))
            return self.accept_readback(h, spec, actual)

    def control(self, spec, create):
        mode = spec['mode']
        if mode == 'Toggle':
            command, title, key, group = 'Toggle', 'Toggle Switch/Bit Lamp', 'TS', 'Read/Write'
        elif mode.startswith('Set '):
            command, title, key, group = 'Set Bit', 'Set Bit', 'SB', 'Write'
        elif mode == 'Input':
            command, title, key, group = 'Numeric', 'Numeric', 'NE', 'Read/Write'
        else:
            command, title, key, group = 'Numeric', 'Numeric', 'ND', 'Read'
        h = self.insert(command, title, 2510) if create else self.properties(spec, title, 2510)
        numeric = command == 'Numeric'
        if numeric and create and checked(field(h, 1206)) != int(mode == 'Input'):
            self.button(h, 1206, 'Allow input')
            self.wait(lambda: text(field(h, 1870)) == group, 'Numeric input mode')
        if group == 'Read/Write':
            require(not checked(field(h, 1205)), 'Different write address')
        require(text(field(h, 1646)) == 'Local HMI', 'Nonlocal device')
        kind = 'LW' if numeric else 'LB'
        self.address_type(h, kind, group)
        if create:
            self.change(h, 1174, 'Edit', mode)
            self.change(h, 2510, 'Edit', spec['address'][2:])
        require(text(field(h, 1174)) == mode, 'Wrong control comment')
        address = kind + text(field(h, 2510))
        require(address == spec['address'], 'Unexpected control address')
        if numeric:
            selected = 'Input' if checked(field(h, 1206)) else 'Display'
            require(selected == mode, 'Wrong Allow input setting')
            self.tab(h, 'Format')
            self.wait(lambda: controls(h, 1952), 'Numeric format')
            maximum = str(spec.get('maximum', 9999))
            if create and text(field(h,1203)) != maximum:
                self.change(h,1203,'Edit',maximum)
            require([text(field(h, n)) for n in (1952, 1196, 1197, 1200, 1203)] ==
                    ['16-bit Unsigned', '4', '0', '0', maximum] and checked(field(h, 1875)) == 1
                    and not checked(field(h, 1369)), 'Unexpected format, scaling or limits')
            self.tab(h, ' Font')
            self.wait(lambda: controls(h, 1547), 'Numeric font')
            if create:
                self.select_value(h, 1547, 'Arial')
            require(text(field(h, 1547)) == 'Arial', 'Wrong numeric font')
        else:
            if command == 'Toggle':
                require([checked(field(h, n)) for n in (1038, 1037, 1856)] == [1, 0, 0], 'Wrong switch type')
            require(not checked(field(h, 1650)) and not checked(field(h, 1278)), 'Unexpected trigger')
            if create:
                self.select_value(h, 1151, mode)
            selected = text(field(h, 1151))
            require(selected == mode, 'Unexpected switch style')
        if create:
            self.place(h, spec, f'{key}_0 ({kind}-{address[2:]})')
        else:
            actual = dict(mode=selected, address=address, **self.profile(h))
            if 'maximum' in spec:
                actual['maximum'] = int(maximum)
            return self.accept_readback(h, spec, actual)

    def objects(self, wanted, receipt, create):
        prefix = 'create' if create else 'read'
        receipt['stage'] = prefix + ' separator'
        shape = self.shape(wanted['shape'], create)
        labels, controls_read = [], []
        for i, spec in enumerate(wanted['texts']):
            receipt['stage'] = f'{prefix} text {i+1}'
            labels.append(self.caption(i, spec, create))
        for spec in wanted['controls']:
            receipt['stage'] = prefix + ' ' + spec['mode']
            controls_read.append(self.control(spec, create))
        if not create:
            receipt['readback'].update(shape=shape, texts=labels, controls=controls_read)

    def finish_blank(self, wanted, receipt):
        if 'controls' in wanted:
            self.objects(wanted, receipt, True)
        receipt['stage'] = 'create LampCycle'
        self.macro(None, wanted, receipt)

    def read_blank(self, wanted, receipt):
        super().read_blank(wanted, receipt)
        if 'controls' in wanted:
            self.objects(wanted, receipt, False)
        receipt['stage'] = 'read LampCycle'
        self.macro(wanted, None, receipt)
        saved = receipt['readback']
        bounds = re.search(r'if tick >= (\d+) and tick <= (\d+) then', saved['macro'])
        saved['trips'] = (int(bounds[2]) - int(bounds[1])) // 10
