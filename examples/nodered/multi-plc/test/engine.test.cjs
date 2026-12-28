const test = require('node:test')
const assert = require('node:assert/strict')
const { command, notice } = require('../src/alarms.js')
const engine = require('../src/engine.js')

const LINE = { id: 'a', name: 'Line A', tags: { start: 'X0', stopOk: 'X1', estopOk: 'X2', guardOk: 'X3', motor: 'Y0', horn: 'Y1', armed: 'M0' } }
const LOGIN = { reason: 'The PLC refused the login', action: 'Check the user.' }
const OK = { start: false, stopOk: true, estopOk: true, guardOk: true, motor: false, horn: false, armed: true }

function rig (config = LINE) {
  const state = engine.newState(0)
  let now = 0
  return {
    state,
    poll (change = {}, ms = 500) { now += ms; const ok = engine.sample(state, config, { ...OK, ...change }, now); this.raised = engine.tick(state, [config], now); return ok },
    wait (ms) { now += ms; this.raised = engine.tick(state, [config], now) },
    do (cmd) { command(state, cmd, now, 'tester'); engine.tick(state, [config], now) },
    get line () { return engine.view(state, [config], now).lines[0] },
    get alarms () { return engine.view(state, [config], now).alarms },
    get now () { return now }
  }
}

test('a silent PLC becomes offline, keeps its process alarms and never shows stale values as live', () => {
  const r = rig()
  r.poll({ guardOk: false })
  assert.deepEqual(r.alarms.map(a => a.key), ['a:guard'])
  r.wait(3500)
  assert.equal(r.line.status.code, 'offline')
  assert.equal(r.line.live, false)
  assert.deepEqual(r.alarms.filter(a => !a.cleared).map(a => a.key).sort(), ['a:comm', 'a:guard'])
  assert.equal(r.line.history.at(-1).from, 500, 'the gap starts at the last good sample')
  r.poll()
  assert.equal(r.line.status.code, 'ready')
  assert.ok(r.alarms.every(a => a.cleared))
})

test('incomplete or non-boolean samples are refused and age into offline', () => {
  const r = rig()
  r.poll()
  for (let i = 0; i < 8; i++) assert.equal(r.poll({ motor: i % 2 ? undefined : 1 }), false)
  assert.equal(r.line.status.code, 'offline')
})

test('no communication alarm while the first reading may still arrive', () => {
  const r = rig()
  r.wait(2000)
  assert.equal(r.line.status.code, 'waiting')
  assert.equal(r.alarms.length, 0)
  r.wait(2000)
  assert.deepEqual(r.alarms.map(a => a.key), ['a:comm'])
})

test('a refused login is explained until data arrives, and never hides live data', () => {
  const r = rig()
  r.poll()
  engine.problem(r.state, LINE, LOGIN, r.now)
  assert.equal(r.line.status.code, 'ready')
  r.wait(3500)
  engine.problem(r.state, LINE, LOGIN, r.now)
  assert.equal(r.line.status.code, 'offline')
  assert.match(r.line.status.reason, /refused the login/)
  r.wait(61000)
  assert.match(r.line.status.reason, /No valid data/, 'an old refusal is not repeated forever')
  engine.problem(r.state, LINE, LOGIN, r.now)
  r.poll()
  r.wait(3500)
  assert.match(r.line.status.reason, /No valid data/)
})

test('the stop cause is the permissive that opened first', () => {
  const r = rig()
  r.poll(); r.poll({ horn: true }); r.poll({ motor: true })
  r.poll({ motor: true, guardOk: false }) // input read before the outputs of the same scan
  r.poll({ guardOk: false, stopOk: false })
  assert.deepEqual(r.line.lastStop.first, ['Guard'])
  assert.equal(r.line.trips, 1)
  assert.equal(r.line.starts, 1)
})

test('a permissive that recovers within one poll is still reported as the cause', () => {
  const r = rig()
  r.poll(); r.poll({ motor: true }); r.poll({ motor: true, estopOk: false }); r.poll()
  assert.deepEqual(r.line.lastStop.first, ['E-stop'])
})

test('causes seen in the same poll are reported together, and an unseen cause is not invented', () => {
  const r = rig()
  r.poll({ motor: true }); r.poll({ guardOk: false, estopOk: false })
  assert.equal(r.line.lastStop.together, true)
  r.poll(); r.poll({ motor: true }); r.poll()
  assert.deepEqual(r.line.lastStop.first, [])
  assert.match(r.state.events[0].text, /cause not seen/)
})

test('an operator stop is not a trip', () => {
  const r = rig()
  r.poll({ motor: true }); r.poll({ stopOk: false })
  assert.equal(r.line.trips, 0)
  assert.deepEqual(r.line.lastStop.first, ['Stop'])
  assert.equal(r.alarms.length, 0)
})

test('an alarm leaves the list only after it is both cleared and acknowledged', () => {
  const r = rig()
  r.poll({ guardOk: false }); r.poll()
  assert.equal(r.alarms.length, 1)
  r.do({ action: 'ack', key: 'a:guard' })
  assert.equal(r.alarms.length, 0)
  r.poll({ guardOk: false }); r.do({ action: 'ack', key: 'a:guard' })
  assert.equal(r.alarms.length, 1)
  r.poll()
  assert.equal(r.alarms.length, 0)
})

test('a returning alarm needs a new acknowledgement and is announced again', () => {
  const r = rig()
  r.poll({ guardOk: false }); r.poll(); r.poll({ guardOk: false })
  assert.equal(r.raised.length, 1)
  assert.equal(r.alarms[0].acked, 0)
  r.poll({ guardOk: false })
  assert.equal(r.raised.length, 0)
})

test('shelving silences repeats for ten minutes, and priority 1 cannot be shelved', () => {
  const r = rig()
  r.poll({ guardOk: false, estopOk: false })
  r.do({ action: 'shelve', key: 'a:estop' }); r.do({ action: 'shelve', key: 'a:guard' })
  const by = k => r.alarms.find(a => a.key === k)
  assert.equal(by('a:estop').shelvedUntil, 0)
  assert.ok(by('a:guard').shelvedUntil)
  r.poll(); r.poll({ guardOk: false })
  assert.equal(r.raised.length, 0)
  for (let t = 0; t < 10 * 60; t++) r.poll({ guardOk: false }, 1000)
  assert.equal(by('a:guard').shelvedUntil, 0)
})

test('acknowledge all skips shelved alarms; unknown keys and actions change nothing', () => {
  const r = rig()
  r.poll({ guardOk: false, estopOk: false })
  r.do({ action: 'shelve', key: 'a:guard' })
  for (const cmd of [null, {}, { action: 'ack', key: '__proto__' }, { action: 'reset', key: 'a:guard' }]) r.do(cmd)
  assert.ok(r.alarms.every(a => !a.acked))
  r.do({ action: 'ackAll' })
  assert.deepEqual(r.alarms.filter(a => a.acked).map(a => a.key), ['a:estop'])
})

test('a horn that never hands over to the motor raises a start alarm', () => {
  const r = rig()
  r.poll()
  for (let i = 0; i < 9; i++) r.poll({ horn: true })
  assert.equal(r.alarms.length, 0)
  r.poll({ horn: true }); r.poll({ horn: true })
  assert.deepEqual(r.alarms.map(a => a.key), ['a:slowStart'])
})

test('the notice shows urgent alarms only, at most five, and keeps those of the notice it replaces', () => {
  const alarm = (i, prio = 2, more = {}) => ({ key: `a:${i}`, line: 'a', prio, text: `Alarm ${i}`, raised: 0, acked: 0, shelvedUntil: 0, ...more })
  const show = (alarms, raised, now = 0) => notice({ alarms: Object.fromEntries(alarms.map(a => [a.key, a])) }, raised, [LINE], now)?.payload
  assert.equal(show([alarm(0, 3)], [alarm(0, 3)]), undefined)
  const late = alarm(1, 1, { raised: 500 })
  assert.equal(show([alarm(0), late], [late], 500), 'Line A: Alarm 1; Line A: Alarm 0')
  const next = alarm(2, 2, { raised: 8000 })
  assert.equal(show([alarm(0), alarm(1, 2, { raised: 500, acked: 600 }), next], [next], 8000), 'Line A: Alarm 2')
  const many = Array.from({ length: 7 }, (_, i) => alarm(i))
  const rows = show(many, many).split('; ')
  assert.deepEqual([rows.length, rows.at(-1)], [6, 'and 2 more on the Alarms page'])
})

test('alarm text uses the name of the input in that PLC program', () => {
  const r = rig({ ...LINE, labels: { guardOk: 'Permissive' } })
  r.poll({ guardOk: false })
  assert.equal(r.alarms[0].text, 'Permissive open')
  assert.match(r.alarms[0].help, /Restore Permissive/)
})

test('motor and horn together is a fault, not "running"', () => {
  const r = rig()
  r.poll({ motor: true, horn: true })
  assert.equal(r.line.status.code, 'fault')
})

test('held Start is explained only when the PLC exposes its arming bit', () => {
  const r = rig()
  r.poll({ start: true, armed: false })
  assert.equal(r.line.status.code, 'release')
  const { armed, ...tags } = LINE.tags
  const s = rig({ ...LINE, tags })
  s.poll({ start: true, armed: undefined })
  assert.equal(s.line.status.code, 'ready')
})

test('run time counts only while data is continuous', () => {
  const r = rig()
  for (let i = 0; i < 5; i++) r.poll({ motor: true })
  assert.equal(r.line.runMs, 2000)
  r.wait(60000); r.poll({ motor: true })
  assert.equal(r.line.runMs, 2000)
})

test('a restart keeps alarms and counters but not live values', () => {
  const r = rig()
  r.poll(); r.poll({ motor: true }); r.poll({ guardOk: false })
  const saved = JSON.parse(JSON.stringify(engine.snapshot(r.state)))
  const state = engine.restore(saved, [LINE], 100000)
  const line = engine.view(state, [LINE], 100000).lines[0]
  assert.equal(line.status.code, 'waiting')
  assert.equal(line.tags, null)
  assert.equal(line.trips, 1)
  assert.ok(state.alarms['a:guard'])
  assert.equal(Object.keys(engine.restore(saved, [], 0).alarms).length, 0, 'alarms of a removed line are dropped')
})
