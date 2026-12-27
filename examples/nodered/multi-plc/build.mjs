// Builds flows.json from plcs.json, src/engine.js and the Vue templates in src/ui.
//   node build.mjs                                        all PLCs plus the simulator page
//   node build.mjs --lines siemens,delta --live --out my-flows.json
import { writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { reader } from './drivers.mjs'
import { allPlcs, flowId as id, newFlow, read, ROOT } from './flow.mjs'

export function build ({ lines, live = false } = {}) {
  const all = allPlcs()
  const unknown = (lines || []).filter(name => !all.some(p => p.id === name))
  if (unknown.length || (lines && !lines.length)) throw new Error(`Unknown PLC: ${unknown.join(', ') || '(empty list)'}. Choose from ${all.map(p => p.id).join(', ')}`)
  const plcs = lines ? all.filter(p => lines.includes(p.id)) : all
  const { nodes, ui, add, tab, func, page, group, template, plcTab } = newFlow()
  const pages = { lines: page('lines', 'Lines', 'factory', 1), alarms: page('alarms', 'Alarms', 'bell-outline', 2), connections: page('connections', 'Connections', 'lan-connect', 3) }

  // HMI core
  const core = tab('core', 'HMI core', 'Receives samples from every PLC tab, works out status and alarms, and feeds the dashboard. It has no connection back to a PLC.')
  const engineId = id('engine')
  add('in-samples', { type: 'link in', z: core, name: 'PLC samples', links: plcs.map(p => id(`out-${p.id}`)), x: 95, y: 60, wires: [[engineId]] })
  add('tick', { type: 'inject', z: core, name: 'Every 0.5 s', props: [{ p: 'topic', vt: 'str' }], repeat: '0.5', crontab: '', once: true, onceDelay: 0.5, topic: 'tick', x: 130, y: 120, wires: [[engineId]] })
  const configs = plcs.map(({ id: key, name, cpu, protocol, tags, labels, hostEnv, portEnv }) => ({ id: key, name, cpu, protocol, tags, labels, hostEnv, portEnv }))
  add('engine', func(core, 'Engine', `${read('src/engine.js').replace(/\nif \(typeof module[^\n]*\n/, '\n')}
// ---- Node-RED glue ----
const configs = context.get('configs')
const now = Date.now()
let state = context.get('state')
if (!state) {
  state = restore(context.get('saved', 'disk'), configs, now)
  context.set('state', state)
}
if (msg.topic === 'sample') {
  const config = configs.find(c => c.id === msg.line)
  const refused = Object.entries(msg.refused || {})
  if (!config) return
  if (refused.length) problem(state, config, { reason: \`The PLC refused to read \${refused.map(([tag]) => \`\${config.labels?.[tag] || tag} (\${config.tags[tag]})\`).join(', ')}. \${refused[0][1]}\`, action: 'Check these addresses in plcs.json and in the PLC program.' }, now)
  else sample(state, config, msg.tags, now)
  return
}
if (msg.topic === 'problem') {
  const config = configs.find(c => c.id === msg.line)
  if (config) problem(state, config, msg.problem, now)
  return
}
if (msg.topic === 'command') {
  const client = msg._client || {}
  const by = client.user?.name || client.user?.username || (client.socketIp ? \`station \${client.socketIp.replace('::ffff:', '')}\` : 'operator')
  command(state, msg.payload, now, by)
}
const raised = tick(state, configs, now)
const events = state.events[0]?.at || 0
if (events !== context.get('savedAt') || msg.topic === 'command' || now - (context.get('savedTime') || 0) > 60000) {
  context.set('saved', snapshot(state), 'disk')
  context.set('savedAt', events)
  context.set('savedTime', now)
}
const data = view(state, configs, now)
global.set('hmi', data)
const urgent = raised.filter(a => a.prio < 3)
const notice = urgent.length ? { payload: urgent.map(a => \`\${configs.find(c => c.id === a.line).name}: \${a.text}\`).join('\\n'), ui_update: { color: urgent.some(a => a.prio === 1) ? '#c62828' : '#8a5a00' } } : null
const slow = msg.topic === 'tick' && now - (context.get('slowAt') || 0) >= 2000
if (slow) context.set('slowAt', now)
const rows = slow ? { payload: data.lines.map(l => ({ plc: l.name, protocol: l.protocol, endpoint: l.endpoint, source: l.simulated ? 'Simulator' : 'PLC', state: l.live ? 'Good' : l.status.label, interval: l.interval === null ? '-' : \`\${l.interval} ms\`, age: l.age === null ? '-' : \`\${(l.age / 1000).toFixed(1)} s\` })) } : null
const points = slow ? data.lines.filter(l => l.live && l.gap !== null).map(l => ({ topic: l.name, payload: l.gap })) : null
return [{ payload: data }, notice, rows, points]`, {
    outputs: 4,
    initialize: `const configs = ${JSON.stringify(configs)}
for (const c of configs) {
  const host = env.get(c.hostEnv) || ''
  c.endpoint = \`\${host}:\${env.get(c.portEnv) || ''}\`
  c.simulated = env.get('HMI_SIMULATOR') === '1'
  delete c.hostEnv
  delete c.portEnv
}
context.set('configs', configs)
context.set('state', undefined)`,
    x: 340, y: 100, wires: [[id('tpl-lines'), id('tpl-alarms')], [id('notice')], [id('table')], [id('chart')]]
  }))
  template(core, 'lines', group('lines', pages.lines, 'Lines', 1), 'lines.vue', 610, 40)
  template(core, 'alarms', group('alarms', pages.alarms, 'Alarms', 1), 'alarms.vue', 610, 80, [id('cmd')])
  add('cmd', { type: 'change', z: core, name: 'Alarm command', rules: [{ t: 'set', p: 'topic', pt: 'msg', to: 'command', tot: 'str' }], x: 340, y: 180, wires: [[engineId]] })
  add('notice', { type: 'ui-notification', z: core, ui, position: 'bottom center', colorDefault: false, color: '#c62828', displayTime: '8', showCountdown: true, outputs: 0, allowDismiss: true, dismissText: 'Close', allowConfirm: false, confirmText: 'Confirm', raw: false, className: '', name: 'New urgent alarm', x: 640, y: 120, wires: [] })
  const connections = group('connections', pages.connections, 'PLC connections', 1, true)
  const column = (title, key) => ({ title, key, keyType: 'key', type: 'text', width: '', align: 'start' })
  add('table', { type: 'ui-table', z: core, group: connections, name: 'Connections', label: '', order: 1, width: 0, height: 0, maxrows: 0, passthru: false, autocols: false, showSearch: false, deselect: true, selectionType: 'none', columns: [column('PLC', 'plc'), column('Protocol', 'protocol'), column('Address', 'endpoint'), column('Source', 'source'), column('Data', 'state'), column('Mean interval', 'interval'), column('Last sample', 'age')], mobileBreakpoint: 'sm', mobileBreakpointType: 'defaults', action: 'replace', uniqueKey: 'plc', className: '', x: 620, y: 160, wires: [[]] })
  add('chart', { type: 'ui-chart', z: core, group: group('chart', pages.connections, 'Time between valid samples (ms)', 2, true), name: 'Sample interval', label: '', order: 1, chartType: 'line', category: 'topic', categoryType: 'msg', xAxisLabel: '', xAxisProperty: '', xAxisPropertyType: 'timestamp', xAxisType: 'time', xAxisFormat: '', xAxisFormatType: 'HH:mm:ss', xmin: '', xmax: '', yAxisLabel: 'ms', yAxisProperty: 'payload', yAxisPropertyType: 'msg', ymin: '0', ymax: '', bins: 10, action: 'append', stackSeries: false, pointShape: 'false', pointRadius: 0, showLegend: true, removeOlder: '10', removeOlderUnit: '60', removeOlderPoints: '', colors: ['#8ab4d8', '#d9a55b', '#7fb685', '#c58fbf', '#c9c9c9', '#7a8ea3', '#b5745c', '#9aa85c', '#8d83c4'], textColor: ['#c4cad0'], textColorDefault: false, gridColor: ['#2b3036'], gridColorDefault: false, width: '12', height: '6', className: '', interpolation: 'linear', x: 630, y: 200, wires: [[]] })
  add('api-in', { type: 'http in', z: core, name: 'GET /api/lines', url: '/api/lines', method: 'get', upload: false, skipBodyParsing: false, swaggerDoc: '', x: 130, y: 280, wires: [[id('api-fn')]] })
  add('api-fn', func(core, 'Current view', "const data = global.get('hmi')\nmsg.statusCode = data ? 200 : 503\nmsg.payload = data || { error: 'starting' }\nreturn msg", { x: 340, y: 280, wires: [[id('api-out')]] }))
  add('api-out', { type: 'http response', z: core, name: '', statusCode: '', headers: { 'cache-control': 'no-store' }, x: 550, y: 280, wires: [] })

  for (const plc of plcs) {
    const signals = Object.entries(plc.tags).map(([key, address]) => ({ key, address, type: 'BOOL' }))
    plcTab(plc, reader(plc, signals), `${plc.cpu}, ${plc.protocol}, read only.\n\n${plc.setup}\n\nLadder: https://github.com/Wayan123/multi-plc-agent/tree/main/${plc.example}`)
  }

  if (!live) {
    const z = tab('sim', 'Simulator controls', 'Presses buttons on the local PLC simulators. Leave this tab out for real PLCs: node build.mjs --live')
    template(z, 'sim', group('sim', page('simulator', 'Simulator', 'test-tube', 4), 'Simulator', 1), 'simulator.vue', 160, 80, [id('sim-check')])
    add('sim-check', func(z, 'Build request', `const { line, change } = msg.payload || {}
if (!${JSON.stringify(plcs.map(p => p.id))}.includes(line)) return
return { method: 'POST', url: \`http://127.0.0.1:\${env.get('HMI_SIM_PORT') || 18080}/lines/\${line}\`, headers: { 'content-type': 'application/json' }, payload: change }`, { x: 380, y: 80, wires: [[id('sim-http')]] }))
    add('sim-poll', { type: 'inject', z, name: 'Every 0.5 s', props: [], repeat: '0.5', crontab: '', once: true, onceDelay: 0.5, topic: '', x: 160, y: 140, wires: [[id('sim-get')]] })
    add('sim-get', func(z, 'Read inputs', "return { method: 'GET', url: `http://127.0.0.1:${env.get('HMI_SIM_PORT') || 18080}/lines` }", { x: 380, y: 140, wires: [[id('sim-http')]] }))
    add('sim-http', { type: 'http request', z, name: 'Simulator (127.0.0.1)', method: 'use', ret: 'obj', paytoqs: 'ignore', url: '', tls: '', persist: false, proxy: '', insecureHTTPParser: false, authType: '', senderr: true, headers: [], x: 610, y: 100, wires: [[id('sim-names')]] })
    add('sim-names', func(z, 'Add names', `if (msg.statusCode !== 200) return\nconst names = ${JSON.stringify(Object.fromEntries(plcs.map(p => [p.id, p.name])))}\nreturn { payload: Object.entries(msg.payload).filter(([id]) => names[id]).map(([id, line]) => ({ id, name: names[id], ...line })) }`, { x: 830, y: 100, wires: [[id('tpl-sim')]] }))
  }
  return nodes
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { values } = parseArgs({ options: { lines: { type: 'string' }, live: { type: 'boolean' }, out: { type: 'string', default: path.join(ROOT, 'flows.json') } } })
  const nodes = build({ lines: values.lines?.split(',').map(s => s.trim()).filter(Boolean), live: values.live })
  writeFileSync(values.out, JSON.stringify(nodes, null, 2) + '\n')
  console.log(`${values.out}: ${nodes.length} nodes`)
}
