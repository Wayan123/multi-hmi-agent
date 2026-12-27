// Signal lists: parsing, address checks, and real reads through Node-RED from the protocol simulators.
import assert from 'node:assert/strict'
import { spawn, spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { after, test } from 'node:test'
import { parseAddress, reader } from '../drivers.mjs'
import { buildSignals, parseSignals } from '../signals.mjs'
import { plcs, ROOT } from '../sim/index.mjs'
import { serveFins } from '../sim/fins.mjs'
import { serveMc1e } from '../sim/mc1e.mjs'
import { serveModbus } from '../sim/modbus.mjs'
import { serveOpcua } from '../sim/opcua.mjs'
import { serveS7 } from '../sim/s7.mjs'

const { problem, sample, view } = createRequire(import.meta.url)('../src/signals.js')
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
  const names = rows => reader(plc('mitsubishi'), rows.map(([address, type], i) => ({ key: `s${i}`, address, type }))).chain.filter(n => n.type === 'MC Read').map(n => n.address)
  assert.deepEqual(names([['X10', 'BOOL'], ['X7', 'BOOL'], ['X12', 'BOOL']]), ['X7,2', 'X12,1'])
  assert.deepEqual(names([['D10', 'DINT'], ['D12', 'INT'], ['D11', 'INT']]), ['D10,3'])
  assert.throws(() => names(Array.from({ length: 17 }, (_, i) => [`M${i * 2}`, 'BOOL'])), /need 17 separate reads/)
})

test('values are hidden once they are old, and the cause is shown', () => {
  const state = {}
  const config = [{ id: 'delta', name: 'Delta', skipped: [], signals: [{ key: 's0', name: 'A' }, { key: 's1', name: 'B' }] }]
  const now = 1e6
  sample(state, 'delta', { s0: true, s1: NaN }, now)
  assert.deepEqual(view(state, config, now + 3000).plcs[0].signals, [{ name: 'A', value: true }, { name: 'B', value: null }])
  const old = view(state, config, now + 3001).plcs[0]
  assert.deepEqual([old.live, old.signals[0].value, old.reason], [false, null, 'No valid data from the PLC'])
  sample(state, 'delta', { s0: undefined }, now + 4000)
  assert.equal(view(state, config, now + 4000).plcs[0].live, false)
  problem(state, 'delta', { reason: 'The PLC refused the login', action: 'Check the user.' }, now + 5000)
  assert.equal(view(state, config, now + 5000).plcs[0].reason, 'The PLC refused the login')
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
  assert.ok(flows.some(n => n.type === 'modbus-getter') && !/write|simulator/i.test(flows.map(n => n.type + n.name).join()))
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
  for (const [address, type, value] of values) type === 'BOOL' ? value && bits.add(address) : put(address, type, value)
  return {
    online: true,
    word: address => words[address] ?? 0xdead,
    at (address) {
      const [, byte, bit] = /^(.*)\.(\d+)$/.exec(address) || []
      return bits.has(address) || !!((bytes[byte] ?? 0) >> +bit & 1 && byte in bytes)
    }
  }
}

test('every protocol returns the exact value of each data type through Node-RED', { timeout: 90000 }, async () => {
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
  const servers = [
    await serveS7(memories.siemens, ports.siemens), await serveFins(memories.omron, ports.omron),
    await serveMc1e(memories.mitsubishi, ports.mitsubishi), await serveModbus(memories.delta, ports.delta),
    await serveOpcua(memories.twincat, ports.twincat, { nodePrefix: plc('twincat').nodePrefix, tags: { a: 'Run', b: 'Count', c: 'Speed' }, types: { b: 'Int16', c: 'Float' } }, data)
  ]
  const lists = Object.fromEntries(Object.entries(cases).map(([id, rows]) => [id, list([...rows.map(([a, t], i) => [`${id}${i}`, a, t]), ...(id === 'twincat' ? [['hidden', 'NotPublished', 'BOOL']] : [])])]))
  const flows = path.join(data, 'live.json')
  writeFileSync(flows, JSON.stringify(buildSignals(lists).nodes))
  const clean = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^(HMI|CODESYS|SYSMAC|TWINCAT)_/.test(name)))
  const env = { ...clean, HMI_SIMULATOR: '0', HMI_FLOWS: flows, HMI_DATA: path.join(data, 'node-red'), HMI_PORT: '22880', HMI_LOG: 'error' }
  for (const [id, port] of Object.entries(ports)) Object.assign(env, { [plc(id).hostEnv]: '127.0.0.1', [plc(id).portEnv]: String(port) })
  let output = ''
  const nodeRed = spawn(process.execPath, ['node_modules/node-red/red.js', '--settings', 'settings.cjs'], { cwd: ROOT, env })
  for (const stream of [nodeRed.stdout, nodeRed.stderr]) stream.on('data', d => { output += d })
  let last
  const until = async check => {
    for (const end = Date.now() + 40000; Date.now() < end; await new Promise(resolve => setTimeout(resolve, 200))) {
      try { last = Object.fromEntries((await (await fetch('http://127.0.0.1:22880/api/signals')).json()).plcs.map(p => [p.id, p])); if (check(last)) return last } catch {}
    }
    assert.fail(`Timed out. Last: ${JSON.stringify(last)}\n${output.slice(-2000)}`)
  }
  try {
    const seen = await until(all => Object.values(all).every(p => p.live))
    for (const [id, rows] of Object.entries(cases)) {
      assert.deepEqual(seen[id].signals.filter(s => s.name !== 'hidden').map(s => [s.address, s.value]), rows.map(([a, , v]) => [a, v]), id)
    }
    assert.equal(seen.twincat.signals.at(-1).value, null)
    for (const id of ['siemens', 'omron', 'mitsubishi', 'delta']) memories[id].online = false
    const down = await until(all => ['siemens', 'omron', 'mitsubishi', 'delta'].every(id => !all[id].live))
    assert.ok(down.delta.signals.every(s => s.value === null) && down.twincat.live)
  } finally {
    const gone = new Promise(resolve => nodeRed.once('exit', resolve))
    nodeRed.kill('SIGTERM')
    await gone
    for (const server of servers) await server.close()
  }
})
