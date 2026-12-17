"""Attended SixLamp authoring. No desktop authority in the default MCP."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from . import __version__
from .server import PROTOCOL, READ_ONLY, _result
from .weintek import lamp_macro
from .weintek_cp2e import read_contract
from .weintek_industrial import EDITS, INDUSTRIAL, edit_plan, plan_industrial
from .weintek_panel import SCHEMA as PANEL_SCHEMA, plan_panel
from .weintek_process import plan_process

PIN = 'd384765d6fe9a99f6538b0804a6fd6eb0e4af31ee5cb2e0984bd7617eee51d33'
FIELDS = {
    'labels': {'type': 'array', 'items': {'type': 'string', 'pattern': '^[0-9]{2}$'},
               'minItems': 6, 'maxItems': 6, 'uniqueItems': True},
    'lb_start': {'type': 'integer', 'minimum': 100, 'maximum': 500},
    'period_ms': {'type': 'integer', 'minimum': 500, 'maximum': 3000, 'multipleOf': 100},
    'trips': {'type': 'integer', 'minimum': 1, 'maximum': 20},
}
SCHEMA = {'type': 'object', 'properties': FIELDS, 'required': list(FIELDS), 'additionalProperties': False}
PREVIEW = {'name': 'weintek_preview', 'description': 'Plan a local cMT3071 trainer. Does not open Windows.',
           'inputSchema': SCHEMA, 'annotations': READ_ONLY}
WRITE = {'name': 'weintek_write', 'description': 'Once only: edit a new SixLamp copy, compile and reopen. '
         'Requires an attended, hands-off Windows desktop. Never connects or deploys.', 'inputSchema': SCHEMA,
         'annotations': {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True}}


LAMP_FIELDS = {
    'label': FIELDS['labels']['items'],
    'lb': {'type': 'integer', 'minimum': 100, 'maximum': 505},
    'x': {'type': 'integer', 'minimum': 12, 'maximum': 720},
    'y': {'type': 'integer', 'minimum': 24, 'maximum': 399},
}
LAYOUT = {'type': 'object', 'required': ['lamps'], 'additionalProperties': False,
          'properties': {'lamps': {'type': 'array', 'minItems': 1, 'maxItems': 12,
                                   'items': {'type': 'object', 'properties': LAMP_FIELDS,
                                             'required': list(LAMP_FIELDS), 'additionalProperties': False}}}}
PREVIEW_LAMPS = {**PREVIEW, 'name': 'weintek_preview_lamps', 'inputSchema': LAYOUT,
                 'description': 'Validate 1–12 local Bit Lamps on window 10. Top-left positions in 800×480 pixels.'}
CREATE_LAMPS = {**WRITE, 'name': 'weintek_create_lamps', 'inputSchema': LAYOUT,
                'description': 'Once only: New cMT3071 project without template, create Bit Lamps, compile and '
                               'read back. Requires a hands-off Windows PC. No macro, PLC or deployment.'}


PREVIEW_PANEL = {**PREVIEW, 'name': 'weintek_preview_panel', 'inputSchema': PANEL_SCHEMA,
                 'description': 'Preview a local cMT3071 trainer. Example: Panel "Lamp sequence", 1x6, set off, 5 trips, 1000 ms.'}
CREATE_PANEL = {**WRITE, 'name': 'weintek_create_panel', 'inputSchema': PANEL_SCHEMA,
                'description': 'Create the matching preview once in a blank project. Full compile and reopen; '
                               'offline simulation only if enabled at launch. Hands-off Windows PC required.'}


EMPTY = {'type':'object', 'properties':{}, 'additionalProperties':False}
PREVIEW_CP2E = {**PREVIEW, 'name': 'weintek_preview_cp2e', 'inputSchema': EMPTY,
                'description': 'Check the pinned CP2E-E20DR-A example and preview six local indicators.'}
CREATE_CP2E = {**WRITE, 'name': 'weintek_create_cp2e', 'inputSchema': EMPTY,
               'description': 'Create the reviewed six-lamp replay once on an attended PC. No PLC access.'}
PREVIEW_PROCESS = {**PREVIEW, 'name':'weintek_preview_process', 'inputSchema':EMPTY,
                   'description':'Preview a four-window offline tank trainer with local recipes, alarm history and sampling.'}
CREATE_PROCESS = {**WRITE, 'name':'weintek_create_process', 'inputSchema':EMPTY,
                  'description':'Create and verify the previewed local tank trainer once. Hands-off Windows PC required.'}
PREFLIGHT = {**PREVIEW, 'name':'weintek_preflight', 'inputSchema':EMPTY,
             'description':'Measure Windows file version, resolution and DPI. Editor title checked separately.'}
INSPECT = {**WRITE, 'name':'weintek_inspect_copy', 'inputSchema':EMPTY,
           'description':'Open a fresh copy of the approved source. Return window 10 inventory and coverage.'}
PREVIEW_EDITS = {**PREVIEW,'name':'weintek_preview_edits','inputSchema':EDITS,
                 'description':'Plan copy-only operations against inspected IDs. Create/duplicate a separator Shape, move, resize or delete.'}
APPLY_EDITS = {**WRITE,'name':'weintek_apply_edits','inputSchema':EDITS,
               'description':'Apply the approved preview once to a fresh copy, compile and reopen. No simulation.'}
PREVIEW_INDUSTRIAL = {**PREVIEW,'name':'weintek_preview_industrial','inputSchema':INDUSTRIAL,
                      'description':'Use Create industrial panel or Buat panel industri. Edit the returned objects for a custom layout.'}
CREATE_INDUSTRIAL = {**WRITE,'name':'weintek_create_industrial','inputSchema':INDUSTRIAL,
                     'description':'Create and verify the complete local industrial panel once, optionally simulate offline.'}


def plan_lamps(args):
    if not isinstance(args, dict) or args.keys() != {'lamps'} or not isinstance(args['lamps'], list) or not 1 <= len(args['lamps']) <= 12:
        raise ValueError('Supply 1–12 local Bit Lamps')
    lamps = []
    for row in args['lamps']:
        if not isinstance(row, dict) or row.keys() != LAMP_FIELDS.keys():
            raise ValueError('Each lamp requires only label, lb, x and y')
        label = row['label']
        if not isinstance(label, str) or not re.fullmatch('[0-9]{2}', label):
            raise ValueError('Use two ASCII digits per label')
        for key in ('lb', 'x', 'y'):
            if type(row[key]) is not int or not LAMP_FIELDS[key]['minimum'] <= row[key] <= LAMP_FIELDS[key]['maximum']:
                raise ValueError(f'Invalid lamp {key}')
        address = f"LB{row['lb']}"
        x, y = row['x'], row['y']
        for other in lamps:
            if address == other['address'] or label == other['labels'][0]:
                raise ValueError('Labels and LB addresses must be unique')
            if abs(x - other['x']) < 84 and abs(y - other['y']) < 96:
                raise ValueError('Separate lamps by at least 84 px horizontally or 96 px vertically')
        lamps.append(dict(address=address, labels=[label, label], x=x, y=y, width=68, height=69))
    return {'lamps': lamps}


def plan_cp2e(folder, args):
    if args != {}:
        raise ValueError('No arguments accepted; select the CP2E source at launch')
    source = read_contract(folder)
    lamps = [dict(label=row['signal_id'].removeprefix('lamp_'), lb=int(row['local'][2:]),
                  x=100 + i * 106, y=240) for i, row in enumerate(source['bindings'])]
    period, trips = source['period_ms'], source['trips']
    return {**plan_lamps({'lamps': lamps}), 'cp2e': source, 'period_ms': period, 'trips': trips,
            'macro': lamp_macro(lamps[0]['lb'], period, trips)}


def plan(args):
    if not isinstance(args, dict) or args.keys() != FIELDS.keys():
        raise ValueError('Expected only labels, lb_start, period_ms and trips')
    labels = args['labels']
    if (not isinstance(labels, list) or len(labels) != 6 or
            not all(isinstance(s, str) and re.fullmatch('[0-9]{2}', s) for s in labels) or len(set(labels)) != 6):
        raise ValueError('Six different two-digit ASCII labels required')
    for key in ('lb_start', 'period_ms', 'trips'):
        v, spec = args[key], FIELDS[key]
        if type(v) is not int or not spec['minimum'] <= v <= spec['maximum'] or v % spec.get('multipleOf', 1):
            raise ValueError(f'Invalid {key}')
    base, ms = args['lb_start'], args['period_ms']
    return {'lamps': [{'address': f'LB{base + i}', 'labels': [s, s]} for i, s in enumerate(labels)],
            'period_ms': ms, 'macro': lamp_macro(base, ms, args['trips'])}


ORIGINAL = plan(dict(labels=['01', '02', '03', '04', '05', '06'], lb_start=100, period_ms=1000, trips=5))


def verify_lamp(wanted, observed):
    if wanted != observed:
        raise ValueError(f'Lamp mismatch at {wanted["address"]}: {observed}')


def clean_counts(lines):
    counts = re.findall(r'(\d+) error\(s\),?\s+(\d+) warning\(s\)', '\n'.join(lines), re.I)
    if counts != [('0', '0')]:
        raise ValueError(f'Missing, ambiguous or nonzero compiler counts: {counts}')
    return {'errors': 0, 'warnings': 0}


def copy_session(options, receipt, inventory=None, plan=None):
    source, root = options.project_copy, options.root
    if any(not p.is_absolute() or p.drive.startswith('\\') or '..' in p.parts or
           p.resolve(strict=True) != p for p in (source, root)):
        raise ValueError('Use canonical local paths')
    if (not root.is_dir() or not source.is_relative_to(root) or not source.is_file()
            or source.suffix.lower() != '.cmtp' or source.stat().st_size > 64*1024*1024):
        raise ValueError('Only an approved local .cmtp within the workspace')
    data = source.read_bytes()
    digest = sha256(data).hexdigest()
    if plan and plan['source_sha256'] != digest:
        raise ValueError('Source changed since inspection')
    if os.name != 'nt':
        raise ValueError('Native inspection requires Windows')
    from .weintek_industrial_editor import IndustrialEditor, preflight
    receipt['profile'] = preflight()
    if not receipt['profile']['compatible']:
        raise ValueError('Unsupported Windows profile')
    with IndustrialEditor() as editor:
        receipt['engineering_exits'] = editor.engineering_exits
        folder = Path(tempfile.mkdtemp(dir=root,prefix='edit-' if plan else 'inventory-'))
        if folder.resolve()!=folder:
            raise ValueError('Invalid destination')
        project = folder / 'SixLamp.cmtp'
        with project.open('xb') as f:
            f.write(data)
        receipt.update(stage='inspection', project=str(project), original_sha256=digest)
        editor.open(project)
        receipt['editor_pid'] = editor.proc.pid
        observed = editor.inventory(project)
        if observed['source_sha256']!=digest:
            raise ValueError('Source copy changed during inspection')
        if not plan:
            editor.finish_project()
            editor.close()
            receipt['inventory'] = observed
        else:
            if observed!=inventory:
                raise ValueError('Inventory changed since preview')
            receipt['stage'] = 'change objects'
            before = project.stat().st_mtime_ns
            editor.apply_changes(plan)
            editor.finish_project()
            editor.save_build_reopen(project,before,digest,receipt)
            receipt['stage'] = 'read edited objects'
            actual = editor.inventory(project)
            receipt['readback'] = actual
            if actual['unresolved'] or actual['objects']!=plan['objects'] or actual['source_sha256']!=receipt['source_sha256']:
                raise ValueError('Edited copy does not match preview')
            editor.finish_project()
            editor.close_verified(project,receipt,options.allow_readback_no)
        if sha256(source.read_bytes()).hexdigest()!=digest or sha256(project.read_bytes()).hexdigest()!=receipt.get('source_sha256',digest):
            raise ValueError('Fingerprint changed')
        receipt['stage'] = 'verified' if plan else 'inspected'
        return observed


def apply(options, wanted, receipt):
    root, template = options.root, options.template
    if wanted == ORIGINAL:
        raise ValueError('Identical to the template; nothing to write')
    for path in (root, template) if template else (root,):
        if (not path.is_absolute() or path.drive.startswith('\\') or '..' in path.parts or
                path.resolve(strict=True) != path):
            raise ValueError('Use canonical local paths only')
    if not root.is_dir():
        raise ValueError('Select an existing workspace directory')
    if template:
        if not template.is_relative_to(root) or template.name != 'SixLamp.cmtp':
            raise ValueError('Select a SixLamp.cmtp under the trusted workspace')
        data = template.read_bytes()
        if sha256(data).hexdigest() != PIN:
            raise ValueError('Template fingerprint mismatch')
        receipt['template_sha256'] = PIN
    if os.name != 'nt':
        raise ValueError('Native write requires Windows')
    from .weintek_editor import Desktop
    from .weintek_industrial_editor import IndustrialEditor, preflight
    receipt['profile'] = preflight()
    if not receipt['profile']['compatible']:
        raise ValueError('Unsupported Windows profile')
    if options.process:
        from .weintek_process_editor import ProcessEditor
        editor_class = ProcessEditor
    elif options.industrial:
        editor_class = IndustrialEditor
    elif options.new_panel or options.cp2e_source:
        from .weintek_panel_editor import PanelEditor
        editor_class = PanelEditor
    else:
        editor_class = Desktop
    receipt['stage'] = 'preflight'
    with editor_class() as editor:
        receipt['engineering_exits'] = editor.engineering_exits
        if options.simulate:
            from .weintek_viewer import require_idle_simulator
            require_idle_simulator()
        prefix = ('process-' if options.process else 'industrial-' if options.industrial else
                  'cp2e-' if options.cp2e_source else 'panel-' if options.new_panel else
                  'new-' if options.new_project else 'write-')
        folder = Path(tempfile.mkdtemp(dir=root, prefix=prefix))
        project = folder / 'SixLamp.cmtp'
        if folder.resolve() != folder or project.exists():
            raise ValueError('Not a fresh workspace')
        if template:
            with project.open('xb') as dest:
                dest.write(data)
        receipt['project'] = str(project)
        if options.cp2e_source:
            wanted = wanted.copy()
            receipt['cp2e'] = wanted.pop('cp2e')
        if options.process:
            editor.run_process(project,wanted,receipt,options.allow_readback_no)
        elif options.industrial:
            editor.run_industrial(project,wanted,receipt,options.allow_readback_no)
        else:
            editor.run(project, wanted, ORIGINAL if template else None, receipt, options.allow_readback_no)
        if options.simulate:
            receipt['stage'] = 'offline simulation'
            editor.simulate(project, wanted, receipt)
        receipt['stage'] = 'fingerprints'
        if options.cp2e_source and read_contract(options.cp2e_source) != receipt['cp2e']:
            raise ValueError('CP2E source changed during authoring')
        if (template and template.read_bytes() != data) or sha256(project.read_bytes()).hexdigest() != receipt['source_sha256']:
            raise ValueError('Template or saved source changed during verification')
        receipt['stage'] = 'verified_with_warning' if receipt.get('simulation', {}).get('warning') else 'verified'


class Writer:
    def __init__(self, options):
        self.options = options
        self.preview = self.inventory = None
        if options.project_copy:
            preview, write = PREVIEW_EDITS, APPLY_EDITS
            self.planner = lambda args: edit_plan(args,self.inventory)
        elif options.process:
            preview, write = PREVIEW_PROCESS, CREATE_PROCESS
            self.planner = plan_process
        elif options.industrial:
            preview, write = PREVIEW_INDUSTRIAL, CREATE_INDUSTRIAL
            self.planner = plan_industrial
        elif options.cp2e_source:
            preview, write = PREVIEW_CP2E, CREATE_CP2E
            self.planner = lambda args: plan_cp2e(options.cp2e_source, args)
        elif options.new_panel:
            preview, write = PREVIEW_PANEL, CREATE_PANEL
            self.planner = plan_panel
        elif options.new_project:
            preview, write = PREVIEW_LAMPS, CREATE_LAMPS
            self.planner = plan_lamps
        else:
            preview, write = PREVIEW, WRITE
            self.planner = plan
        self.tools = [preview, write] if options.allow_write else [preview]
        if options.project_copy:
            self.tools.append(INSPECT)
        if options.project_copy or options.process or options.industrial or options.cp2e_source or options.preflight:
            self.tools.append(PREFLIGHT)
        self.initialized = self.ready = self.spent = False

    def handle(self, msg):
        if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0' or not isinstance(msg.get('method'), str):
            return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid request'}}
        method, params = msg['method'], msg.get('params', {})
        if 'id' not in msg:
            if method == 'notifications/initialized' and self.initialized:
                self.ready = True
            return None
        reply = {'jsonrpc': '2.0', 'id': msg['id']}

        def error(code, message):
            return {**reply, 'error': {'code': code, 'message': message}}

        if type(msg['id']) not in (int, str) or not isinstance(params, dict):
            return error(-32600, 'Invalid request')
        if method == 'initialize' and not self.initialized:
            self.initialized = True
            result = {'protocolVersion': PROTOCOL, 'capabilities': {'tools': {}},
                      'serverInfo': {'name': 'weintek-writer', 'version': __version__}}
        elif method == 'ping':
            result = {}
        elif not self.ready:
            return error(-32600, 'Initialize the session first')
        elif method == 'tools/list':
            result = {'tools': self.tools}
        elif method == 'tools/call':
            if params.get('name') not in [t['name'] for t in self.tools] or params.keys() - {'name', 'arguments', '_meta'}:
                return error(-32602, 'Unknown tool or parameters')
            receipt = {'stage': 'validation'}
            try:
                if params['name'] in (INSPECT['name'],PREFLIGHT['name']):
                    if params.get('arguments',{}) != {}:
                        raise ValueError('No arguments accepted')
                    if params['name']==PREFLIGHT['name']:
                        if os.name != 'nt':
                            raise ValueError('Windows required')
                        from .weintek_industrial_editor import preflight
                        return {**reply,'result':_result(preflight())}
                    if self.inventory or self.spent:
                        raise ValueError('Inspection already consumed')
                    self.preview = None
                    self.spent = True
                    self.inventory = copy_session(self.options,receipt)
                    self.spent = False
                    return {**reply,'result':_result(receipt)}
                is_preview = params['name'] == self.tools[0]['name']
                if is_preview:
                    self.preview = None
                if not is_preview and self.spent:
                    raise ValueError('Write authorization spent')
                if not is_preview and self.options.cp2e_source:
                    self.spent = True
                wanted = self.planner(params.get('arguments', {}))
                panel = (self.options.new_panel or self.options.industrial or self.options.process
                         or self.options.cp2e_source is not None)
                if is_preview:
                    self.preview = wanted
                    result = _result({**wanted, 'offline_simulation': self.options.simulate}
                                     if panel else wanted)
                else:
                    if (panel or self.options.project_copy) and wanted != self.preview:
                        raise ValueError('A matching panel preview is required')
                    self.spent = True
                    receipt['stage'] = 'template' if self.options.template else 'workspace'
                    if self.options.project_copy:
                        copy_session(self.options, receipt, self.inventory, wanted)
                    else:
                        apply(self.options, wanted, receipt)
                    result = _result(receipt)
            except Exception as exc:  # One native failure ends the operation, never resume or repeat it.
                result = _result({**receipt, 'error': f'{type(exc).__name__}: {exc}'}, is_error=True)
        else:
            return error(-32601, 'Unknown method')
        return {**reply, 'result': result}


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--allow-write', action='store_true')
    parser.add_argument('--allow-readback-no', action='store_true',
                        help='Decline the exact SixLamp save prompt only after a matching read-only reopen')
    parser.add_argument('--root', type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--template', type=Path)
    source.add_argument('--new-project', action='store_true', help='Create Bit Lamps from a blank cMT3071 project')
    source.add_argument('--new-panel', action='store_true', help='Create a cMT3071 panel from a bounded description')
    source.add_argument('--cp2e-source', type=Path, help='Reviewed local CP2E ping-pong example directory')
    source.add_argument('--industrial', action='store_true', help='Build a local industrial trainer')
    source.add_argument('--process', action='store_true', help='Build a four-window local tank trainer')
    source.add_argument('--project-copy',type=Path,help='Inspect or edit a copy of an approved local cMT3071 source')
    parser.add_argument('--preflight',action='store_true',help='Expose the read-only Windows profile check')
    parser.add_argument('--simulate', action='store_true', help='Observe the new panel via Offline Simulation')
    options = parser.parse_args()
    if options.project_copy and not options.root:
        parser.error('--project-copy requires --root')
    panel = options.new_panel or options.industrial or options.process or options.cp2e_source is not None
    if options.simulate and not (panel and options.allow_write):
        parser.error('--simulate requires --new-panel, --industrial, --process or --cp2e-source and --allow-write')
    if options.allow_write and not (options.root and (options.template or options.new_project or panel or options.project_copy)):
        parser.error('--allow-write requires --root and a source mode')
    writer = Writer(options)
    for line in sys.stdin:
        try:
            reply = writer.handle(json.loads(line))
        except (json.JSONDecodeError, RecursionError):
            reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
        if reply is not None:
            print(json.dumps(reply), flush=True)


if __name__ == '__main__':
    main()
