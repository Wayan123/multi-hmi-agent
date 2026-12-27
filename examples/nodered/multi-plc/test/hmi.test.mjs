// Runs the published flows in Node-RED against the protocol simulators, using the real PLC nodes.
import assert from 'node:assert/strict'
import { spawn, spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { after, before, test } from 'node:test'
import { build } from '../build.mjs'
import { plcs, ROOT, startSimulators } from '../sim/index.mjs'

const PORT = 21880
const CONTROL = 28080
const all = plcs.map(p => p.id)
const data = mkdtempSync(path.join(tmpdir(), 'hmi-test-'))
const clean = Object.fromEntries(Object.entries(process.env).filter(([name]) => !name.startsWith('HMI_')))
const env = { ...clean, HMI_PORT: String(PORT), HMI_SIMULATOR: '1', HMI_SIM_PORT: String(CONTROL), HMI_SIM_OFFSET: '10000', HMI_DATA: data, HMI_LOG: 'error', XDG_CONFIG_HOME: data, APPDATA: data, LOCALAPPDATA: data }
let sim
let nodeRed
let output = ''

const lines = async () => Object.fromEntries((await (await fetch(`http://127.0.0.1:${PORT}/api/lines`)).json()).lines.map(l => [l.id, l]))
const set = (id, change) => fetch(`http://127.0.0.1:${CONTROL}/lines/${id}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(change) }).then(r => assert.equal(r.status, 200))
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

async function until (what, check, ms = 15000) {
  let last
  for (const end = Date.now() + ms; Date.now() < end; await sleep(100)) {
    try { last = await lines(); if (all.every(id => check(last[id]))) return last } catch (error) { last = error }
  }
  const seen = last instanceof Error ? last.message : JSON.stringify(Object.values(last).map(l => [l.id, l.status, l.tags]))
  assert.fail(`Timed out: ${what}. Last: ${seen}\n${output.slice(-3000)}`)
}
const reach = code => until(`every line ${code}`, l => l.status.code === code)

before(async () => {
  sim = await startSimulators({ controlPort: CONTROL, offset: 10000, dataDir: data })
  nodeRed = spawn(process.execPath, ['node_modules/node-red/red.js', '--settings', 'settings.cjs'], { cwd: ROOT, env })
  for (const stream of [nodeRed.stdout, nodeRed.stderr]) stream.on('data', d => { output += d })
  await until('every line ready', l => l.status.code === 'ready', 60000)
})
after(async () => {
  const gone = new Promise(resolve => nodeRed.once('exit', resolve))
  nodeRed.kill('SIGTERM')
  await gone
  await sim.close()
  rmSync(data, { recursive: true, force: true, maxRetries: 5 })
})

test('every protocol reads each input, output and work bit into the right tag', async () => {
  for (const tag of ['stopOk', 'estopOk', 'guardOk']) {
    const has = id => tag in plcs.find(p => p.id === id).tags
    for (const id of all.filter(has)) await set(id, { [tag]: false })
    const seen = await until(`${tag} open`, l => !has(l.id) || l.tags[tag] === false)
    for (const id of all.filter(has)) {
      for (const other of ['stopOk', 'estopOk', 'guardOk']) if (other !== tag && other in seen[id].tags) assert.equal(seen[id].tags[other], true, `${id} ${other}`)
      await set(id, { [tag]: true })
    }
    await reach('ready')
  }
  for (const id of all) await set(id, { start: true })
  const starting = await reach('starting')
  for (const id of all) assert.deepEqual([starting[id].tags.start, starting[id].tags.horn, starting[id].tags.motor], [true, true, false], id)
  assert.equal(starting.omron.tags.armed, false)
  assert.equal(starting.delta.tags.armed, true)
  const running = await reach('running')
  for (const id of all) assert.deepEqual([running[id].tags.horn, running[id].tags.motor], [false, true], id)
  for (const id of all) await set(id, { start: false })
})

test('a guard trip names its cause, and every line recovers after its network drops', async () => {
  for (const id of all) await set(id, { guardOk: false })
  const blocked = await reach('blocked')
  for (const id of all) assert.deepEqual(blocked[id].lastStop.first, [id === 'omron' ? 'Permissive' : 'Guard'], id)
  for (const id of all) await set(id, { online: false })
  const offline = await reach('offline')
  for (const id of all) assert.equal(offline[id].live, false, id)
  for (const id of all) await set(id, { online: true, guardOk: true })
  await until('every line ready again', l => l.status.code === 'ready', 40000)
})

test('the published flows match the sources and contain no node that can write to a PLC', () => {
  const flows = JSON.parse(readFileSync(path.join(ROOT, 'flows.json'), 'utf8'))
  assert.deepEqual(flows, build())
  const reads = new Set(['s7 endpoint', 's7 in', 'FINS Connection', 'FINS Read Multiple', 'MC Protocol Connection', 'MC Read', 'modbus-client', 'modbus-getter', 'OpcUa-Endpoint', 'OpcUa-Client'])
  const core = /^(tab|ui-.*|inject|function|change|catch|link in|link out|http in|http response|http request)$/
  assert.deepEqual(flows.map(n => n.type).filter(t => !reads.has(t) && !core.test(t)), [])
  assert.ok(flows.filter(n => n.type === 'OpcUa-Client').every(n => n.action === 'readmultiple'))
})

test('live flows keep only the chosen PLCs and drop the simulator', () => {
  const flows = build({ lines: ['delta'], live: true })
  assert.deepEqual(flows.filter(n => n.type === 'tab').map(n => n.label), ['HMI core', 'Delta DVP-SS2'])
  assert.ok(!JSON.stringify(flows).includes('sim-') && !flows.some(n => n.type === 'http request'))
  assert.throws(() => build({ lines: ['delta', 'nope'] }), /Unknown PLC: nope/)
})

test('unsafe settings stop the start with a clear reason', () => {
  const load = extra => spawnSync(process.execPath, ['-e', "require('./settings.cjs')"], { cwd: ROOT, encoding: 'utf8', env: { ...clean, ...extra } })
  assert.match(load({ HMI_BIND: '0.0.0.0' }).stderr, /HMI_USER and HMI_PASSWORD_HASH/)
  assert.match(load({ HMI_SIMULATOR: '0' }).stderr, /include the simulator page/)
  assert.equal(load({}).status, 0)
  // Simulator mode must not contact a real address left in the environment.
  const host = spawnSync(process.execPath, ['-e', "require('./settings.cjs'); console.log(process.env.DELTA_HOST)"], { cwd: ROOT, encoding: 'utf8', env: { ...clean, DELTA_HOST: '10.0.0.5' } })
  assert.equal(host.stdout.trim(), '127.0.0.1')
})
