// Shared parts of the generated flows: node IDs, dashboard settings and one tab per PLC.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const ROOT = path.dirname(fileURLToPath(import.meta.url))
export const POLL_S = 0.5
export const read = file => readFileSync(path.join(ROOT, file), 'utf8')
export const flowId = name => createHash('sha256').update(name).digest('hex').slice(0, 16)
export const allPlcs = () => JSON.parse(read('plcs.json')).plcs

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

  /** One tab that reads a PLC and sends { topic: 'sample', line, tags } or { topic: 'problem', line, problem } to the link node "in-samples". */
  function plcTab (plc, driver, info) {
    const z = tab(plc.id, plc.name, info)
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
    if (driver.problems) {
      nodes.find(n => n.id === id(`${plc.id}-${driver.problems.from}`)).wires[driver.problems.output] = [id(`${plc.id}-problem`)]
      add(`${plc.id}-problem`, func(z, 'Problem to HMI', `return { topic: 'problem', line: '${plc.id}', problem: msg.payload }`, { x: 360, y: 160, wires: [[id(`out-${plc.id}`)]] }))
    }
    if (driver.reconnect) {
      add(`${plc.id}-catch`, { type: 'catch', z, name: 'Read failed', scope: [id(`${plc.id}-1`)], uncaught: false, x: 130, y: 260, wires: [[id(`${plc.id}-connect`)]] })
      add(`${plc.id}-connect`, func(z, 'Reconnect if closed', "if (msg.error.message.includes('Not connected')) return { connect: true }", { x: 360, y: 260, wires: [[id(`${plc.id}-1`)]] }))
    }
    add(`out-${plc.id}`, { type: 'link out', z, name: `${plc.id} sample`, mode: 'link', links: [id('in-samples')], x: 130 + (chain.length % 4) * 230, y: 80 + Math.floor(chain.length / 4) * 80, wires: [] })
  }

  return { nodes, ui, add, tab, func, page, group, template, plcTab }
}
