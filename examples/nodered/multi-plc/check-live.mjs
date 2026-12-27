// Compares the running HMI with an OPC UA test runtime, step by step.
// It writes the four inputs, so build the test project with writable inputs: HMI_CODESYS_TEST=1 for
// codesys/publish_symbols.py, or inputs without the attribute OPC.UA.DA.Access in TwinCAT.
//   node check-live.mjs codesys opc.tcp://127.0.0.1:4841 http://127.0.0.1:1880
// With active user management, set CHECK_USER and CHECK_PASSWORD to a test login that may write, and the
// thumbprint of the PLC, for example CODESYS_THUMBPRINT. It uses the client certificate of the HMI, from HMI_DATA or .data.
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const require = createRequire(import.meta.url)
const { AttributeIds, StatusCodes } = require('node-opcua')
const { connect } = require('./nodes/opcua-session.js')
const [id, endpoint, hmi] = process.argv.slice(2)
const plc = JSON.parse(readFileSync(new URL('plcs.json', import.meta.url), 'utf8')).plcs.find(p => p.id === id && p.protocol === 'OPC UA')
if (!plc || !endpoint || !hmi) throw new Error('Usage: node check-live.mjs <codesys|sysmac|twincat> <opc.tcp endpoint> <HMI address>')
const { CHECK_USER: user, CHECK_PASSWORD: password, HMI_DATA = '.data' } = process.env
const thumbprint = process.env[`${id.toUpperCase()}_THUMBPRINT`]
const node = tag => ({ nodeId: resolve(plc.nodePrefix + plc.tags[tag]), attributeId: AttributeIds.Value })
const wait = ms => new Promise(resolve => setTimeout(resolve, ms))

const pkiFolder = path.resolve(fileURLToPath(new URL('.', import.meta.url)), HMI_DATA, 'opcua-client-pki', id)
const { session, resolve, close } = await connect({ endpoint, user, password, thumbprint, pkiFolder })
const write = (tag, value) => session.write({ ...node(tag), value: { value: { dataType: 'Boolean', value } } })
const tags = Object.keys(plc.tags)
const readPlc = async () => Object.fromEntries((await session.read(tags.map(node))).map((v, i) => [tags[i], v.value.value]))
const readHmi = async () => (await (await fetch(`${hmi}/api/lines`)).json()).lines.find(l => l.id === id)
let failed = 0

// The HMI can be one poll plus one refresh behind, about 1 s.
async function step (name, change, want, { stop, ms = 1600 } = {}) {
  for (const [tag, value] of Object.entries(change)) {
    const status = await write(tag, value)
    if (status !== StatusCodes.Good) throw new Error(`Cannot write ${tag}: ${status.name}`)
  }
  await wait(ms)
  const [line, actual] = [await readHmi(), await readPlc()]
  const ok = line.status.code === want && tags.every(t => line.tags?.[t] === actual[t]) && (!stop || line.lastStop?.first.join() === stop)
  if (!ok) failed++
  console.log(ok ? 'ok  ' : 'FAIL', name, '->', line.status.label, ok ? '' : JSON.stringify({ hmi: line.tags, plc: actual, lastStop: line.lastStop }))
}

await step('all inputs open', { start: false, stopOk: false, estopOk: false, guardOk: false }, 'blocked')
await step('all permissives healthy', { stopOk: true, estopOk: true, guardOk: true }, 'ready')
await step('Start pressed', { start: true }, 'starting', { ms: 1500 })
await step('Start released, 3 s passed', { start: false }, 'running', { ms: 3000 })
await step('guard opens', { guardOk: false }, 'blocked', { stop: 'Guard' })
await step('Start held while the guard is open', { start: true }, 'blocked')
await step('guard closes with Start held: no restart', { guardOk: true }, 'release')
await step('Start released', { start: false }, 'ready')
await step('Start pressed again', { start: true }, 'starting', { ms: 1500 })
await step('E-stop status opens', { start: false, estopOk: false }, 'blocked', { stop: 'E-stop' })
await step('E-stop status healthy', { estopOk: true }, 'ready')
await step('started again', { start: true }, 'starting', { ms: 1500 })
await step('operator Stop', { start: false, stopOk: false }, 'blocked', { stop: 'Stop' })
await step('Stop healthy', { stopOk: true }, 'ready')
const refused = await write('motor', true)
if (refused === StatusCodes.Good) failed++
console.log(refused === StatusCodes.Good ? 'FAIL' : 'ok  ', 'an output cannot be written ->', refused.name)
await close()
console.log(failed ? `${failed} failed` : 'all steps matched')
process.exitCode = failed ? 1 : 0
