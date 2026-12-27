// Starts one simulated PLC per entry of plcs.json, each on its own protocol, and a local control API.
import http from 'node:http'
import path from 'node:path'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { Plc } from './plc.mjs'
import { serveFins } from './fins.mjs'
import { serveMc1e } from './mc1e.mjs'
import { serveModbus } from './modbus.mjs'
import { serveOpcua } from './opcua.mjs'
import { serveS7 } from './s7.mjs'

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
export const { plcs } = JSON.parse(readFileSync(path.join(ROOT, 'plcs.json'), 'utf8'))
const SERVE = { siemens: serveS7, omron: serveFins, mitsubishi: serveMc1e, delta: serveModbus, codesys: serveOpcua, sysmac: serveOpcua, twincat: serveOpcua }
const INPUTS = ['start', 'stopOk', 'estopOk', 'guardOk']
const SCAN_MS = 20

export async function startSimulators ({ controlPort = 18080, offset = 0, dataDir = path.join(ROOT, '.data') } = {}) {
  const lines = new Map()
  for (const config of plcs) {
    const plc = new Plc(config)
    lines.set(config.id, { plc, server: await SERVE[config.id](plc, config.simPort + offset, config, dataDir) })
  }
  let last = Date.now()
  const timer = setInterval(() => {
    const now = Date.now()
    for (const { plc } of lines.values()) plc.scan(now - last)
    last = now
  }, SCAN_MS)

  const view = () => Object.fromEntries([...lines].map(([id, { plc }]) => [id, { online: plc.online, tags: Object.keys(plc.tags), ...plc.bits }]))
  function apply (id, change) {
    const line = lines.get(id)
    if (!line || !change || typeof change !== 'object') return false
    const entries = Object.entries(change)
    if (!entries.length || !entries.every(([k, v]) => typeof v === 'boolean' && (k === 'online' || (INPUTS.includes(k) && k in line.plc.tags)))) return false
    for (const [key, value] of entries) {
      if (key === 'online') line.plc.online = value
      else line.plc.bits[key] = value
    }
    return true
  }

  const control = http.createServer((req, res) => {
    const reply = (code, body) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(body)) }
    if (req.method === 'GET' && req.url === '/lines') return reply(200, view())
    // A JSON content type forces a CORS preflight, so another web page cannot post here.
    if (req.method !== 'POST' || !req.url.startsWith('/lines/') || req.headers['content-type'] !== 'application/json') return reply(404, { error: 'not found' })
    let body = ''
    req.on('data', d => { body += d; if (body.length > 1000) req.destroy() })
    req.on('end', () => {
      let change
      try { change = JSON.parse(body) } catch { return reply(400, { error: 'invalid JSON' }) }
      apply(req.url.slice(7), change) ? reply(200, view()) : reply(400, { error: 'unknown line or input' })
    })
  })
  await new Promise((resolve, reject) => { control.once('error', reject); control.listen(controlPort, '127.0.0.1', resolve) })
  return {
    apply,
    view,
    async close () {
      clearInterval(timer)
      control.close()
      for (const { server } of lines.values()) await server.close()
    }
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  await startSimulators()
  console.log('PLC simulators ready:', plcs.map(p => `${p.id} 127.0.0.1:${p.simPort} (${p.protocol})`).join(', '))
}
