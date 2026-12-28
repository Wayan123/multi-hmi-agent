// Shared parts of the generated flows: node IDs, dashboard settings and one tab per PLC.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const ROOT = path.dirname(fileURLToPath(import.meta.url))
export const POLL_S = 0.5
export const read = file => readFileSync(path.join(ROOT, file), 'utf8')
/** Files of src joined for a function node, which has neither require nor module. */
export const source = (...files) => files.map(file => read(`src/${file}`).replace(/\nconst \{[^\n]*= require\([^\n]*\n/, '\n').replace(/\nif \(typeof module[^\n]*\n/, '\n')).join('\n')
export const flowId = name => createHash('sha256').update(name).digest('hex').slice(0, 16)
export const allPlcs = () => JSON.parse(read('plcs.json')).plcs

/** Function node code: run a command from the Alarms page on `state`. */
export const runCommand = `if (msg.topic === 'command') {
  const client = msg._client || {}
  const by = client.user?.name || client.user?.username || (client.socketIp ? \`station \${client.socketIp.replace('::ffff:', '')}\` : 'operator')
  command(state, msg.payload, now, by)
}`
/** Function node code: save the state to disk after each event, and at least every minute. */
export const save = saved => `const events = state.events[0]?.at || 0
if (events !== context.get('savedAt') || msg.topic === 'command' || now - (context.get('savedTime') || 0) > 60000) {
  context.set('saved', ${saved}, 'disk')
  context.set('savedAt', events)
  context.set('savedTime', now)
}`

export function newFlow () {
  const id = flowId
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

  /** Alarms page and notice. Commands from the page go to `target` with the topic "command"; they change the alarm list only. */
  function alarmPage (z, target, order) {
    template(z, 'alarms', group('alarms', page('alarms', 'Alarms', 'bell-outline', order), 'Alarms', 1), 'alarms.vue', 610, 80, [id('cmd')])
    add('cmd', { type: 'change', z, name: 'Alarm command', rules: [{ t: 'set', p: 'topic', pt: 'msg', to: 'command', tot: 'str' }], x: 340, y: 180, wires: [[target]] })
    add('notice', { type: 'ui-notification', z, ui, position: 'bottom center', colorDefault: false, color: '#c62828', displayTime: '8', showCountdown: true, outputs: 0, allowDismiss: true, dismissText: 'Close', allowConfirm: false, confirmText: 'Confirm', raw: false, className: '', name: 'New urgent alarm', x: 640, y: 120, wires: [] })
  }

  /** One tab that reads a PLC and sends { topic: 'sample', line, tags, refused } or { topic: 'problem', line, problem } to the link node "in-samples". */
  function plcTab (plc, driver, info) {
    const z = tab(plc.id, plc.name, info)
    const [readId, pollId, out] = [id(`${plc.id}-read`), id(`${plc.id}-poll`), id(`out-${plc.id}`)]
    nodes.push(...driver.config)
    if (driver.opcua) {
      add(`${plc.id}-read`, { ...driver.opcua, z, x: 130, y: 80, wires: [[id(`${plc.id}-sample`)], [id(`${plc.id}-problem`)]] })
      add(`${plc.id}-sample`, func(z, 'Values to HMI', `return { topic: 'sample', line: '${plc.id}', tags: msg.payload, refused: msg.refused }`, { x: 360, y: 80, wires: [[out]] }))
      add(`${plc.id}-problem`, func(z, 'Problem to HMI', `return { topic: 'problem', line: '${plc.id}', problem: msg.payload }`, { x: 360, y: 160, wires: [[out]] }))
    } else {
      add(`${plc.id}-tick`, { type: 'inject', z, name: `Every ${POLL_S} s`, props: [{ p: 'topic', vt: 'str' }], repeat: String(POLL_S), crontab: '', once: true, onceDelay: 1, topic: 'tick', x: 130, y: 80, wires: [[pollId]] })
      add(`${plc.id}-poll`, func(z, 'Poll', driver.poll, { outputs: 2, initialize: "context.set('poll', undefined)", x: 330, y: 80, wires: [[readId], [out]] }))
      add(`${plc.id}-read`, { ...driver.node, z, x: 540, y: 160, wires: Array.from({ length: driver.node.outputs || 1 }, (_, n) => n ? [] : [pollId]) })
      add(`${plc.id}-catch`, { type: 'catch', z, name: 'Read failed', scope: [readId], uncaught: false, x: 130, y: 160, wires: [[pollId]] })
    }
    add(`out-${plc.id}`, { type: 'link out', z, name: `${plc.id} sample`, mode: 'link', links: [id('in-samples')], x: 560, y: 80, wires: [] })
  }

  return { nodes, ui, add, tab, func, page, group, template, alarmPage, plcTab }
}
