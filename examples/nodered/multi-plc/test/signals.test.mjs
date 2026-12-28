// Signal lists: parsing, address checks, and real reads through Node-RED from the protocol simulators.
import assert from 'node:assert/strict'
import { spawn, spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { after, test } from 'node:test'
import { parseAddress, reader } from '../drivers.mjs'
import { judge, parseEntry } from '../compare.mjs'
import { buildSignals, parseSignals } from '../signals.mjs'
import { plcs, ROOT } from '../sim/index.mjs'
import { serveFins } from '../sim/fins.mjs'
import { serveMc1e } from '../sim/mc1e.mjs'
import { serveModbus } from '../sim/modbus.mjs'
import { serveOpcua } from '../sim/opcua.mjs'
import { serveS7 } from '../sim/s7.mjs'

const require = createRequire(import.meta.url)
const { command, listed } = require('../src/alarms.js')
const { alarmState, check, problem, sample, view } = require('../src/signals.js')
const { newTrends, POINTS, record, STEP_MS, trendCsv, trendData } = require('../src/trends.js')
const { answer, lose, newPoll, refuse, tick } = require('../src/poll.js')
const plc = id => plcs.find(p => p.id === id)
const data = mkdtempSync(path.join(tmpdir(), 'hmi-signals-'))
after(() => rmSync(data, { recursive: true, force: true, maxRetries: 5 }))
const list = rows => parseSignals('signal,address,type\n' + rows.map(r => r.join(',')).join('\n'))

test('both column layouts of the PLC examples are read, with quotes and Windows line ends', () => {
  assert.deepEqual(parseSignals('\uFEFFsignal,reference,data_type,role,access\r\nMotor,Y0,bool,Output,read-only\r\n'),
    [{ name: 'Motor', address: 'Y0', type: 'BOOL', role: 'output', unit: '', description: '' }])
  assert.deepEqual(parseSignals('signal,address,type,unit,hmi_access,description\nTemp,D100,INT,°C,read-only,"Zone 1, ""left"""\n')[0],
    { name: 'Temp', address: 'D100', type: 'INT', role: '', unit: '°C', description: 'Zone 1, "left"' })
})

test('a list that cannot be trusted is refused with the reason', () => {
  assert.throws(() => parseSignals('name,type\nA,BOOL'), /no "reference" or "address" column/)
  assert.throws(() => parseSignals('signal,address,type\n'), /no signals/)
  assert.throws(() => list([['A', 'X0', 'BOOL'], ['A', 'X1', 'BOOL']]), /A is listed twice/)
  assert.throws(() => parseSignals('signal,address,type\n"A,X0,BOOL'), /not closed/)
  assert.throws(() => list(Array.from({ length: 501 }, (_, i) => [`S${i}`, `M${i}`, 'BOOL'])), /limit is 500/)
  assert.throws(() => buildSignals({ nope: [] }), /Unknown PLC: nope/)
  assert.throws(() => buildSignals({ siemens: list([['A', 'State.A', 'BOOL']]) }), /none of the signals can be read.*optimized data blocks/)
})

test('a scale turns raw values into the shown value, and marks a raw value outside its range', () => {
  const header = 'signal,address,type,unit,factor,offset,raw_min,raw_max,value_min,value_max\n'
  const cases = [ // columns after the address, then raw values with the shown value, decimals and range
    ['INT,°C,0.1,,,,,', 1, [[-235, -23.5], [0, 0], [32767, 3276.7]]],
    ['INT,°C,0.1,-40,,,,', 1, [[400, 0], [399, -0.1]]],
    ['INT,°C,,-273.15,,,,', 2, [[300, 26.85]]],
    ['REAL,bar,2,,,,,', 2, [[1.234, 2.47]]],
    ['INT,%,,,0,27648,0,100', 1, [[0, 0], [13824, 50], [27648, 100], [27649, 100, 'above'], [32767, 118.5, 'above'], [-1, 0, 'below']]],
    ['INT,bar,,,0,6000,0,1', 3, [[3001, 0.5], [3006, 0.501]]],
    ['UINT,mm,,,0,100,0,100', 0, [[42, 42]]],
    ['INT,m,,,0,1000,10,0', 2, [[1000, 0], [250, 7.5]]] // reversed
  ]
  for (const [columns, decimals, values] of cases) {
    const [signal] = parseSignals(`${header}A,D1,${columns}`)
    assert.equal(signal.scale.decimals, decimals, columns)
    for (const [raw, value, range = null] of values) {
      const state = {}
      sample(state, 'x', { s0: raw }, {}, 1)
      const [shown] = view(state, [{ id: 'x', signals: [{ ...signal, key: 's0' }] }], 1).plcs[0].signals
      assert.deepEqual([shown.value, shown.raw, shown.range], [value, raw, range], `${columns}: ${raw}`)
    }
  }
  assert.equal('scale' in parseSignals(`${header}A,D1,INT,°C,,,,,,`)[0], false)
  const refuses = (columns, reason) => assert.throws(() => parseSignals(`${header}Level,D1,${columns}`), error => error.message.startsWith('Signal Level: ') && reason.test(error.message), columns)
  refuses('INT,,,,0,27648,0,', /also needs value_max/)
  refuses('INT,,0.1,,0,27648,0,100', /not both/)
  refuses('INT,,"0,1",,,,,', /factor must be a number such as 0.1, not 0,1/)
  refuses('INT,,0,,,,,', /must not be 0/)
  refuses('INT,,,,100,0,0,100', /swap value_min/)
  refuses('INT,,,,0,100,5,5', /must differ/)
  refuses('INT,,,,0,65535,0,100', /does not fit the type INT/)
  refuses('BOOL,,0.1,,,,,', /BOOL cannot have a scale/)
  refuses('INT,0.1 degC,0.1,,,,,', /already has a factor/)
})

test('a value is shown only while its valid signal is on', () => {
  const rows = 'signal,address,type,unit,factor,valid_signal\nTemp,D100,INT,°C,0.1,Ok\nDoor,W0.02,BOOL,,,Ok\nOk,W0.01,BOOL,,,\n'
  const list = parseSignals(rows)
  const { nodes, report } = buildSignals({ omron: list })
  assert.deepEqual([report[0].signals, report[0].validated], [3, 2])
  const configs = JSON.parse(/configs = (.*)/.exec(nodes.find(n => n.name === 'Signals' && n.type === 'function').initialize)[1])
  const show = (values, refused = {}) => { const state = {}; sample(state, 'omron', values, refused, 1); return view(state, configs, 1).plcs[0].signals.map(s => [s.value, s.raw, s.invalid]) }
  assert.deepEqual(show({ s0: 215, s1: true, s2: true }), [[21.5, 215, undefined], [true, undefined, undefined], [true, undefined, undefined]])
  assert.deepEqual(show({ s0: 0, s1: true, s2: false }), [[null, 0, 'Ok is off'], [null, undefined, 'Ok is off'], [false, undefined, undefined]])
  assert.deepEqual(show({ s0: 215, s1: true }, { s2: 'Address range error' })[0], [null, 215, 'Ok could not be read'])
  assert.deepEqual(show({ s1: true, s2: false }, { s0: 'Address range error' })[0], [null, undefined, undefined]) // refused is the better reason

  const siemens = parseSignals('signal,address,type,valid_signal\nLevel,IW96,INT,Ok\nOk,State.Ok,BOOL,\nMotor,Q0.0,BOOL,\n')
  assert.deepEqual(buildSignals({ siemens }).report[0].skipped.map(s => s.name), ['Ok', 'Level'])
  assert.throws(() => parseSignals(rows.replace('0.1,Ok', '0.1,Okay')), /Signal Temp: valid_signal Okay is not a BOOL signal of this list/)
  assert.throws(() => parseSignals(rows.replace('Ok,W0.01,BOOL', 'Ok,D5,INT')), /not a BOOL signal/)
  assert.throws(() => parseSignals(rows.replace('BOOL,,,\n', 'BOOL,,,Ok\n')), /must name another signal/)
})

test('a valid signal that is off for one update keeps the last confirmed value, and no longer', () => {
  const configs = [{ id: 'x', signals: [{ key: 's0', name: 'Temp', scale: { factor: 0.1, offset: 0, decimals: 1 }, valid: 'Ok', validKey: 's1' }] }]
  const state = {}
  const next = (ms, s0, s1, refused = {}) => { const now = 1e6 + ms; sample(state, 'x', { s0, s1 }, refused, now); const [s] = view(state, configs, now).plcs[0].signals; return [s.value, s.raw, s.invalid] }
  assert.deepEqual(next(0, 215, false), [null, 215, 'Ok is off']) // nothing was confirmed yet
  assert.deepEqual(next(500, 215, true), [21.5, 215, undefined])
  assert.deepEqual(next(1000, 0, false), [21.5, 215, undefined]) // the cleared 0 is not shown
  assert.deepEqual(next(1500, 0, false), [null, 0, 'Ok is off'])
  assert.deepEqual(next(2000, 216, true), [21.6, 216, undefined])
  assert.deepEqual(next(5001, 0, false), [null, 0, 'Ok is off']) // the confirmed value is too old
  next(5500, 217, true)
  assert.deepEqual(next(6000, 217, undefined, { s1: 'Address range error' }), [null, 217, 'Ok could not be read'])
})

/** Alarms of one CP1H list. `poll` sends raw values by signal name every 0.5 s for `ms`, and returns the alarms that became active. */
function alarmRig (rows, saved) {
  const { nodes, report } = buildSignals({ omron: parseSignals(rows) })
  const configs = JSON.parse(/configs = (.*)/.exec(nodes.find(n => n.name === 'Signals' && n.type === 'function').initialize)[1])
  const samples = {}
  let now = 1e6
  const state = alarmState(saved, view(samples, configs, now), now)
  const step = () => check(state, view(samples, configs, now), now).map(a => a.key.slice(6))
  return {
    state, report: report[0], step,
    poll (values, ms = 500, refused = {}) {
      const byKey = given => Object.fromEntries(configs[0].signals.filter(s => s.name in given).map(s => [s.key, given[s.name]]))
      const raised = []
      for (const end = now + ms; now < end;) { now += 500; sample(samples, 'omron', byKey(values), byKey(refused), now); raised.push(...step()) }
      return raised
    },
    wait (ms) { now += ms; return step() },
    do (action, key) { command(state, { action, key: `omron:${key}` }, now, 'tester'); step() },
    get active () { return listed(state, configs).alarms.filter(a => !a.cleared).map(a => a.key.slice(6)).sort() }
  }
}

test('an alarm limit is given in the shown unit, and a doubtful one is refused', () => {
  const header = 'signal,address,type,unit,factor,raw_min,raw_max,value_min,value_max,alarm_low,alarm_high,alarm\n'
  const limits = columns => parseSignals(`${header}Level,D1,${columns}`)[0].limits
  assert.deepEqual(limits('INT,%,,0,6000,0,100,10,100,'), { low: 10, high: 100 })
  assert.deepEqual(limits('INT,%,,0,6000,100,0,,90,'), { high: 90 })
  assert.deepEqual(limits('INT,°C,0.1,,,,,-5,,'), { low: -5 })
  assert.equal(limits('INT,,,,,,,,,off'), undefined)
  const refuses = (columns, reason) => assert.throws(() => limits(columns), error => error.message.startsWith('Signal Level: ') && reason.test(error.message), columns)
  refuses('INT,%,,0,6000,0,100,,120,', /alarm_high 120 is outside the values this signal can have, 0 to 100/)
  refuses('INT,°C,0.1,,,,,-4000,,', /-3276.8 to 3276.7/)
  refuses('INT,%,,,,,,90,10,', /alarm_low must be lower/)
  refuses('INT,%,,,,,,,"9,5",', /alarm_high must be a number/)
  refuses('BOOL,,,,,,,,1,', /BOOL cannot have an alarm limit/)
  refuses('INT,,,,,,,,9,off', /alarm is off, but/)
  refuses('INT,,,,,,,,,no', /alarm must be off or empty, not no/)
})

test('a limit alarm needs 2 s to come and 10 s to go, so noise raises it once', () => {
  const r = alarmRig('signal,address,type,unit,factor,alarm_low,alarm_high\nTemp,D1,INT,°C,0.1,5,30\n')
  assert.deepEqual(r.poll({ Temp: 299 }, 5000), [])
  assert.deepEqual(r.poll({ Temp: 300 }, 2000), []) // a spike
  r.poll({ Temp: 299 })
  assert.deepEqual(r.poll({ Temp: 300 }, 2500), ['high:Temp'])
  assert.equal(r.state.alarms['omron:high:Temp'].text, 'Temp is 30 °C or higher')
  for (let i = 0; i < 20; i++) assert.deepEqual(r.poll({ Temp: 299 + i % 2 }, 3000), [])
  r.poll({ Temp: 299 }, 10000)
  assert.deepEqual(r.active, ['high:Temp'])
  r.poll({ Temp: 299 })
  assert.deepEqual(r.active, [])
  assert.deepEqual(r.poll({ Temp: 50 }, 2500), ['low:Temp'])
  r.do('ack', 'high:Temp')
  assert.deepEqual(Object.keys(r.state.alarms), ['omron:low:Temp'])
})

test('a broken sensor raises one range alarm and leaves its limit alarms as they were', () => {
  const r = alarmRig('signal,address,type,unit,raw_min,raw_max,value_min,value_max,alarm_low\nPressure,D1,INT,mA,0,6000,4,20,5\n')
  for (const raw of [6300, -120, 6000]) { r.poll({ Pressure: 3000 }, 11000); r.poll({ Pressure: raw }, 3000); assert.ok(!r.active.includes('range:Pressure'), String(raw)) }
  for (const raw of [6301, -121, -32768]) {
    r.poll({ Pressure: 3000 }, 11000)
    assert.deepEqual(r.active, [])
    assert.deepEqual(r.poll({ Pressure: raw }, 3000), ['range:Pressure'], String(raw))
  }
  r.poll({ Pressure: 3000 }, 11000)
  r.poll({ Pressure: 0 }, 3000)
  r.poll({ Pressure: -32768 }, 20000)
  assert.deepEqual(r.active, ['low:Pressure', 'range:Pressure'])
})

test('values that share a valid signal share one alarm, and a short drop raises none', () => {
  const r = alarmRig('signal,address,type,factor,valid_signal,alarm_high,alarm\nTemp,D1,INT,0.1,Ok,30,\nHumidity,D2,INT,0.1,Ok,,\nSpare,D3,INT,,Spare ok,,off\nOk,W0.00,BOOL,,,,\nSpare ok,W0.01,BOOL,,,,\n')
  assert.equal(r.report.alarmed, 2)
  const good = { Temp: 200, Humidity: 500, Spare: 0, Ok: true, 'Spare ok': false }
  for (let i = 0; i < 10; i++) { r.poll(good, 1000); assert.deepEqual(r.poll({ ...good, Ok: false }, 1000), []) } // off during each request
  assert.deepEqual(r.poll({ ...good, Temp: 0, Ok: false }, 5000), ['valid:Ok'])
  assert.equal(r.state.alarms['omron:valid:Ok'].text, 'Not valid: Temp, Humidity')
  r.poll(good, 11000)
  assert.deepEqual(r.active, [])
  assert.deepEqual(r.poll(good, 5000, { Ok: 'Address range error' }).length, 0) // read in the same round: the value wins
  const { Ok, ...rest } = good
  assert.deepEqual(r.poll(rest, 5000, { Ok: 'Address range error' }), ['valid:Ok'])
  r.poll(good, 11000)
  const { Temp, ...cold } = good
  assert.deepEqual(r.poll(cold, 5000, { Temp: 'Address range error' }), ['read:Temp'])
})

test('a lost PLC raises one alarm and keeps the others, and a restart keeps the list', () => {
  const rows = 'signal,address,type,alarm_high\nLevel,D1,INT,90\n'
  const r = alarmRig(rows)
  assert.deepEqual(r.wait(3000), []) // the first reading may still arrive
  assert.deepEqual(r.wait(500), ['comm'])
  assert.deepEqual(r.poll({ Level: 95 }, 3000), ['high:Level'])
  assert.deepEqual(r.active, ['high:Level'])
  assert.deepEqual(r.wait(3500), ['comm'])
  r.wait(60000)
  assert.deepEqual(r.active, ['comm', 'high:Level'])
  r.do('ack', 'high:Level')

  const saved = JSON.parse(JSON.stringify(r.state))
  const again = alarmRig(rows.replace(',90', ',80'), saved)
  assert.deepEqual(again.active, ['comm', 'high:Level'])
  assert.deepEqual([again.state.alarms['omron:high:Level'].by, again.state.alarms['omron:high:Level'].text], ['tester', 'Level is 80 or higher'])
  assert.deepEqual(again.poll({ Level: 95 }, 3000), []) // not announced twice
  assert.deepEqual(alarmRig('signal,address,type\nLevel,D1,INT\n', saved).active, ['comm']) // the limit was removed from the list
})

test('a trend keeps short peaks and gaps, for one hour', () => {
  const trends = newTrends()
  const start = 1000 * STEP_MS
  const signal = { name: 'Level', type: 'INT', unit: '%', scale: { factor: -0.1, offset: 100, decimals: 1, min: 0, max: 1000 }, limits: { high: 90 } }
  const add = (ms, value, more = {}) => record(trends, { plcs: [{ id: 'x', name: 'PLC', live: true, signals: [{ ...signal, value, ...more }, { name: 'Run', type: 'BOOL', value: true }] }] }, start + ms)
  const read = () => trendData(trends, ['x:Level'], start).series[0]
  add(0, 50); add(500, 80); add(1000, 40)
  add(STEP_MS, null, { invalid: 'Ok is off' })
  assert.deepEqual([read().value, read().state], [null, 'Not valid'])
  add(3 * STEP_MS, 60) // nothing arrived during step 2
  const { low, high, ...line } = read()
  assert.deepEqual([low.length, low.slice(-4), high.slice(-4)], [POINTS, [40, null, null, 60], [80, null, null, 60]])
  assert.deepEqual([line.span, line.limits, line.value, line.state, line.decimals], [[0, 100], { high: 90 }, 60, null, 1])
  assert.deepEqual(trendData(trends, null, start).signals.map(s => s.key), ['x:Level'])

  add((POINTS - 1) * STEP_MS, 70)
  assert.deepEqual([read().low[0], read().low.at(-1)], [40, 70])
  add(POINTS * STEP_MS, 70)
  assert.equal(read().low[0], null) // the oldest step was a gap; the first one is gone
  add(5 * POINTS * STEP_MS, 10) // the computer slept
  assert.deepEqual(read().low.filter(v => v !== null), [10])
  add(0, 20) // the clock was set back
  assert.deepEqual(read().low.filter(v => v !== null), [20])
})

test('a trend is saved as CSV with gaps, exact numbers and both times', () => {
  const trends = newTrends()
  const start = Date.UTC(2026, 11, 28, 10, 0, 0)
  const add = (step, level, count) => record(trends, { plcs: [{ id: 'x', name: 'PLC', live: true, signals: [{ name: 'Level, "A"', type: 'REAL', unit: '°C', value: level }, { name: 'Count', type: 'DINT', unit: '', value: count }] }] }, start + step * STEP_MS)
  const rows = minutes => trendCsv(trends, ['x:Level, "A"', 'x:Count'], minutes, start).text.split('\r\n').map(row => row.replace(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,/, 'LOCAL,'))
  add(0, null, null)
  assert.equal(rows(60).length, 2) // no value yet: only the header
  add(1, 21.399999618530273, 123456789); add(1, 21.5, 123456790); add(3, -3, 0); add(4, 5, 5)
  assert.deepEqual(rows(60), [
    '\uFEFFtime_local,time_utc,"PLC: Level, ""A"" lowest (°C)","PLC: Level, ""A"" highest (°C)",PLC: Count lowest,PLC: Count highest',
    'LOCAL,2026-12-28T10:00:05Z,21.4,21.5,123456789,123456790',
    'LOCAL,2026-12-28T10:00:10Z,,,,',
    'LOCAL,2026-12-28T10:00:15Z,-3,-3,0,0', // step 4 is not finished
    ''])
  const comma = trendCsv(trends, ['x:Level, "A"'], 60, start, true).text.split('\r\n')
  assert.deepEqual([comma[0].split(';').length, comma[1].split(';').slice(2)], [4, ['21,4', '21,5']])
  for (let step = 5; step <= 30; step++) add(step, 1, 1)
  const last = rows(1).slice(1, -1)
  assert.deepEqual([last.length, last[0].split(',')[1], last.at(-1).split(',')[1]], [12, '2026-12-28T10:01:30Z', '2026-12-28T10:02:25Z'])
})

test('a trend request returns at most four known signals', () => {
  const trends = newTrends()
  record(trends, { plcs: [{ id: 'x', name: 'PLC', live: false, signals: Array.from({ length: 6 }, (_, i) => ({ name: `S${i}`, type: 'INT', value: null })) }] }, 1e6)
  const names = keys => trendData(trends, keys, 1e6).series.map(s => `${s.name} ${s.state}`)
  assert.deepEqual(names(['x:S5', 'x:S5', '__proto__', 'x:none', 'x:S1']), ['S5 No data', 'S1 No data'])
  assert.equal(names([0, 1, 2, 3, 4, 5].map(i => `x:S${i}`)).length, 4)
  const pages = rows => buildSignals({ delta: list(rows) }).nodes.filter(n => n.type === 'ui-page').map(n => n.name)
  assert.deepEqual(pages([['A', 'X0', 'BOOL']]), ['Signals', 'Alarms']) // nothing to draw
  assert.deepEqual(pages([['A', 'D0', 'INT']]), ['Signals', 'Alarms', 'Trends'])
})

test('a chart breaks its line at a gap, and draws a failed sensor at the edge', async () => {
  const code = /<script>([^]*)<\/script>/.exec(readFileSync(path.join(ROOT, 'src/ui/trends.vue'), 'utf8'))[1]
  const { methods } = (await import('data:text/javascript,' + encodeURIComponent(code))).default
  const page = { ...methods, minutes: 10, at: null, data: { end: 600000, stepMs: 5000 } }
  const chart = (points, more) => page.chart({ name: 'A', unit: 'mA', decimals: 1, limits: {}, span: [4, 20], low: points, high: points, ...more })
  const empty = Array(116).fill(null)
  const c = chart([...empty, 8, null, 12, 12.04])
  assert.equal(c.shapes.length, 2)
  assert.match(page.readout(c), /^Lowest 8.0 mA, highest 12.0 mA, change since .*: \+4.0 mA$/)
  assert.match(page.readout(chart([...empty, 8.04, 8, 8, 8])), /: 0.0 mA$/) // not -0.0
  const broken = chart([...empty, 12, 12, -83.4, 12], { limits: { low: 5 } })
  assert.equal(broken.lowest, -83.4)
  assert.ok(broken.ticks.every(t => +t.text >= 0) && broken.lines[0].y < 100)
  assert.equal(chart(Array(120).fill(null)).first, undefined)
  assert.ok(chart(Array(120).fill(123456789), { span: null, decimals: null }).axis > '124000000'.length) // room for the whole label
  assert.equal(page.show({ decimals: null, unit: '' }, 123456789), '123456789')
})

test('a typed value is compared as the PLC software shows it', () => {
  const values = (type, ...texts) => texts.map(text => parseEntry(text, type).value)
  assert.deepEqual(values('BOOL', '1', 'ON', 'false'), [true, true, false])
  assert.deepEqual(values('INT', '-5', '&100', 'K-3', '16#FFFB', '#8000', 'H7f'), [-5, 100, -3, -5, -32768, 127])
  assert.deepEqual(values('WORD', '0xFFFB'), [65531])
  for (const [type, text] of [['BOOL', '2'], ['INT', '1.5'], ['INT', '1,5'], ['INT', '16#12345'], ['REAL', '#FF'], ['REAL', 'x']]) assert.throws(() => parseEntry(text, type), Error, `${type} ${text}`)
  const compare = (text, reads, type, scale) => { const { result, text: why } = judge(parseEntry(text, type), [reads].flat(), { type, scale }); return why ? `${result}: ${why}` : result }
  assert.equal(compare('21.5', 21.4583, 'REAL'), 'match')
  assert.match(compare('21.5', 21.6, 'REAL'), /^different: Check the address/)
  assert.equal(compare('105', [100, 110], 'INT'), 'match') // it moved while the person was typing
  assert.match(compare('111', [100, 110], 'INT'), /^unclear: The value is moving/)
  assert.match(compare('111', [110, 110], 'INT'), /^different/)
  assert.match(compare('0', 0, 'INT'), /^zero/)
  assert.match(compare('off', false, 'BOOL'), /^zero/)
  assert.match(compare('on', [false, true], 'BOOL'), /^unclear/)
  assert.match(compare('on', false, 'BOOL'), /^different: .*inverted/)
  assert.match(compare('60000', -5536, 'INT'), /other sign. Use the data type UINT/)
  assert.match(compare('-70000', 0xee90fffe, 'UDINT'), /other order/)
  assert.match(compare('70000', 0x11700001, 'DINT'), /two words are in the other order/)
  assert.match(compare('1.5', Buffer.from([0, 0, 0x3f, 0xc0]).readFloatBE(), 'REAL'), /two words are in the other order/)
  assert.match(compare('258', 513, 'INT'), /two bytes are in the other order/)
  assert.match(compare('7', 0x00010007, 'DINT'), /one half of the 32-bit value/)
  assert.match(compare('50', 13824, 'INT', { factor: 100 / 27648, offset: 0, decimals: 1 }), /after scaling/)
})

test('an address the PLC cannot have, or a type that does not fit it, is not read', () => {
  const refuses = (id, address, type, reason) => assert.throws(() => parseAddress(plc(id), address, type), reason, `${id} ${address} ${type}`)
  refuses('siemens', 'IW96', 'DINT', /different sizes/)
  refuses('siemens', 'I0.8', 'BOOL', /absolute address/)
  refuses('omron', '0.16', 'BOOL', /00 to 15/)
  refuses('omron', 'D100', 'BOOL', /needs a number type/)
  refuses('mitsubishi', 'X8', 'BOOL', /octal/)
  refuses('mitsubishi', 'T0', 'BOOL', /not read/)
  refuses('delta', 'M4096', 'BOOL', /outside the DVP range/)
  refuses('delta', 'D0', 'STRING', /STRING is not supported/)
  refuses('codesys', 'A";evil', 'BOOL', /variable name/)
})

test('addresses with a gap are read separately, and too many reads are refused', () => {
  const names = rows => reader(plc('mitsubishi'), rows.map(([address, type], i) => ({ key: `s${i}`, address, type }))).groups.map(g => g.map(i => i.key).join('+'))
  assert.deepEqual(names([['X10', 'BOOL'], ['X7', 'BOOL'], ['X12', 'BOOL']]), ['s1+s0', 's2'])
  assert.deepEqual(names([['D10', 'DINT'], ['D12', 'INT'], ['D11', 'INT']]), ['s0+s2+s1'])
  assert.throws(() => names(Array.from({ length: 17 }, (_, i) => [`M${i * 2}`, 'BOOL'])), /need 17 separate reads/)
})

test('values are hidden once they are old, and the cause is shown', () => {
  const state = {}
  const config = [{ id: 'delta', name: 'Delta', skipped: [], signals: [{ key: 's0', name: 'A' }, { key: 's1', name: 'B' }] }]
  const now = 1e6
  sample(state, 'delta', { s0: true, s1: NaN }, {}, now)
  assert.deepEqual(view(state, config, now + 3000).plcs[0].signals, [{ name: 'A', value: true, refused: null }, { name: 'B', value: null, refused: null }])
  const old = view(state, config, now + 3001).plcs[0]
  assert.deepEqual([old.live, old.signals[0].value, old.reason], [false, null, 'No valid data from the PLC'])
  sample(state, 'delta', { s0: undefined }, {}, now + 4000)
  assert.equal(view(state, config, now + 4000).plcs[0].live, false)
  problem(state, 'delta', { reason: 'The PLC refused the login', action: 'Check the user.' }, now + 5000)
  assert.equal(view(state, config, now + 5000).plcs[0].reason, 'The PLC refused the login')
  sample(state, 'delta', {}, { s0: 'Illegal data address', s1: 'Illegal data address' }, now + 6000) // the PLC answers, but refuses every address
  assert.deepEqual([view(state, config, now + 6000).plcs[0].live, view(state, config, now + 6000).plcs[0].signals[0].refused], [true, 'Illegal data address'])
  assert.equal(view(state, config, now + 9001).plcs[0].signals[0].refused, null)
})

/** Runs one round against a PLC that refuses the keys in `bad`. */
function round (state, bad, now) {
  let requests = 0
  let step = tick(state, now)
  while (step.group) {
    requests++
    const keys = step.group.map(i => i.key)
    step = keys.some(k => bad.has(k)) ? refuse(state, 'no such address', now) : answer(state, Object.fromEntries(keys.map(k => [k, 1])), now)
  }
  state.sentAt = 0
  return { ...step.sample, requests }
}

test('a refused address is isolated once, checked again later, and never hides the others', () => {
  const items = Array.from({ length: 80 }, (_, i) => ({ key: `s${i}` }))
  const state = newPoll([items])
  const bad = new Set(['s0', 's41', 's79'])
  let now = 1e6
  const first = round(state, bad, now)
  assert.deepEqual([Object.keys(first.refused).sort(), Object.keys(first.values).length], [['s0', 's41', 's79'], 77])
  const steady = round(state, bad, now += 500)
  assert.ok(steady.requests < first.requests / 2 && Object.keys(steady.refused).length === 3, `${steady.requests} of ${first.requests} requests`)
  assert.equal(round(state, bad, now += 5000).requests, steady.requests + 1)
  bad.delete('s41')
  for (let i = 0; i < 40; i++) round(state, bad, now += 500)
  const later = round(state, bad, now += 500)
  assert.deepEqual([Object.keys(later.refused).sort(), later.values.s41], [['s0', 's79'], 1])
  bad.clear()
  for (let i = 0; i < 40; i++) round(state, bad, now += 500)
  assert.deepEqual([round(state, bad, now += 500).requests, state.refused], [1, {}])
})

test('a lost answer ends the round, and a missing one is waited for only 2.5 s', () => {
  const state = newPoll([[{ key: 'a' }], [{ key: 'b' }]])
  assert.deepEqual(tick(state, 1000).group, [{ key: 'a' }])
  answer(state, { a: 1 }, 1010)
  assert.deepEqual(tick(state, 1500), {})
  lose(state)
  assert.deepEqual(tick(state, 2000).group, [{ key: 'a' }])
  assert.deepEqual([tick(state, 4499), tick(state, 4500).group, state.refused], [{}, [{ key: 'a' }], {}])
  assert.deepEqual(state.values, {})
})

test('the command previews by default and never replaces a file', () => {
  const csv = path.join(data, 'line=1.csv')
  const out = path.join(data, 'flows.json')
  writeFileSync(csv, 'signal,address,type\nMotor,Y0,BOOL\nTimer,Z9,BOOL\n')
  const run = (...args) => spawnSync(process.execPath, ['signals.mjs', ...args], { cwd: ROOT, encoding: 'utf8' })
  const preview = run(`delta=${csv}`, '--json')
  assert.deepEqual([JSON.parse(preview.stdout).written, JSON.parse(preview.stdout).plcs[0].skipped[0].name], [null, 'Timer'])
  assert.equal(run(`delta=${csv}`, '--out', out).status, 0)
  const flows = JSON.parse(readFileSync(out, 'utf8'))
  assert.ok(flows.some(n => n.type === 'modbus-flex-getter') && !/write|simulator/i.test(flows.map(n => n.type + n.name).join()))
  const again = run(`delta=${csv}`, '--out', out)
  assert.deepEqual([again.status, /already exists/.test(again.stderr)], [1, true])
  assert.match(run('delta').stderr, /<plc>=<file>/)
})

// Memory of a simulated PLC. S7 stores the high byte first; the others store words, low word first.
function memory (values) {
  const words = {}
  const bytes = {}
  const put = (address, type, value) => {
    const b = Buffer.alloc(type === 'INT' || type === 'UINT' ? 2 : 4)
    b[{ INT: 'writeInt16BE', UINT: 'writeUInt16BE', DINT: 'writeInt32BE', REAL: 'writeFloatBE' }[type]](value)
    const [, area, n] = /^(.*?)(\d+)$/.exec(address)
    for (let i = 0; i < b.length; i++) bytes[`${area}${+n + i}`] = b[i]
    for (let i = 0; i < b.length / 2; i++) words[`${area}${+n + i}`] = b.readUInt16BE(b.length - 2 - i * 2)
  }
  const bits = new Set()
  const missing = new Set()
  for (const [address, type, value] of values) type === 'BOOL' ? value && bits.add(address) : put(address, type, value)
  return {
    online: true,
    missing,
    has: address => !missing.has(address),
    word: address => words[address] ?? 0xdead,
    at (address) {
      const [, byte, bit] = /^(.*)\.(\d+)$/.exec(address) || []
      return bits.has(address) || !!((bytes[byte] ?? 0) >> +bit & 1 && byte in bytes)
    }
  }
}

test('every protocol returns exact values through Node-RED, and names each address the PLC refuses', { timeout: 120000 }, async () => {
  const cases = {
    siemens: [['I0.0', 'BOOL', true], ['%Q0.1', 'BOOL', false], ['%IW96', 'INT', -1234], ['MW10', 'UINT', 65000], ['MD20', 'DINT', -100000], ['DB1.DBD4', 'REAL', 21.5], ['DB1.DBX0.3', 'BOOL', true]],
    omron: [['0.00', 'BOOL', true], ['W0.01', 'BOOL', false], ['W0.02', 'BOOL', true], ['D100', 'INT', -5], ['200', 'UINT', 60000], ['D102', 'DINT', -70000], ['H5', 'REAL', 3.25], ['A434.04', 'BOOL', true], ['A200.11', 'BOOL', false], ['D7.15', 'BOOL', true]],
    mitsubishi: [['X7', 'BOOL', false], ['X10', 'BOOL', true], ['Y0', 'BOOL', true], ['M100', 'BOOL', true], ['D100', 'INT', -7], ['D101', 'DINT', -70000], ['D200', 'REAL', -0.5], ['D300', 'UINT', 65535]],
    delta: [['X10', 'BOOL', true], ['Y1', 'BOOL', true], ['M1535', 'BOOL', true], ['M1536', 'BOOL', false], ['M1537', 'BOOL', true], ['D4095', 'INT', -9], ['D4096', 'INT', 77], ['D10', 'DINT', 123456789], ['D20', 'REAL', 1.5]],
    twincat: [['Run', 'BOOL', true], ['MAIN.Count', 'INT', -3], ['Speed', 'REAL', 12.25]]
  }
  const s7 = { '%Q0.1': 'Q0.1', '%IW96': 'I96', MW10: 'M10', MD20: 'M20', 'DB1.DBD4': 'DB1.4', 'DB1.DBX0.3': 'DB1.0.3' }
  const native = { siemens: a => s7[a] || a, omron: a => /^\d/.test(a) ? `CIO${a}` : a, mitsubishi: String, delta: String }
  const ports = { siemens: 22102, omron: 22960, mitsubishi: 22501, delta: 22502, twincat: 22842 }
  const memories = Object.fromEntries(Object.keys(native).map(id => [id, memory(cases[id].map(([a, t, v]) => [native[id](a), t, v]))]))
  memories.twincat = { online: true, bits: { a: true, b: -3, c: 12.25 } }
  // Each address follows directly on a good one, so both are read with one request.
  const refused = { siemens: ['MW12', 'UINT', 'M12', 'Invalid address'], omron: ['D500', 'INT', 'D500', 'Address range error (FINS end code 1103)'], mitsubishi: ['D103', 'INT', 'D103', 'Device or address not accepted (MC end code 56H)'], delta: ['M1538', 'BOOL', 'M1538', 'Illegal data address (Modbus exception 2)'] }
  for (const [id, [, , address]] of Object.entries(refused)) memories[id].missing.add(address)
  const servers = [
    await serveS7(memories.siemens, ports.siemens), await serveFins(memories.omron, ports.omron),
    await serveMc1e(memories.mitsubishi, ports.mitsubishi), await serveModbus(memories.delta, ports.delta),
    await serveOpcua(memories.twincat, ports.twincat, { nodePrefix: plc('twincat').nodePrefix, tags: { a: 'Run', b: 'Count', c: 'Speed' }, types: { b: 'Int16', c: 'Float' } }, data)
  ]
  const lists = Object.fromEntries(Object.entries(cases).map(([id, rows]) => [id, list([...rows.map(([a, t], i) => [`${id}${i}`, a, t]), [`refused`, ...(refused[id] || ['NotPublished', 'BOOL'])]])]))
  lists.siemens.find(s => s.address === '%IW96').scale = parseSignals('signal,address,type,factor\nA,IW96,INT,0.1')[0].scale
  Object.assign(lists.omron.find(s => s.address === 'D100'), { valid: 'omron2' }) // W0.02, on
  Object.assign(lists.omron.find(s => s.address === 'D102'), { valid: 'omron1' }) // W0.01, off
  lists.omron.find(s => s.address === 'D100').limits = { low: -4 } // reads -5
  const flows = path.join(data, 'live.json')
  writeFileSync(flows, JSON.stringify(buildSignals(lists).nodes))
  const clean = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^(HMI|CODESYS|SYSMAC|TWINCAT)_/.test(name)))
  const env = { ...clean, HMI_SIMULATOR: '0', HMI_FLOWS: flows, HMI_DATA: path.join(data, 'node-red'), HMI_PORT: '22880', HMI_LOG: 'error' }
  for (const [id, port] of Object.entries(ports)) Object.assign(env, { [plc(id).hostEnv]: '127.0.0.1', [plc(id).portEnv]: String(port) })
  let output = ''
  const nodeRed = spawn(process.execPath, ['node_modules/node-red/red.js', '--settings', 'settings.cjs'], { cwd: ROOT, env })
  for (const stream of [nodeRed.stdout, nodeRed.stderr]) stream.on('data', d => { output += d })
  let last, page
  const until = async check => {
    for (const end = Date.now() + 40000; Date.now() < end; await new Promise(resolve => setTimeout(resolve, 200))) {
      try { page = await (await fetch('http://127.0.0.1:22880/api/signals')).json(); last = Object.fromEntries(page.plcs.map(p => [p.id, p])); if (check(last)) return last } catch {}
    }
    assert.fail(`Timed out. Last: ${JSON.stringify(last)}\n${output.slice(-2000)}`)
  }
  try {
    const bad = p => p.signals.find(s => s.name === 'refused')
    const seen = await until(all => Object.values(all).every(p => p.live))
    for (const [id, rows] of Object.entries(cases)) {
      assert.deepEqual(seen[id].signals.filter(s => s.name !== 'refused').map(s => [s.address, s.raw ?? s.value]), rows.map(([a, , v]) => [a, v]), id)
    }
    assert.equal(seen.siemens.signals.find(s => s.address === '%IW96').value, -123.4)
    assert.deepEqual(['D100', 'D102'].map(a => seen.omron.signals.find(s => s.address === a).value), [-5, null])
    for (const [id, [, , , reason]] of Object.entries(refused)) assert.deepEqual([bad(seen[id]).value, bad(seen[id]).refused], [null, reason], id)
    assert.deepEqual([bad(seen.twincat).value, /Not published/.test(bad(seen.twincat).refused)], [null, true])
    const trend = async query => (await fetch('http://127.0.0.1:22880/api/trends' + query)).json()
    assert.equal((await trend('')).signals.length, Object.values(lists).flat().filter(s => s.type !== 'BOOL').length)
    const { series } = await trend('?signal=omron:omron3&signal=omron:omron5')
    assert.deepEqual(series.map(s => [s.value, s.state, s.high.at(-1)]), [[-5, null, -5], [null, 'Not valid', null]])
    assert.equal((await trend('?signal=siemens:siemens2')).series[0].value, -123.4)
    const csv = await fetch('http://127.0.0.1:22880/api/trends?signal=siemens:siemens4&format=csv&minutes=10')
    assert.match(csv.headers.get('content-disposition'), /^attachment; filename="trend-[\w-]+\.csv"$/)
    assert.match(csv.headers.get('content-type'), /^text\/csv/)
    assert.match(await csv.text(), /Siemens S7-1200: siemens4 lowest/)
    for (const query of ['?format=csv', '?format=csv&signal=nope', '?format=csv&signal=siemens:siemens4&minutes=1e9']) assert.equal((await fetch('http://127.0.0.1:22880/api/trends' + query)).status, 400, query)
    const receipt = path.join(data, 'receipt.json')
    const compare = (typed, ...args) => new Promise(resolve => { // values of `cases`, one of them wrong
      const run = spawn(process.execPath, ['compare.mjs', '--receipt', receipt, ...args], { cwd: ROOT, env: { ...clean, HMI_PORT: '22880' } })
      let text = ''
      for (const stream of [run.stdout, run.stderr]) stream.on('data', d => { text += d })
      run.on('close', code => resolve({ code, text }))
      run.stdin.end(typed.join('\n') + '\n')
    })
    const compared = await compare(['1', 'off', '9', '65000', '-100000', '21.5', '1'], '--plc', 'siemens')
    const { counts, results } = JSON.parse(readFileSync(receipt, 'utf8'))
    assert.deepEqual([compared.code, counts], [1, { match: 5, zero: 1, different: 1, unclear: 0, unreadable: 1, notCompared: 0 }], compared.text)
    assert.deepEqual(results.filter(r => r.result === 'different').map(r => [r.address, r.typed, r.hmi]), [['%IW96', 9, -1234]])
    assert.match((await compare([])).text, /EEXIST|already exists/)
    const alarms = () => page.alarms.filter(a => !a.cleared).map(a => a.key).sort()
    await until(() => alarms().length >= 2)
    assert.deepEqual(alarms(), ['omron:low:omron3', 'omron:valid:omron1'])
    for (const id of Object.keys(refused)) memories[id].missing.clear() // the program with these addresses is downloaded
    await until(all => Object.keys(refused).every(id => all[id].live && bad(all[id]).value !== null && !bad(all[id]).refused))
    for (const id of ['siemens', 'omron', 'mitsubishi', 'delta']) memories[id].online = false
    const down = await until(all => ['siemens', 'omron', 'mitsubishi', 'delta'].every(id => !all[id].live))
    assert.ok(down.delta.signals.every(s => s.value === null) && down.twincat.live)
    assert.deepEqual(alarms().filter(key => key.endsWith(':comm')), ['delta:comm', 'mitsubishi:comm', 'omron:comm', 'siemens:comm'])
  } finally {
    const gone = new Promise(resolve => nodeRed.once('exit', resolve))
    nodeRed.kill('SIGTERM')
    await gone
    for (const server of servers) await server.close()
  }
})
