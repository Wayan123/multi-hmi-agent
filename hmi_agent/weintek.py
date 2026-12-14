"""Offline cMT3071 trainer. Inputs and observations, never a binary project parser."""

def lamp_macro(lb_start, period_ms, trips):
    delay = (5000 + period_ms - 1) // period_ms
    last = delay + 10 * trips
    return f'''macro_command main()
short tick = 0, pos = 0
bool lamps[6] = {{false, false, false, false, false, false}}
GetData(tick, "Local HMI", LW, 200, 1)
if tick >= {delay} and tick <= {last} then
    pos = (tick - {delay}) % 10
    if pos > 5 then
        pos = 10 - pos
    end if
    lamps[pos] = true
end if
if tick >= 0 and tick <= {last} then
    tick = tick + 1
    SetData(tick, "Local HMI", LW, 200, 1)
end if
SetData(lamps[0], "Local HMI", LB, {lb_start}, 6)
end macro_command'''


MACRO = lamp_macro(100, 1000, 5)


def lamp_bindings():
    return [{'device': 'Local HMI', 'type': 'Bit Lamp', 'address': f'LB{i}'} for i in range(100, 106)]


def trainer():
    return {'model': 'cMT3071', 'size': [800, 480], 'window': 10, 'lamps': lamp_bindings(),
            'macro': {'name': 'LampCycle', 'period_ms': 1000, 'initial_LW200': 0,
                      'dark_start_ticks': 5, 'source': MACRO},
            'scope': 'Authoring inputs only; no native execution or PLC connection.'}


def inspect_lamps(lamps):
    keys = {'device', 'type', 'address'}
    if not isinstance(lamps, list) or len(lamps) != 6 or any(
        not isinstance(row, dict) or row.keys() != keys or
        any(not isinstance(v, str) or not 1 <= len(v) <= 32 for v in row.values()) for row in lamps
    ):
        raise ValueError('Supply six device/type/address observations in left-to-right order')
    wrong = [i for i, (actual, expected) in enumerate(zip(lamps, lamp_bindings()), 1) if actual != expected]
    return {'verdict': 'fail' if wrong else 'pass', 'incorrect_lamps': wrong,
            'scope': 'Supplied bindings only; does not open a project.'}


def check_trace(samples):
    if not isinstance(samples, list) or len(samples) != 55 or any(type(x) is not int or not 0 <= x <= 63 for x in samples):
        raise ValueError('Supply 55 integer masks (0..63): initial dark, 51 steps, three dark')
    expected = (0, 1) + (2, 4, 8, 16, 32, 16, 8, 4, 2, 1) * 5 + (0, 0, 0)
    mismatch = next(({'sample': i, 'expected': wanted, 'observed': got}
                     for i, (wanted, got) in enumerate(zip(expected, samples)) if got != wanted), None)
    return {'verdict': 'fail' if mismatch else 'pass', 'first_mismatch': mismatch,
            'scope': 'Supplied one-second observations only; not proof of simulator or hardware origin.'}
