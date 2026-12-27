// Builds flows.json from plcs.json, src/engine.js and the Vue templates in src/ui.
//   node build.mjs                                        all PLCs plus the simulator page
//   node build.mjs --lines siemens,delta --live --out my-flows.json
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const ROOT = path.dirname(fileURLToPath(import.meta.url))
const read = file => readFileSync(path.join(ROOT, file), 'utf8')
const id = name => createHash('sha256').update(name).digest('hex').slice(0, 16)
const POLL_S = 0.5

// Each driver returns its config nodes and a chain of read nodes ending in a function
// that sends { line, tags: { <tag>: boolean } }. There is no write node in any of them.
const DRIVERS = {
  siemens (plc, tab) {
    return {
      config: [{ id: id('s7'), type: 's7 endpoint', name: plc.name, transport: 'iso-on-tcp', address: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, rack: '0', slot: '1', localtsaphi: '01', localtsaplo: '00', remotetsaphi: '01', remotetsaplo: '00', connmode: 'rack-slot', adapter: '', busaddr: '2', cycletime: String(POLL_S * 1000), timeout: '2000', verbose: 'default', vartable: Object.entries(plc.tags).map(([name, addr]) => ({ addr, name })) }],
      polled: true, // this node polls by itself
      chain: [{ type: 's7 in', name: 'Read I and Q bits', endpoint: id('s7'), mode: 'all', variable: '', diff: false }],
      map: 'const tags = msg.payload'
    }
  },
  omron (plc) {
    return {
      config: [{ id: id('fins'), type: 'FINS Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, MODE: 'CS', MODEType: 'CS', protocol: '', protocolType: 'udp', ICF: '', DNA: '', DA1: '', DA2: '', SNA: '', SA1: '', SA2: '', autoConnect: true }],
      chain: [{ type: 'FINS Read Multiple', name: 'Read CIO and W bits', connection: id('fins'), addressType: 'str', address: Object.values(plc.tags).join(','), msgPropertyType: 'msg', msgProperty: 'payload', outputFormatType: 'signed', outputFormat: '' }],
      map: `const names = ${JSON.stringify(Object.keys(plc.tags))}\nconst tags = Object.fromEntries(names.map((name, i) => [name, msg.payload[i]]))`
    }
  },
  mitsubishi (plc) {
    const read = (name, address) => ({ type: 'MC Read', name, topic: '', connection: id('mc'), address, addressType: 'str', outputFormat: '1', errorHandling: 'throw', outputs: 1 })
    return {
      config: [{ id: id('mc'), type: 'MC Protocol Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, protocol: 'TCP', frame: '1E', plcType: 'A', ascii: false, PLCStation: '0', PCStation: '255', PLCModuleNo: '', network: '', octalInputOutput: true, timeout: 1000 }],
      chain: [read('Read X0-X3', 'X0,4'), keep('x'), read('Read Y0-Y1', 'Y0,2'), keep('y'), read('Read M0-M1', 'M0,2')],
      reconnect: true, // node-red-contrib-mcprotocol 1.2.1 never reconnects by itself after a dropped connection
      map: 'const [start, stopOk, estopOk, guardOk] = msg.x || []\nconst [motor, horn] = msg.y || []\nconst [armed, run] = msg.payload || []\nconst tags = { start, stopOk, estopOk, guardOk, motor, horn, armed, run }'
    }
  },
  delta (plc) {
    const read = (name, dataType, adr, quantity) => ({ type: 'modbus-getter', name, showStatusActivities: false, showErrors: true, showWarnings: true, logIOActivities: false, unitid: '', dataType, adr: String(adr), quantity: String(quantity), server: id('modbus'), useIOFile: false, ioFile: '', useIOForPayload: false, emptyMsgOnFail: false, keepMsgProperties: true, delayOnStart: false, enableDeformedMessages: false, startDelayTime: '', outputs: 2 })
    return {
      config: [{ id: id('modbus'), type: 'modbus-client', name: plc.name, clienttype: 'tcp', bufferCommands: true, stateLogEnabled: false, queueLogEnabled: false, failureLogEnabled: true, tcpHost: `\${${plc.hostEnv}}`, tcpPort: `\${${plc.portEnv}}`, tcpType: 'DEFAULT', serialPort: '/dev/ttyUSB', serialType: 'RTU-BUFFERD', serialBaudrate: '9600', serialDatabits: '8', serialStopbits: '1', serialParity: 'none', serialConnectionDelay: '100', serialAsciiResponseStartDelimiter: '0x3A', unit_id: '1', commandDelay: '1', clientTimeout: '1000', reconnectOnTimeout: true, reconnectTimeout: '2000', parallelUnitIdsAllowed: true, showErrors: false, showWarnings: true, showLogs: true }],
      chain: [read('Read X0-X3 (0x0400)', 'Input', 0x400, 4), keep('x'), read('Read Y0-Y1 (0x0500)', 'Coil', 0x500, 2), keep('y'), read('Read M0-M1 (0x0800)', 'Coil', 0x800, 2)],
      map: 'const [start, stopOk, estopOk, guardOk] = msg.x || []\nconst [motor, horn] = msg.y || []\nconst [armed, run] = msg.payload || []\nconst tags = { start, stopOk, estopOk, guardOk, motor, horn, armed, run }'
    }
  },
  codesys (plc) {
    const items = Object.values(plc.tags).map(name => plc.nodePrefix + name)
    return {
      config: [{ id: id('opcua'), type: 'OpcUa-Endpoint', name: plc.name, endpoint: '${CODESYS_ENDPOINT}', secpol: 'None', secmode: 'None', none: true, login: false, usercert: false, usercertificate: '', userprivatekey: '' }],
      chain: [
        { type: 'function', name: 'Node IDs', func: `// The OPC UA node reconnects by itself. A request while it is disconnected starts another
// connection attempt with a dozen log lines, so ask once a minute until the session is back.
const now = Date.now()
if (now - (flow.get('answeredAt') || 0) > 5000 && now - (context.get('askedAt') || 0) < 60000) return
context.set('askedAt', now)
msg.topic = 'readmultiple'\nmsg.payload = ${JSON.stringify(items, null, 2)}\nreturn msg`, outputs: 1, timeout: 0, noerr: 0, initialize: '', finalize: '', libs: [] },
        { type: 'OpcUa-Client', name: 'Read PLC_PRG', endpoint: id('opcua'), action: 'readmultiple', deadbandtype: 'a', deadbandvalue: 1, time: 10, timeUnit: 's', certificate: 'n', localfile: '', localkeyfile: '', securitymode: 'None', securitypolicy: 'None', useTransport: false, maxChunkCount: 1, maxMessageSize: 8192, receiveBufferSize: 8192, sendBufferSize: 8192, setstatusandtime: false, keepsessionalive: false, applicationName: 'multi-plc-hmi', applicationUri: '', outputs: 3, useOutput: 2 }
      ],
      refused: { from: 1, output: 1 },
      map: `// Output 3 carries all values of one read. A bad status leaves the tag undefined, so the sample is refused.\nconst names = ${JSON.stringify(Object.keys(plc.tags))}\nconst values = Array.isArray(msg.payload) ? msg.payload : []\nif (values.length) flow.set('answeredAt', Date.now())\nconst tags = Object.fromEntries(names.map((name, i) => [name, values[i]?.statusCode?.value === 0 ? values[i].value?.value : undefined]))`
    }
  }
}

// Copies rather than moves: modbus-getter ignores a message without a payload.
const keep = property => ({ type: 'change', name: `Keep as msg.${property}`, rules: [{ t: 'set', p: property, pt: 'msg', to: 'payload', tot: 'msg' }] })

export function build ({ lines, live = false } = {}) {
  const all = JSON.parse(read('plcs.json')).plcs
  const unknown = (lines || []).filter(name => !all.some(p => p.id === name))
  if (unknown.length || (lines && !lines.length)) throw new Error(`Unknown PLC: ${unknown.join(', ') || '(empty list)'}. Choose from ${all.map(p => p.id).join(', ')}`)
  const plcs = lines ? all.filter(p => lines.includes(p.id)) : all
  const nodes = []
  const add = (key, node) => { nodes.push({ id: id(key), ...node }); return id(key) }
  const tab = (key, label, info) => add(`tab-${key}`, { type: 'tab', label, disabled: false, info, env: [] })
  const func = (z, name, code, extra = {}) => ({ type: 'function', z, name, func: code, outputs: 1, timeout: 0, noerr: 0, initialize: '', finalize: '', libs: [], ...extra })

  // Dashboard configuration
  const ui = add('ui', { type: 'ui-base', name: 'Multi-PLC HMI', path: '/dashboard', appIcon: '', includeClientData: true, acceptsClientConfig: ['ui-notification', 'ui-control'], showPathInSidebar: false, headerContent: 'page', navigationStyle: 'default', titleBarStyle: 'default', showReconnectNotification: true, notificationDisplayTime: 5, showDisconnectNotification: true, allowInstall: true, allowDebugView: false })
  const theme = add('theme', { type: 'ui-theme', name: 'Control room', colors: { surface: '#17191c', primary: '#8ab4d8', bgPage: '#101214', groupBg: '#191c1f', groupOutline: '#2b3036' }, sizes: { density: 'default', pagePadding: '16px', groupGap: '16px', groupBorderRadius: '4px', widgetGap: '12px' } })
  const breakpoints = [{ name: 'Default', px: '0', cols: '3' }, { name: 'Tablet', px: '576', cols: '6' }, { name: 'Small Desktop', px: '768', cols: '9' }, { name: 'Desktop', px: '1024', cols: '12' }]
  const page = (key, name, icon, order) => add(`page-${key}`, { type: 'ui-page', name, ui, path: `/${key}`, icon, layout: 'grid', theme, breakpoints, order, className: '', visible: 'true', disabled: 'false' })
  const group = (key, pageId, name, order, showTitle = false) => add(`group-${key}`, { type: 'ui-group', name, page: pageId, width: '12', height: '1', order, showTitle, className: '', visible: 'true', disabled: 'false', groupType: 'default' })
  const template = (z, key, groupId, file, x, y, wires = []) => add(`tpl-${key}`, { type: 'ui-template', z, group: groupId, page: '', ui: '', name: file.replace('.vue', ''), order: 1, width: '0', height: '0', head: '', format: read(`src/ui/${file}`), storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: 'local', className: '', x, y, wires: [wires] })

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
  if (config) sample(state, config, msg.tags, now)
  return
}
if (msg.topic === 'refused') {
  const config = configs.find(c => c.id === msg.line)
  if (config) refuse(state, config, now)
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

  // One tab per PLC
  for (const plc of plcs) {
    const z = tab(plc.id, plc.name, `${plc.cpu}, ${plc.protocol}, read only.\n\n${plc.setup}\n\nLadder: https://github.com/Wayan123/multi-plc-agent/tree/main/${plc.example}`)
    const driver = DRIVERS[plc.id](plc)
    nodes.push(...driver.config)
    const chain = [
      ...(driver.polled ? [] : [{ type: 'inject', name: `Every ${POLL_S} s`, props: [{ p: 'payload' }], payload: '', payloadType: 'date', repeat: String(POLL_S), crontab: '', once: true, onceDelay: 1, topic: '' }]),
      ...driver.chain,
      func(z, 'To common tags', `${driver.map}\nreturn { topic: 'sample', line: '${plc.id}', tags }`)
    ]
    chain.forEach(({ useOutput = 0, ...node }, i) => {
      const next = i + 1 < chain.length ? id(`${plc.id}-${i + 1}`) : id(`out-${plc.id}`)
      const outputs = node.outputs || 1
      add(`${plc.id}-${i}`, { ...node, z, x: 130 + (i % 4) * 230, y: 80 + Math.floor(i / 4) * 80, wires: Array.from({ length: outputs }, (_, n) => n === useOutput ? [next] : []) })
    })
    if (driver.refused) {
      // The chain index skips the inject node, hence the + 1.
      nodes.find(n => n.id === id(`${plc.id}-${driver.refused.from + 1}`)).wires[driver.refused.output] = [id(`${plc.id}-refused`)]
      add(`${plc.id}-refused`, func(z, 'Connection events', `if (msg.status === 'session active') flow.set('answeredAt', Date.now()) // resume polling
if (/BadUserAccessDenied|BadIdentityToken/.test(String(msg.error))) return { topic: 'refused', line: '${plc.id}' }`, { x: 820, y: 160, wires: [[id(`out-${plc.id}`)]] }))
    }
    if (driver.reconnect) {
      add(`${plc.id}-catch`, { type: 'catch', z, name: 'Read failed', scope: [id(`${plc.id}-1`)], uncaught: false, x: 130, y: 260, wires: [[id(`${plc.id}-connect`)]] })
      add(`${plc.id}-connect`, func(z, 'Reconnect if closed', "if (msg.error.message.includes('Not connected')) return { connect: true }", { x: 360, y: 260, wires: [[id(`${plc.id}-1`)]] }))
    }
    add(`out-${plc.id}`, { type: 'link out', z, name: `${plc.id} sample`, mode: 'link', links: [id('in-samples')], x: 130 + (chain.length % 4) * 230, y: 80 + Math.floor(chain.length / 4) * 80, wires: [] })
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
