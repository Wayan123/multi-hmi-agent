// Builds a read-only signal page from signal lists, such as signals.csv of the multi-plc-agent examples.
//   node signals.mjs delta=signals.csv                                      preview, writes nothing
//   node signals.mjs siemens=a.csv omron=b.csv --out live-flows-line1.json  writes a new flow file
import { readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { parseAddress, reader } from './drivers.mjs'
import { allPlcs, flowId as id, newFlow, read } from './flow.mjs'

const MAX_SIGNALS = 500
const MAX_BYTES = 1024 * 1024
const COLUMNS = { name: ['signal', 'name'], address: ['reference', 'address'], type: ['data_type', 'type'], role: ['role'], unit: ['unit'], description: ['description', 'meaning'] }

function csvRows (text) {
  const rows = [[]]
  let cell = ''
  let quoted = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (quoted) {
      if (c !== '"') cell += c
      else if (text[i + 1] === '"') cell += text[++i]
      else quoted = false
    } else if (c === '"' && !cell) quoted = true
    else if (c === ',') { rows.at(-1).push(cell); cell = '' } else if (c === '\n') { rows.at(-1).push(cell); cell = ''; rows.push([]) } else if (c !== '\r') cell += c
  }
  if (quoted) throw new Error('A quoted cell is not closed')
  rows.at(-1).push(cell)
  return rows.map(row => row.map(value => value.trim())).filter(row => row.some(Boolean))
}

/** Signals of a CSV file with a header row. Needs a name, an address and a data type column. */
export function parseSignals (text) {
  const [header = [], ...rows] = csvRows(text.replace(/^\uFEFF/, ''))
  const at = Object.fromEntries(Object.entries(COLUMNS).map(([key, names]) => [key, header.findIndex(h => names.includes(h.toLowerCase()))]))
  const missing = ['name', 'address', 'type'].filter(key => at[key] < 0)
  if (missing.length) throw new Error(`The header has no ${missing.map(key => `"${COLUMNS[key].join('" or "')}"`).join(' and no ')} column`)
  if (!rows.length) throw new Error('The list has no signals')
  if (rows.length > MAX_SIGNALS) throw new Error(`The list has ${rows.length} signals; the limit is ${MAX_SIGNALS}`)
  const names = new Set()
  return rows.map((row, i) => {
    const value = key => row[at[key]] || ''
    const name = value('name')
    if (!name) throw new Error(`Signal ${i + 1} has no name`)
    if (names.has(name)) throw new Error(`The signal ${name} is listed twice`)
    names.add(name)
    const role = value('role').toLowerCase()
    return { name, address: value('address'), type: value('type').toUpperCase(), role: ['input', 'output'].includes(role) ? role : '', unit: value('unit'), description: value('description') }
  })
}

/** Flows and a report for { <plc id>: signals }. A signal the protocol cannot read is reported, never guessed. */
export function buildSignals (lists) {
  const all = allPlcs()
  const unknown = Object.keys(lists).filter(key => !all.some(p => p.id === key))
  if (unknown.length || !Object.keys(lists).length) throw new Error(`Unknown PLC: ${unknown.join(', ') || '(none given)'}. Choose from ${all.map(p => p.id).join(', ')}`)
  const plcs = all.filter(p => Object.hasOwn(lists, p.id)).map(plc => {
    const signals = []
    const skipped = []
    lists[plc.id].forEach((signal, i) => {
      // Some lists give a symbol and an address, for example "State.Enabled / %I0.0". Use the first one this PLC can read.
      const reasons = []
      for (const address of signal.address.split(' / ')) {
        try {
          parseAddress(plc, address, signal.type)
          signals.push({ ...signal, address, key: `s${i}` })
          return
        } catch (error) { reasons.push(error.message) }
      }
      skipped.push({ name: signal.name, address: signal.address, reason: reasons.at(-1) })
    })
    if (!signals.length) throw new Error(`${plc.name}: none of the signals can be read. ${skipped[0].name} (${skipped[0].address}): ${skipped[0].reason}`)
    let driver
    try { driver = reader(plc, signals, { partial: true }) } catch (error) { throw new Error(`${plc.name}: ${error.message}`) }
    return { plc, signals, skipped, driver }
  })

  const { nodes, add, tab, func, page, group, template, plcTab } = newFlow()
  const core = tab('core', 'Signals', 'Receives samples from every PLC tab and feeds the signal page. It has no connection back to a PLC.')
  const configs = plcs.map(({ plc, signals, skipped }) => ({ id: plc.id, name: plc.name, protocol: plc.protocol, hostEnv: plc.hostEnv, portEnv: plc.portEnv, signals, skipped }))
  add('in-samples', { type: 'link in', z: core, name: 'PLC samples', links: plcs.map(({ plc }) => id(`out-${plc.id}`)), x: 95, y: 60, wires: [[id('signals')]] })
  add('tick', { type: 'inject', z: core, name: 'Every 0.5 s', props: [{ p: 'topic', vt: 'str' }], repeat: '0.5', crontab: '', once: true, onceDelay: 0.5, topic: 'tick', x: 130, y: 120, wires: [[id('signals')]] })
  add('signals', func(core, 'Signals', `${read('src/signals.js').replace(/\nif \(typeof module[^\n]*\n/, '\n')}
// ---- Node-RED glue ----
const configs = context.get('configs')
const state = context.get('state')
const now = Date.now()
if (msg.topic === 'sample') return sample(state, msg.line, msg.tags, now)
if (msg.topic === 'problem') return problem(state, msg.line, msg.problem, now)
const data = view(state, configs, now)
global.set('signals', data)
return { payload: data }`, {
    initialize: `const configs = ${JSON.stringify(configs)}
for (const c of configs) {
  c.endpoint = \`\${env.get(c.hostEnv) || ''}:\${env.get(c.portEnv) || ''}\`
  delete c.hostEnv
  delete c.portEnv
}
context.set('configs', configs)
context.set('state', {})`,
    x: 340, y: 100, wires: [[id('tpl-signals')]]
  }))
  template(core, 'signals', group('signals', page('signals', 'Signals', 'format-list-bulleted', 1), 'Signals', 1), 'signals.vue', 570, 100)
  add('api-in', { type: 'http in', z: core, name: 'GET /api/signals', url: '/api/signals', method: 'get', upload: false, skipBodyParsing: false, swaggerDoc: '', x: 130, y: 200, wires: [[id('api-fn')]] })
  add('api-fn', func(core, 'Current values', "const data = global.get('signals')\nmsg.statusCode = data ? 200 : 503\nmsg.payload = data || { error: 'starting' }\nreturn msg", { x: 340, y: 200, wires: [[id('api-out')]] }))
  add('api-out', { type: 'http response', z: core, name: '', statusCode: '', headers: { 'cache-control': 'no-store' }, x: 550, y: 200, wires: [] })
  for (const { plc, signals, driver } of plcs) plcTab(plc, driver, `${plc.protocol}, read only, ${signals.length} signals.\n\n${plc.setup}`)

  const report = plcs.map(({ plc, signals, skipped, driver }) => ({
    id: plc.id, name: plc.name, protocol: plc.protocol, signals: signals.length, reads: driver.chain.filter(n => n.type !== 'change').length, skipped,
    settings: [plc.hostEnv, plc.portEnv, ...(plc.protocol === 'OPC UA' ? ['USER', 'PASSWORD', 'THUMBPRINT'].map(name => `${plc.id.toUpperCase()}_${name}`) : [])]
  }))
  return { nodes, report }
}

function main () {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: { out: { type: 'string' }, json: { type: 'boolean' } } })
  const lists = {}
  for (const source of positionals) {
    const [, plc, file] = /^([a-z]+)=(.+)$/s.exec(source) || []
    if (!plc) throw new Error(`Write each list as <plc>=<file>, for example delta=signals.csv, not ${source}`)
    if (Object.hasOwn(lists, plc)) throw new Error(`${plc} is given twice`)
    try {
      if (statSync(file).size > MAX_BYTES) throw new Error('The file is larger than 1 MB')
      lists[plc] = parseSignals(readFileSync(file, 'utf8'))
    } catch (error) { throw new Error(`${file}: ${error.message}`) }
  }
  const { nodes, report } = buildSignals(lists)
  if (values.out) writeFileSync(values.out, JSON.stringify(nodes, null, 2) + '\n', { flag: 'wx' }) // never replaces a file
  if (values.json) return console.log(JSON.stringify({ plcs: report, written: values.out ? path.resolve(values.out) : null }))
  for (const p of report) {
    console.log(`${p.name}: ${p.signals} signals in ${p.reads} reads. Settings in .env: ${p.settings.join(', ')}`)
    for (const s of p.skipped) console.log(`  not read: ${s.name} (${s.address}): ${s.reason}`)
  }
  console.log(values.out ? `Written: ${values.out}. Set HMI_SIMULATOR=0 and HMI_FLOWS=${values.out} in .env, then run: npm start` : 'Preview only. Add --out <new file> to write the flows.')
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try { main() } catch (error) {
    console.error(error.code === 'EEXIST' ? `${error.path} already exists. Choose a new file name.` : error.message)
    process.exitCode = 1
  }
}
