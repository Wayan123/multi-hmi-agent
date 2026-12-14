"""Local cMT3071 object layouts. No Win32 dependencies or executable user input."""
import re


# kind: editor ID, default x/y, footprint, local address (when applicable)
OBJECTS = {
    'function': ('FK', 500, 360, 76, 40, None),
    'ascii': ('AD', 640, 150, 112, 40, 'LW323'),
    'word': ('WL', 490, 150, 98, 52, 'LW320'),
    'momentary': ('SB', 615, 365, 143, 64, 'LB330'),
    'clock': ('DC', 22, 12, 241, 50, None),
    'motion': ('MV', 490, 232, 74, 74, 'LW321'),
    'meter': ('MD', 175, 89, 200, 200, 'LW310'),
    'bar': ('BG', 42, 90, 82, 225, 'LW310'),
    'slider': ('SL', 38, 345, 321, 94, 'LW310'),
    'picture': ('GP', 465, 13, 280, 86, None),
    'feedback': ('BL', 398, 350, 68, 69, 'LB330'),
}
GEOMETRY = ('x', 'y', 'width', 'height')
INTEGER = {'type': 'integer', 'minimum': 0, 'maximum': 800}
ITEM = {'type': 'object', 'additionalProperties': False, 'required': ['kind', 'x', 'y'],
        'properties': {'kind': {'enum': list(OBJECTS)}, **dict.fromkeys(GEOMETRY, INTEGER),
                       'address': {'type': 'string', 'pattern': '^L[BW][1-5][0-9]{2}$'}}}
INDUSTRIAL = {'type': 'object', 'oneOf': [{'required': ['description']}, {'required': ['objects']}],
              'additionalProperties': False, 'properties': {
                  'description': {'type': 'string', 'maxLength': 60},
                  'objects': {'type': 'array', 'items': ITEM, 'minItems': len(OBJECTS), 'maxItems': len(OBJECTS)}}}
CHANGE = {'type': 'object', 'required': ['op'], 'additionalProperties': False, 'properties': {
    'op': {'enum': ['create', 'move', 'resize', 'duplicate', 'delete']},
    'id': {'type': 'string', 'pattern': '^[A-Z]+_[0-9]+$'}, **dict.fromkeys(GEOMETRY, INTEGER)}}
EDITS = {'type': 'object', 'required': ['changes'], 'additionalProperties': False,
         'properties': {'changes': {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': CHANGE}}}


def profile_result(version, width, height, dpi):
    values = dict(version=version, width=width, height=height, dpi=dpi)
    expected = dict(version='6.10.01', width=1920, height=1080, dpi=96)
    mismatches = {k: v for k, v in expected.items() if values[k] != v}
    return dict(measured=values, expected_if_different=mismatches, compatible=not mismatches,
                required_window_version='6.10.01.371s')


def check_layout(objects):
    boxes = []
    for obj in objects:
        x, y, w, h = (obj[k] for k in GEOMETRY)
        if any(type(n) is not int for n in (x, y, w, h)) or min(w, h) < 4 or min(x, y) < 0:
            raise ValueError('Invalid object geometry')
        if obj.get('kind') == 'motion':
            w += 100
        if x+w > 800 or y+h > 480 or any(x < r and x+w > l and y < b and y+h > t for l,t,r,b in boxes):
            raise ValueError('Outside window or overlapping objects')
        boxes.append((x, y, x+w, y+h))


def plan_industrial(args):
    if not isinstance(args, dict):
        raise ValueError('Expected an industrial panel')
    if args.keys() == {'description'}:
        s = args['description']
        if not isinstance(s, str) or len(s) > 60 or not re.fullmatch(
                r'(?:(?:buat )?panel industri|(?:create )?industrial panel)', s, re.I | re.ASCII):
            raise ValueError('Use Buat panel industri or Create industrial panel')
        items = {k: dict(kind=k, x=v[1], y=v[2]) for k, v in OBJECTS.items()}
    elif args.keys() == {'objects'} and isinstance(args['objects'], list) and len(args['objects']) == len(OBJECTS):
        items = {o['kind']: o for o in args['objects'] if isinstance(o, dict) and isinstance(o.get('kind'), str)}
        if items.keys() != OBJECTS.keys():
            raise ValueError('Require one of each industrial object including feedback')
    else:
        raise ValueError('Choose a description or one complete object list')
    words = set()
    resolved = []
    for kind, (_, _, _, w, h, default) in OBJECTS.items():
        o = items[kind]
        if not {'x', 'y'} <= o.keys() or o.keys() - ITEM['properties'].keys():
            raise ValueError('Invalid industrial fields')
        if o.get('width', w) != w or o.get('height', h) != h:
            raise ValueError('Unsupported native footprint')
        row = dict(kind=kind, x=o['x'], y=o['y'], width=w, height=h)
        if default:
            address = o.get('address', default)
            if not isinstance(address, str) or not re.fullmatch(default[:2] + r'[1-5][0-9]{2}', address):
                raise ValueError('Invalid local address')
            row['address'] = address
            if kind in ('word', 'motion', 'ascii', 'slider'):
                n = int(address[2:])
                used = {n, n+1} if kind == 'motion' else {n}
                if used & words or max(used) > 599:
                    raise ValueError('Conflicting local words')
                words.update(used)
        elif 'address' in o:
            raise ValueError('No address on this object')
        resolved.append(row)
    labels = {'function': 'Run', 'momentary': 'Hold', 'word': 'State', 'ascii': 'Text'}
    texts = [dict(x=o['x'], y=o['y']-38, size=14, content=labels[o['kind']])
             for o in resolved if o['kind'] in labels]
    check_layout(resolved + [dict(t, width=len(t['content'])*t['size']*4//3+6, height=t['size']*2)
                             for t in texts])
    a = {o['kind']: int(o['address'][2:]) for o in resolved if 'address' in o}
    if not (a['meter'] == a['slider'] == a['bar'] and a['feedback'] == a['momentary']):
        raise ValueError('Paired controls require the same local address')
    macro = f'''macro_command main()
short status = 1, distance = 100, message = 19279
SetData(status, "Local HMI", LW, {a['word']}, 1)
SetData(distance, "Local HMI", LW, {a['motion'] + 1}, 1)
SetData(message, "Local HMI", LW, {a['ascii']}, 1)
end macro_command'''
    return dict(objects=resolved, texts=texts, macro=macro)


def edit_plan(args, inventory):
    if not inventory or not isinstance(args, dict) or args.keys() != {'changes'}:
        raise ValueError('Inspect the source before requesting changes')
    changes = args['changes']
    if not isinstance(changes, list) or not 1 <= len(changes) <= 16:
        raise ValueError('Expected 1–16 changes')
    rows = {o['id']: o.copy() for o in inventory['objects']}
    if len(rows) != len(inventory['objects']) or inventory.get('unresolved'):
        raise ValueError('Ambiguous or incomplete inventory')
    actions = []
    keys = {'move': {'x', 'y'}, 'resize': {'width', 'height'}, 'duplicate': {'x', 'y'},
            'create': set(GEOMETRY), 'delete': set()}
    for change in changes:
        if not isinstance(change, dict) or not isinstance(change.get('op'), str) or change['op'] not in keys:
            raise ValueError('Invalid operation')
        op = change['op']
        if change.keys() != keys[op] | ({'op'} if op == 'create' else {'op', 'id'}):
            raise ValueError('Unexpected edit fields')
        key = change.get('id')
        if op != 'create' and (not isinstance(key, str) or key not in rows or rows[key]['pinned']):
            raise ValueError('Missing or pinned object')
        attrs = {k: change[k] for k in keys[op]}
        if op in ('duplicate', 'create'):
            if op == 'duplicate' and not key.startswith('SP_'):
                raise ValueError('Only verified separator shapes can be duplicated')
            new = next(f'SP_{i}' for i in range(65) if f'SP_{i}' not in rows)
            base = rows[key] if op == 'duplicate' else {'pinned': False}
            rows[new] = dict(base, id=new, **attrs)
            if any(type(rows[new][k]) is not int or rows[new][k] > limit for k,limit in [('x',720),('y',400)]):
                raise ValueError('No space to insert a native shape')
            actions.append(dict(op=op, source=key, obj=rows[new].copy()))
        elif op == 'delete':
            # EasyBuilder renumbers later objects of the same type immediately.
            if len(actions) + 1 != len(changes):
                raise ValueError('Delete must be last; inspect the renumbered copy before further edits')
            removed = rows.pop(key)
            prefix, index = key.split('_')
            renamed = {}
            for current in rows:
                family, number = current.split('_')
                if family == prefix and int(number) > int(index):
                    renamed[current] = f'{prefix}_{int(number)-1}'
            rows = {renamed.get(k,k): dict(v,id=renamed.get(k,k)) for k,v in rows.items()}
            actions.append(dict(op=op, obj=removed, renamed=renamed))
        else:
            if key.startswith('TX_') and op == 'resize':
                raise ValueError('Text is autosized')
            rows[key].update(attrs)
            actions.append(dict(op=op, obj=rows[key].copy()))
        check_layout(rows.values())
    if not rows or list(rows.values()) == inventory['objects']:
        raise ValueError('Empty or unchanged result')
    return dict(source_sha256=inventory['source_sha256'], actions=actions, objects=list(rows.values()))
