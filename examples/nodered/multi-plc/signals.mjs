// Builds a read-only signal page from signal lists, such as signals.csv of the multi-plc-agent examples.
//   node signals.mjs delta=signals.csv                                      preview, writes nothing
//   node signals.mjs siemens=a.csv omron=b.csv --out live-flows-line1.json  writes a new flow file
import { readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { parseAddress, reader } from './drivers.mjs'
import { allPlcs, flowId as id, newFlow, runCommand, save, source } from './flow.mjs'

const MAX_SIGNALS = 500
const MAX_BYTES = 1024 * 1024
const COLUMNS = { name: ['signal', 'name'], address: ['reference', 'address'], type: ['data_type', 'type'], role: ['role'], unit: ['unit'], description: ['description', 'meaning'], valid: ['valid_signal'], alarm: ['alarm'] }
const RANGE = ['raw_min', 'raw_max', 'value_min', 'value_max']
for (const key of ['factor', 'offset', ...RANGE, 'alarm_low', 'alarm_high']) COLUMNS[key] = [key]
const LIMITS = { INT: [-32768, 32767], UINT: [0, 65535], WORD: [0, 65535], DINT: [-(2 ** 31), 2 ** 31 - 1], UDINT: [0, 2 ** 32 - 1], DWORD: [0, 2 ** 32 - 1], REAL: [-Infinity, Infinity] }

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

/** Numbers of the given columns that are filled in. */
function numbers (value, keys) {
  const given = {}
  for (const key of keys) {
    const text = value(key)
    if (!text) continue
    if (!/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(text) || !Number.isFinite(+text)) throw new Error(`${key} must be a number such as 0.1, not ${text}`)
    given[key] = +text
  }
  return given
}

/** Scale of one signal: shown value = raw * factor + offset. Undefined without scale columns; an incomplete or doubtful scale is refused. */
function parseScale (value, type, unit) {
  const given = numbers(value, ['factor', 'offset', ...RANGE])
  if (!Object.keys(given).length) return
  if (!LIMITS[type]) throw new Error(`the data type ${type || '(empty)'} cannot have a scale`)
  if (/^[\d.]+\s/.test(unit)) throw new Error(`the unit "${unit}" already has a factor. Write only the unit, and the factor in its own column`)
  const places = n => [0, 1, 2, 3, 4, 5].find(d => +n.toFixed(d) === n) ?? 6
  const steps = n => Math.max(0, Math.ceil(-Math.log10(Math.abs(n)) - 1e-9)) // decimals that show one raw step
  if (!RANGE.some(key => key in given)) {
    const { factor = 1, offset = 0 } = given
    if (!factor) throw new Error('factor must not be 0')
    const decimals = Math.min(6, Math.max(Math.min(places(factor), steps(factor) + 1), Math.min(places(offset), 3)))
    return { factor, offset, decimals: type === 'REAL' ? Math.max(decimals, 2) : decimals }
  }
  if ('factor' in given || 'offset' in given) throw new Error('use factor and offset, or the four range columns, not both')
  const missing = RANGE.filter(key => !(key in given))
  if (missing.length) throw new Error(`the scale also needs ${missing.join(' and ')}`)
  const { raw_min: min, raw_max: max, value_min: low, value_max: high } = given
  if (min >= max) throw new Error('raw_min must be lower than raw_max. To reverse a signal, swap value_min and value_max')
  if (low === high) throw new Error('value_min and value_max must differ')
  if (min < LIMITS[type][0] || max > LIMITS[type][1]) throw new Error(`the raw range ${min} to ${max} does not fit the type ${type}`)
  const factor = (high - low) / (max - min)
  const digits = Math.min(6, Math.max(0, 3 - Math.floor(Math.log10(Math.abs(high - low))))) // four digits over the whole range
  return { factor, offset: low - min * factor, decimals: type === 'REAL' ? digits : Math.min(digits, steps(factor)), min, max }
}

/** Alarm limits of one signal, in the unit it is shown in. A limit that can never be reached is refused. */
function parseLimits (value, type, scale) {
  const { alarm_low: low, alarm_high: high } = numbers(value, ['alarm_low', 'alarm_high'])
  if (low === undefined && high === undefined) return
  if (!LIMITS[type]) throw new Error(`the data type ${type || '(empty)'} cannot have an alarm limit`)
  if (value('alarm')) throw new Error('alarm is off, but the signal has an alarm limit. Remove one of them')
  if (low >= high) throw new Error('alarm_low must be lower than alarm_high')
  const { factor = 1, offset = 0, min = LIMITS[type][0], max = LIMITS[type][1] } = scale || {}
  const [from, to] = [min * factor + offset, max * factor + offset].map(n => +n.toPrecision(12)).sort((a, b) => a - b)
  for (const [name, at] of [['alarm_low', low], ['alarm_high', high]]) if (at < from || at > to) throw new Error(`${name} ${at} is outside the values this signal can have, ${from} to ${to}`)
  return { ...(low !== undefined && { low }), ...(high !== undefined && { high }) }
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
  const signals = rows.map((row, i) => {
    const value = key => row[at[key]] || ''
    const name = value('name')
    if (!name) throw new Error(`Signal ${i + 1} has no name`)
    if (names.has(name)) throw new Error(`The signal ${name} is listed twice`)
    names.add(name)
    const role = value('role').toLowerCase()
    const [type, unit] = [value('type').toUpperCase(), value('unit')]
    const alarm = value('alarm').toLowerCase()
    let scale, limits
    try {
      if (alarm && alarm !== 'off') throw new Error(`alarm must be off or empty, not ${value('alarm')}`)
      scale = parseScale(value, type, unit)
      limits = parseLimits(value, type, scale)
    } catch (error) { throw new Error(`Signal ${name}: ${error.message}`) }
    return { name, address: value('address'), type, role: ['input', 'output'].includes(role) ? role : '', unit, description: value('description'), ...(scale && { scale }), ...(limits && { limits }), ...(alarm && { alarm }), ...(value('valid') && { valid: value('valid') }) }
  })
  for (const { name, valid } of signals) {
    if (!valid) continue
    if (valid === name) throw new Error(`Signal ${name}: valid_signal must name another signal`)
    if (signals.find(s => s.name === valid)?.type !== 'BOOL') throw new Error(`Signal ${name}: valid_signal ${valid} is not a BOOL signal of this list`)
  }
  return signals
}

/** Flows and a report for { <plc id>: signals }. A signal the protocol cannot read is reported, never guessed. */
export function buildSignals (lists) {
  const all = allPlcs()
  const unknown = Object.keys(lists).filter(key => !all.some(p => p.id === key))
  if (unknown.length || !Object.keys(lists).length) throw new Error(`Unknown PLC: ${unknown.join(', ') || '(none given)'}. Choose from ${all.map(p => p.id).join(', ')}`)
  const plcs = all.filter(p => Object.hasOwn(lists, p.id)).map(plc => {
    let signals = []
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
    // Without its valid signal, a value cannot be trusted. Do not show it.
    const keys = new Map(signals.map(s => [s.name, s.key]))
    signals = signals.filter(s => {
      if (!s.valid || keys.has(s.valid)) return true
      skipped.push({ name: s.name, address: s.address, reason: `its valid signal ${s.valid} cannot be read` })
      return false
    }).map(s => s.valid ? { ...s, validKey: keys.get(s.valid) } : s)
    if (!signals.length) throw new Error(`${plc.name}: none of the signals can be read. ${skipped[0].name} (${skipped[0].address}): ${skipped[0].reason}`)
    let driver
    try { driver = reader(plc, signals, { partial: true }) } catch (error) { throw new Error(`${plc.name}: ${error.message}`) }
    return { plc, signals, skipped, driver }
  })

  const { nodes, add, tab, func, page, group, template, alarmPage, plcTab } = newFlow()
  const core = tab('core', 'Signals', 'Receives samples from every PLC tab, works out alarms, and feeds the pages. It has no connection back to a PLC.')
  const configs = plcs.map(({ plc, signals, skipped }) => ({ id: plc.id, name: plc.name, protocol: plc.protocol, hostEnv: plc.hostEnv, portEnv: plc.portEnv, signals, skipped }))
  add('in-samples', { type: 'link in', z: core, name: 'PLC samples', links: plcs.map(({ plc }) => id(`out-${plc.id}`)), x: 95, y: 60, wires: [[id('signals')]] })
  add('tick', { type: 'inject', z: core, name: 'Every 0.5 s', props: [{ p: 'topic', vt: 'str' }], repeat: '0.5', crontab: '', once: true, onceDelay: 0.5, topic: 'tick', x: 130, y: 120, wires: [[id('signals')]] })
  add('signals', func(core, 'Signals', `${source('alarms.js', 'signals.js', 'trends.js')}
// ---- Node-RED glue ----
const configs = context.get('configs')
const samples = context.get('samples')
const now = Date.now()
if (msg.topic === 'sample') return sample(samples, msg.line, msg.tags, msg.refused, now)
if (msg.topic === 'problem') return problem(samples, msg.line, msg.problem, now)
const values = view(samples, configs, now)
let state = context.get('alarms')
if (!state) {
  state = alarmState(context.get('saved', 'disk'), values, now)
  context.set('alarms', state)
}
${runCommand}
const raised = check(state, values, now)
${save('{ alarms: state.alarms, events: state.events }')}
const trends = global.get('trends') || newTrends()
record(trends, values, now)
global.set('trends', trends)
const list = listed(state, configs)
global.set('signals', { ...values, ...list })
return [{ payload: { ...values, alarms: list.alarms } }, { payload: { ...list, plcs: configs.map(({ id, name }) => ({ id, name })) } }, notice(state, raised, configs, now)]`, {
    outputs: 3,
    initialize: `const configs = ${JSON.stringify(configs)}
for (const c of configs) {
  c.endpoint = \`\${env.get(c.hostEnv) || ''}:\${env.get(c.portEnv) || ''}\`
  delete c.hostEnv
  delete c.portEnv
}
context.set('configs', configs)
context.set('samples', {})
global.set('trends', undefined)
context.set('alarms', undefined)`,
    x: 340, y: 100, wires: [[id('tpl-signals')], [id('tpl-alarms')], [id('notice')]]
  }))
  template(core, 'signals', group('signals', page('signals', 'Signals', 'format-list-bulleted', 1), 'Signals', 1), 'signals.vue', 610, 40)
  alarmPage(core, id('signals'), 2)
  if (plcs.some(({ signals }) => signals.some(s => s.type !== 'BOOL'))) {
    template(core, 'trends', group('trends', page('trends', 'Trends', 'chart-line', 3), 'Trends', 1), 'trends.vue', 610, 340)
    add('trends-in', { type: 'http in', z: core, name: 'GET /api/trends', url: '/api/trends', method: 'get', upload: false, skipBodyParsing: false, swaggerDoc: '', x: 130, y: 340, wires: [[id('trends-fn')]] })
    add('trends-fn', func(core, 'Trends', `${source('trends.js')}
const trends = global.get('trends')
const { signal, format, decimal, minutes = '60' } = msg.req.query
const keys = signal === undefined ? null : [signal].flat().map(String)
msg.statusCode = 200
if (!trends) {
  msg.statusCode = 503
  msg.payload = { error: 'starting' }
} else if (format !== 'csv') msg.payload = trendData(trends, keys, Date.now())
else if (!keys || !keys.some(key => trends.series.has(key)) || !/^([1-9]|[1-5][0-9]|60)$/.test(minutes)) {
  msg.statusCode = 400
  msg.payload = { error: 'Name at least one signal of /api/trends, and 1 to 60 minutes' }
} else {
  const { name, text } = trendCsv(trends, keys, +minutes, Date.now(), decimal === 'comma')
  msg.payload = text
  msg.headers = { 'content-type': 'text/csv; charset=utf-8', 'content-disposition': \`attachment; filename="\${name}"\` }
}
return msg`, { x: 340, y: 340, wires: [[id('api-out')]] }))
  }
  add('api-in', { type: 'http in', z: core, name: 'GET /api/signals', url: '/api/signals', method: 'get', upload: false, skipBodyParsing: false, swaggerDoc: '', x: 130, y: 280, wires: [[id('api-fn')]] })
  add('api-fn', func(core, 'Current values', "const data = global.get('signals')\nmsg.statusCode = data ? 200 : 503\nmsg.payload = data || { error: 'starting' }\nreturn msg", { x: 340, y: 280, wires: [[id('api-out')]] }))
  add('api-out', { type: 'http response', z: core, name: '', statusCode: '', headers: { 'cache-control': 'no-store' }, x: 550, y: 280, wires: [] })
  for (const { plc, signals, driver } of plcs) plcTab(plc, driver, `${plc.protocol}, read only, ${signals.length} signals.\n\n${plc.setup}`)

  const report = plcs.map(({ plc, signals, skipped, driver }) => ({
    id: plc.id, name: plc.name, protocol: plc.protocol, signals: signals.length, scaled: signals.filter(s => s.scale).length, validated: signals.filter(s => s.valid).length, alarmed: signals.filter(s => s.alarm !== 'off' && (s.limits || s.valid || s.scale?.min !== undefined)).length, reads: driver.reads, skipped,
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
    console.log(`${p.name}: ${p.signals} signals in ${p.reads} reads, ${p.scaled} with a scale, ${p.validated} with a valid signal, ${p.alarmed} with alarms. Settings in .env: ${p.settings.join(', ')}`)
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
