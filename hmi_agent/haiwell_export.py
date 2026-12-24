"""Generate a local six-lamp .hwExport candidate. No native project or PLC access."""
from base64 import b64encode
import csv
from hashlib import md5, sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from .backends import read_project
from .checks import check_screen
from .cp2e import read_contract

SCREEN = 'CP2E_Ping_Pong_Offline'
WIDTH, HEIGHT = 1024, 480
BG, PANEL, EDGE, TEXT, MUTED, AMBER = '#111922', '#192632', '#364655', '#F3F6F8', '#AFBDC9', '#FFC05A'
BOOLS = [f'Lamp{i:02}' for i in range(1, 7)] + ['Done']
IDS = {name: 700 + i for i, name in enumerate(BOOLS + ['Tick'])}
GROUP = 'OfflinePilotLampGroup'
TASK = Path(__file__).with_name('replay.task.js')


def plan(source, *, pc_display=False):
    contract = read_contract(source, (f'$Sim.{name}' for name in BOOLS[:-1]))
    if pc_display:
        contract['scope'] = 'Six internal read indicators only. CIO labels are not PLC bindings.'
        return dict(**contract, screen='Main_display', width=1920, height=1080,
                    task_period_ms=None, task_scheduled=False, native_verified=False,
                    tags={name: 'BOOL' for name in BOOLS[:-1]})
    return dict(**contract, screen=SCREEN, width=WIDTH, height=HEIGHT,
                task_period_ms=100, task_sha256=sha256(TASK.read_bytes()).hexdigest(),
                task_scheduled=False, native_verified=False,
                tags={name: 'USHORT' if name == 'Tick' else 'BOOL' for name in IDS})


def element(parent, tag, **children):
    node = ET.SubElement(parent, tag)
    for name, value in children.items():
        ET.SubElement(node, name).text = str(value)
    return node


def entry(parent, key, value_type, key_type='string', text=None):
    node = ET.SubElement(parent, 'SerializableDictionary')
    element(node, 'key', **{key_type: key})
    value = ET.SubElement(ET.SubElement(node, 'value'), value_type)
    value.text = text
    return value


def icon(active):
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise ValueError('The Haiwell export needs the render extra (Pillow)') from exc
    image = Image.new('RGBA', (100, 100))
    draw = ImageDraw.Draw(image)
    draw.ellipse((4, 4, 95, 95), fill='#0B1117', outline=EDGE, width=4)
    draw.ellipse((16, 16, 83, 83), fill=AMBER if active else '#465663')
    draw.rounded_rectangle((37, 30, 62, 36), radius=3, fill='#FFF1CB' if active else '#6F8191')
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    data = buffer.getvalue()
    return md5(data, usedforsecurity=False).hexdigest(), b64encode(data).decode('ascii')


def replay_header(svg, model):
    svg_rect(svg, 32, 30, 5, 73, AMBER)
    svg_text(svg, 52, 52, f'{model} / OFFLINE TRAINER', 17, AMBER, 'bold')
    svg_text(svg, 52, 95, 'Six-lamp sequence', 34, TEXT, 'bold')
    svg_text(svg, 32, 145, 'OUTPUT COMMANDS', 16, MUTED, 'bold')
    svg_text(svg, 738, 145, '5 ROUND TRIPS   /   1 s PER STEP', 15, MUTED, 'bold')
    svg_rect(svg, 32, 160, 960, 1, EDGE)


def svg_rect(doc, x, y, width, height, fill):
    ET.SubElement(doc, 'rect', {k: str(v) for k, v in dict(id=f'panel_{x}_{y}', x=x, y=y,
                                                         width=width, height=height, fill=fill).items()})


def svg_text(doc, x, y, label, size, color=TEXT, weight='normal'):
    ET.SubElement(doc, 'text', {'x': str(x), 'y': str(y), 'fill': color, 'font-size': str(size),
                                'font-family': 'Arial, sans-serif', 'font-weight': weight}).text = label


def build(wanted):
    screen, width, height = wanted['screen'], wanted['width'], wanted['height']
    pc = screen == 'Main_display'
    lamps = BOOLS[:-1] if pc else BOOLS
    project = ET.Element('HwExportModel')
    screens = element(project, 'Windows', Versions=3)
    tables = {name: ET.SubElement(screens, name) for name in (
        'DicWinAndDoc', 'DicFontUse', 'DicSym', 'DicSymPictures', 'DicSymGrpLib', 'DicSymLib', 'DicSymTxt', 'DicSymPic',
        'DicVarFunllNameAndID', 'DicVarIDAndDataType', 'DicSymVarInfo', 'DicSymbolWinIdAndWindowId')}
    model = entry(tables['DicWinAndDoc'], screen, 'WindowAndDocumentModel')
    element(model, 'Window', ID=1, Name=screen, ClassifyId=0, HwSys=0, WindowID=1, OrderId=0, IsSubWindow=0,
            Width=width, Height=height, CanvasColor=BG, Disable=0, AlwaysCache=int(not pc), DocumentId=1,
            UsingVariables=','.join(str(IDS[name]) for name in lamps), DisplayOpacity=100, FillOpacity=1)
    entry(tables['DicSymbolWinIdAndWindowId'], 1, 'int', 'int', '1')
    document = element(model, 'WindowDocument', ID=1, ClassifyId=0, HwSys=0)
    svg = ET.Element('svg', width=str(width), height=str(height), version='1.1', lngtag='en_0',
                     xmlns='http://www.w3.org/2000/svg', attrib={'xmlns:xlink': 'http://www.w3.org/1999/xlink'})
    svg_rect(svg, 0, 0, width, height, BG)
    if pc:
        svg_text(svg, 88, 170, f"{wanted['model']}    /    OFFLINE TRAINER", 32, AMBER, 'bold')
        svg_text(svg, 88, 270, 'Six pilot lamps', 76, TEXT, 'bold')
        svg_rect(svg, 88, 332, 1744, 2, EDGE)
        svg_text(svg, 88, 888, 'INTERNAL SIGNALS ONLY', 28, AMBER, 'bold')
        svg_text(svg, 88, 940, 'CIO addresses are labels. No PLC connected.', 30, MUTED)
    else:
        replay_header(svg, wanted['model'])
    states = [icon(False), icon(True)]
    group = entry(tables['DicSymGrpLib'], GROUP, 'ProjectSymbolGroupLibrary')
    for k, v in dict(ID=1, ClassifyId=0, SymbolGroupId=GROUP, GroupConfig=json.dumps({'0': 'OfflineOff', '1': 'OfflineOn'}),
                     DefaultDisplaySetting='{}', StateCount=2, SymbolType='image').items():
        ET.SubElement(group, k).text = str(v)
    for i, (digest, png) in enumerate(states, 1):
        ident = ('OfflineOff', 'OfflineOn')[i - 1]
        lib = entry(tables['DicSymLib'], ident, 'ProjectSymbolLibrary')
        picture = entry(tables['DicSymPic'], digest, 'windowDocumentPicture')
        for row, fields in [(lib, dict(ID=i, ClassifyId=0, SymbolId=ident, SymbolType='image', PicMd5=digest)),
                            (picture, dict(ID=i, ClassifyId=0, HwSys=0, PicMd5=digest, SourcePicture=png))]:
            for k, v in fields.items():
                ET.SubElement(row, k).text = str(v)
    for i, name in enumerate(lamps):
        var = IDS[name]
        full = f'$Sim.{name}'
        key = f'BitLamp_{i+1}_{i+1}'
        if pc:
            x = 88 + i * 294
            svg_rect(svg, x, 402, 274, 380, PANEL)
            svg_text(svg, x + 32, 471, f'LAMP {i+1:02}', 34, TEXT, 'bold')
            svg_text(svg, x + 32, 733, 'CIO ' + wanted['bindings'][i]['cio'], 30, MUTED)
            x, y, scale = x + 57, 510, 1.6
        elif i < 6:
            x = 32 + i * 162
            svg_rect(svg, x, 180, 150, 168, PANEL)
            svg_text(svg, x + 16, 211, f'LAMP {i+1:02}', 17, TEXT, 'bold')
            svg_text(svg, x + 16, 328, 'CIO ' + wanted['bindings'][i]['cio'], 17, MUTED)
            x, y, scale = x + 42, 224, 0.66
        else:
            svg_rect(svg, 32, 364, 960, 76, PANEL)
            svg_text(svg, 100, 396, 'CYCLE COMPLETE', 18, TEXT, 'bold')
            svg_text(svg, 100, 420, 'Lights when all five round trips are complete.', 16, MUTED)
            svg_text(svg, 784, 410, 'NO PLC CONNECTION', 15, AMBER, 'bold')
            x, y, scale = 48, 384, 0.38
        lamp = ET.SubElement(svg, 'g', {'sym-type': 'BitLamp', 'v': '0.4', 'id': f'BitLamp_{i+1}',
                                      'hwkey': key, 'RdVar': full, 'RdVar-id': str(var), 'RdVar-UseAddr': 'false',
                                      'transform': f'matrix({scale},0,0,{scale},{x},{y})', 'RvrsSt': 'false',
                                      'StCt': '2', 'Type': 'on', 'Model': 'none', 'IsOFFCtrl': 'false'})
        ET.SubElement(lamp, 'hwsymbol', {'id': key, 'defGId': 'lamp013', 'name': 'BitLamp', 'newsym': 'true'})
        ET.SubElement(ET.SubElement(ET.SubElement(ET.SubElement(lamp, 'g'), 'g', sign='state'), 'g', sign='svg'),
                                   'image', width='100', height='100', x='0', y='0', localid='si', md5file=states[0][0], newsym='true')
        state_ids = json.dumps({str(j): digest for j, (digest, _) in enumerate(states)})
        symbol = entry(tables['DicSym'], key, 'ProjectSymbol')
        for k, v in dict(ID=i+1, ClassifyId=0, Name='BitLamp', Hwkey=key, SymbolName=f'BitLamp_{i+1}',
                         WinId=1, IsSingle=0, SymbolGroupId=GROUP, DefaultGroupId='lamp013', StateCount=2,
                         SymbolStateMd5Config=state_ids, SymbolStateTextConfig='{}', IsPublicWindow=0,
                         SymbolVariableUsing=json.dumps([dict(PropName='RdVar-id', VariableID=var, IsCollection=False, VariableList=None)])).items():
            ET.SubElement(symbol, k).text = str(v)
        binding = entry(tables['DicSymVarInfo'], key, 'ArrayOfSymbolVariableInfo')
        element(binding, 'SymbolVariableInfo', PropName='RdVar-id', VariableID=var, IsCollection='false')
        entry(tables['DicVarFunllNameAndID'], full, 'int', text=str(var))
        entry(tables['DicVarIDAndDataType'], var, 'string', 'int', 'BOOL')
    ET.SubElement(document, 'Document').text = ET.tostring(svg, encoding='unicode')
    element(project, 'Tasks', ListTask='')
    element(project, 'Events', ListEventModel='')
    element(project, 'Boms', ListBom='')
    element(project, 'Reports', ListReport='')
    variables = ET.SubElement(element(project, 'VariableGroups'), 'ListVariableGroup')
    vg = ET.SubElement(variables, 'HwExportVariableGroupModel')
    element(vg, 'VariableGroup', ID=10, HwSys=0, Name='Sim', ClassifyId=0)
    varlist = ET.SubElement(vg, 'ListVariable')
    tags = StringIO()
    table = csv.writer(tags)
    table.writerow(['group', 'name', 'type', 'initial', 'retained', 'use'])
    for name, dtype in wanted['tags'].items():
        var_id = IDS[name]
        role = 'internal replay counter' if name == 'Tick' else 'indicator read; internal task write only'
        if pc:
            role = 'internal indicator read only'
        table.writerow(['Sim', name, dtype, 0, 'no', role])
        element(varlist, 'variable', ID=var_id, GroupId=10, ClassifyId=0, HwSys=0, DevId=0, Name=name,
                FullName=f'Sim.{name}', DataType=dtype, AddressReadWrite='rw', InitValue=0, SaveValue=0, Disable=0, IsInvalid=0)
    element(project, 'UserGroups', ListUserGroup='', ListUser='', DicAvatarPic='')
    element(project, 'Users', ListUser='', ListUserGroup='', DicAvatarPic='')
    ET.SubElement(project, 'EncryptCorpCode')
    ET.indent(project)
    # The standalone SVG is an illustration, not the initial state of the export.
    for i, img in enumerate(svg.findall('.//image')):
        img.set('xlink:href', 'data:image/png;base64,' + states[int(i == 2)][1])
    files = {
        f'{screen}.hwExport': ET.tostring(project, encoding='utf-8', xml_declaration=True),
        'tags.csv': tags.getvalue().encode('utf-8'),
        'preview-lamp03.svg': ET.tostring(svg, encoding='utf-8', xml_declaration=True),
    }
    if not pc:
        task = TASK.read_bytes()
        if sha256(task).hexdigest() != wanted['task_sha256']:
            raise ValueError('Task changed after preview')
        files[TASK.name] = task
    return files


def verify(path, wanted):
    project = read_project(path)
    screen, = project.screens
    layout = check_screen(screen)
    if (project.backend != 'haiwell' or screen.name != wanted['screen']
            or layout['size'] != [wanted['width'], wanted['height']]
            or layout['errors'] or layout['warnings'] or layout['unmeasured_items']):
        raise ValueError('Generated screen failed Haiwell layout checks')

    expected = [b['local'] for b in wanted['bindings']]
    if 'Done' in wanted['tags']:
        expected.append('$Sim.Done')
    lamps = sorted((i for i in screen.items if i.role != 'shape'), key=lambda i: (i.top, i.left))
    if [(i.vendor_type, i.binding) for i in lamps] != [('BitLamp', name) for name in expected]:
        raise ValueError('Unexpected control or lamp order')

    xml = ET.parse(path)
    if xml.findall('Tasks/ListTask/*') or xml.findall('Events/ListEventModel/*') or xml.findall('.//Device'):
        raise ValueError('Only local indicators and a separate task are permitted')
    variables = xml.findall('VariableGroups/ListVariableGroup/*/ListVariable/variable')
    actual = [(v.findtext('FullName'), v.findtext('DataType'), v.findtext('DevId'),
               v.findtext('InitValue'), v.findtext('SaveValue')) for v in variables]
    if actual != [('Sim.' + name, kind, '0', '0', '0') for name, kind in wanted['tags'].items()]:
        raise ValueError('Unexpected internal Sim tags')
    ids = {v.findtext('ID'): '$' + v.findtext('FullName') for v in variables}
    names = [(e.findtext('value/int'), e.findtext('key/string'))
             for e in xml.findall('Windows/DicVarFunllNameAndID/SerializableDictionary')]
    svg = ET.fromstring(xml.findtext('.//WindowDocument/Document'))
    symbols = list(svg.iterfind('.//*[@sym-type]'))
    types = [(e.findtext('key/int'), e.findtext('value/string'))
             for e in xml.findall('Windows/DicVarIDAndDataType/SerializableDictionary')]
    refs = [(s.get('hwkey'), 'RdVar-id', s.get('RdVar-id')) for s in symbols]
    mapped = [(e.findtext('key/string'), ref.findtext('PropName'), ref.findtext('VariableID'))
              for e in xml.findall('Windows/DicSymVarInfo/SerializableDictionary')
              for ref in e.findall('value/ArrayOfSymbolVariableInfo/SymbolVariableInfo')]
    symbols_table = xml.findall('Windows/DicSym/SerializableDictionary/value/ProjectSymbol')
    if len(symbols_table) != len(expected) or len({k for k, _, _ in refs}) != len(expected):
        raise ValueError('Unexpected symbol count or duplicate key')
    for row, (key, prop, var_id) in zip(symbols_table, refs, strict=True):
        usage = json.loads(row.findtext('SymbolVariableUsing') or 'null')
        if (row.findtext('Name') != 'BitLamp' or row.findtext('Hwkey') != key
                or usage != [dict(PropName=prop, VariableID=int(var_id), IsCollection=False, VariableList=None)]):
            raise ValueError('Unexpected symbol binding')
    if types != [(i, 'BOOL') for i, _ in names] or refs != mapped:
        raise ValueError('Unexpected lamp type or symbol reference')
    if (len(ids) != len(variables) or [ids.get(i) for i, _ in names] != expected
            or [(s.get('RdVar-id'), s.get('RdVar')) for s in symbols] != names
            or any(s.get('RdVar-UseAddr') != 'false' or s.get('RvrsSt') != 'false'
                   or s.get('StCt') != '2' or any(k.startswith('WrtVar') for k in s.attrib)
                   for s in symbols)):
        raise ValueError('Unexpected variable ID, physical address or write binding')
    return dict(layout=layout['verdict'], readback=expected, native_verified=False, task_scheduled=False)


def export_bundle(root, wanted):
    if (not root.is_absolute() or root.drive.startswith('\\') or root.resolve(strict=True) != root
            or not root.is_dir()):
        raise ValueError('Use an existing canonical local workspace')
    files = build(wanted)
    folder = Path(tempfile.mkdtemp(prefix='haiwell-cp2e-', dir=root))
    if folder.resolve(strict=True) != folder:
        raise ValueError('Unexpected package destination')
    hashes = {}
    for name, data in files.items():
        path = folder / name
        with path.open('xb') as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise ValueError('Generated package changed on disk')
        hashes[name] = sha256(data).hexdigest()
    checks = verify(folder / f"{wanted['screen']}.hwExport", wanted)
    return dict(folder=str(folder), sha256=hashes, contract_sha256=wanted['contract_sha256'],
                task_period_ms=wanted['task_period_ms'], **checks)
