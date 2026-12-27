// Line status and alarm engine. build.mjs copies this file into the "Engine" function node.
// Pure functions: every call receives the time, so the tests control the clock.
const STALE_MS = 3000 // no complete sample for this long: the line is offline
const REFUSED_MS = 60 * 1000 // a refused client retries about every 15 s
const START_LIMIT_MS = 4500 // the horn phase takes 3 s; allow polling delay on top
const SHELVE_MS = 10 * 60 * 1000
const WINDOW_MS = 10 * 60 * 1000 // state history shown per line
const EVENT_LIMIT = 300
const PERMISSIVES = ['estopOk', 'guardOk', 'stopOk']
const ALARMS = {
  estop: { prio: 1, text: 'E-stop status open', help: 'Check the emergency stop and reset it at the machine.' },
  conflict: { prio: 1, text: 'Motor and horn on together', help: 'The ladder never allows this. Check the address map and the PLC program.' },
  comm: { prio: 2, text: 'No valid data from the PLC', help: 'Check power, network and PLC address. Shown values are not live.' },
  guard: { prio: 2 }, // text and help use the line's own name for this input
  slowStart: { prio: 3, text: 'Start delay too long', help: 'The horn is still on after 4.5 s. Check the start timer in the PLC.' }
}

function newState (now) {
  return { since: now, lines: {}, alarms: {}, events: [] }
}

function lineState (state, id) {
  return state.lines[id] ||= { tags: null, at: 0, downSince: {}, hornSince: 0, starts: 0, trips: 0, runMs: 0, lastStop: null, history: [], gaps: [] }
}

function log (state, now, line, text, prio) {
  state.events.unshift({ at: now, line, text, prio: prio || 0 })
  state.events.length = Math.min(state.events.length, EVENT_LIMIT)
}

const labelOf = (config, tag) => (config.labels && config.labels[tag]) || { estopOk: 'E-stop', guardOk: 'Guard', stopOk: 'Stop' }[tag]

/** Store one poll result. An incomplete or non-boolean sample is refused, so it ages into "offline" instead of looking valid. */
function sample (state, config, tags, now) {
  const wanted = Object.keys(config.tags)
  if (!tags || !wanted.every(k => typeof tags[k] === 'boolean')) return false
  const line = lineState(state, config.id)
  const before = line.tags
  const live = before && now - line.at <= STALE_MS
  if (line.at) { line.gaps.push(now - line.at); if (line.gaps.length > 20) line.gaps.shift() }

  for (const tag of PERMISSIVES) {
    if (!(tag in config.tags)) continue
    if (tags[tag]) { if (!before || before[tag]) delete line.downSince[tag] } else line.downSince[tag] ||= now
  }
  const active = tags.motor || tags.horn
  const wasActive = before && (before.motor || before.horn)
  if (live && active && !wasActive) { line.starts++; log(state, now, config.id, 'Start accepted') }
  if (live && wasActive && !active) {
    // Inputs and outputs may come from different PLC scans, so an input that opened one poll earlier still counts.
    const causes = Object.entries(line.downSince).sort((a, b) => a[1] - b[1])
    const first = causes.filter(c => c[1] === causes[0][1]).map(c => labelOf(config, c[0]))
    line.lastStop = { at: now, first, together: first.length > 1 }
    if (causes.some(c => c[0] !== 'stopOk')) line.trips++
    log(state, now, config.id, first.length ? `Stopped by ${first.join(' and ')}` : 'Stopped; cause not seen between polls')
  }
  if (live && before.motor && tags.motor) line.runMs += now - line.at
  line.hornSince = tags.horn ? ((live && line.hornSince) || now) : 0
  for (const tag of PERMISSIVES) if (tags[tag]) delete line.downSince[tag]
  line.tags = { ...tags }
  line.at = now
  line.refusedAt = 0
  return true
}

/** The PLC answered but refused the login. Shown instead of the network advice until data arrives. */
function refuse (state, config, now) {
  lineState(state, config.id).refusedAt = now
}

/** What the line is doing, why, and what the operator can do next. */
function status (state, config, now) {
  const line = lineState(state, config.id)
  if (!line.at && now - state.since <= STALE_MS) return { code: 'waiting', label: 'Connecting', reason: 'Waiting for the first reading' }
  if ((!line.at || now - line.at > STALE_MS) && line.refusedAt && now - line.refusedAt < REFUSED_MS) {
    return { code: 'offline', label: 'No data', reason: 'The PLC refused the login', action: 'The network works. Allow this HMI to read in the user management of the PLC.' }
  }
  if (!line.at || now - line.at > STALE_MS) return { code: 'offline', label: 'No data', reason: ALARMS.comm.text, action: ALARMS.comm.help }
  const t = line.tags
  if (t.motor && t.horn) return { code: 'fault', label: 'Fault', reason: ALARMS.conflict.text, action: ALARMS.conflict.help }
  if (t.motor) return { code: 'running', label: 'Running', reason: 'Motor command on' }
  if (t.horn) return { code: 'starting', label: 'Starting', reason: 'Horn on, motor starts next', remaining: Math.max(0, 3000 - (now - line.hornSince)) }
  const open = PERMISSIVES.filter(k => t[k] === false).map(k => labelOf(config, k))
  if (open.length) return { code: 'blocked', label: 'Blocked', reason: `${open.join(', ')} open`, action: `Restore ${open.join(', ')}, then release and press Start.` }
  if (t.start && t.armed === false) return { code: 'release', label: 'Release Start', reason: 'Start is held', action: 'Release Start once, then press it again.' }
  return { code: 'ready', label: 'Ready', reason: 'All permissives healthy', action: 'Press Start at the machine.' }
}

/** true = present, false = absent, undefined = cannot be known right now. */
function conditions (state, config, now, st) {
  const line = lineState(state, config.id)
  if (st.code === 'waiting') return {}
  if (st.code === 'offline') return { comm: true }
  const t = line.tags
  return {
    comm: false,
    estop: t.estopOk === false,
    guard: t.guardOk === false,
    conflict: t.motor && t.horn,
    slowStart: t.horn && !t.motor && now - line.hornSince > START_LIMIT_MS
  }
}

function tick (state, configs, now) {
  const raised = []
  for (const config of configs) {
    const line = lineState(state, config.id)
    const st = status(state, config, now)
    const last = line.history[line.history.length - 1]
    // Nothing is known after the last good sample, so the gap starts there.
    if (!last || last.code !== st.code) line.history.push({ code: st.code, from: st.code === 'offline' ? Math.max(line.at, last ? last.from : state.since) : now })
    while (line.history.length > 1 && line.history[1].from < now - WINDOW_MS) line.history.shift()

    const present = conditions(state, config, now, st)
    for (const code of Object.keys(ALARMS)) {
      const key = `${config.id}:${code}`
      const alarm = state.alarms[key]
      const guard = labelOf(config, 'guardOk')
      const { prio, text = `${guard} open`, help = `Restore ${guard}, then release and press Start.` } = ALARMS[code]
      if (present[code] && (!alarm || alarm.cleared)) {
        state.alarms[key] = { key, line: config.id, prio, text, help, raised: now, cleared: 0, acked: 0, by: '', shelvedUntil: (alarm && alarm.shelvedUntil) || 0 }
        log(state, now, config.id, text, prio)
        if (!state.alarms[key].shelvedUntil) raised.push(state.alarms[key])
      } else if (present[code] === false && alarm && !alarm.cleared) {
        alarm.cleared = now
        log(state, now, config.id, `Cleared: ${alarm.text}`)
      }
    }
  }
  for (const [key, alarm] of Object.entries(state.alarms)) {
    if (alarm.shelvedUntil && alarm.shelvedUntil <= now) { alarm.shelvedUntil = 0; log(state, now, alarm.line, `Shelving ended: ${alarm.text}`) }
    if (alarm.cleared && alarm.acked && !alarm.shelvedUntil) delete state.alarms[key]
  }
  return raised
}

/** Alarm commands from the dashboard. They change this list only; nothing is sent to a PLC. */
function command (state, cmd, now, by) {
  const action = cmd && cmd.action
  const targets = action === 'ackAll'
    ? Object.values(state.alarms).filter(a => !a.acked && !a.shelvedUntil)
    : [cmd && Object.hasOwn(state.alarms, String(cmd.key)) && state.alarms[cmd.key]].filter(Boolean)
  for (const alarm of targets) {
    if ((action === 'ack' || action === 'ackAll') && !alarm.acked) {
      alarm.acked = now
      alarm.by = by
      log(state, now, alarm.line, `Acknowledged by ${by}: ${alarm.text}`)
    } else if (action === 'shelve' && alarm.prio > 1 && !alarm.shelvedUntil) {
      alarm.shelvedUntil = now + SHELVE_MS
      log(state, now, alarm.line, `Shelved for 10 min by ${by}: ${alarm.text}`)
    } else if (action === 'unshelve' && alarm.shelvedUntil) {
      alarm.shelvedUntil = 0
      log(state, now, alarm.line, `Unshelved by ${by}: ${alarm.text}`)
    }
  }
}

function view (state, configs, now) {
  const lines = configs.map(config => {
    const line = lineState(state, config.id)
    const st = status(state, config, now)
    const live = !['waiting', 'offline'].includes(st.code)
    return {
      id: config.id, name: config.name, cpu: config.cpu, protocol: config.protocol, endpoint: config.endpoint, simulated: config.simulated,
      status: st, live, tags: line.tags, addresses: config.tags, labels: config.labels || {}, age: line.at ? now - line.at : null,
      interval: line.gaps.length ? Math.round(line.gaps.reduce((a, b) => a + b, 0) / line.gaps.length) : null,
      gap: line.gaps.length ? line.gaps[line.gaps.length - 1] : null,
      starts: line.starts, trips: line.trips, runMs: line.runMs, lastStop: line.lastStop, history: line.history
    }
  })
  const alarms = Object.values(state.alarms).map(a => ({ ...a, name: configs.find(c => c.id === a.line)?.name || a.line }))
    .sort((a, b) => !!a.acked - !!b.acked || !!a.cleared - !!b.cleared || a.prio - b.prio || b.raised - a.raised)
  return { now, since: state.since, windowMs: WINDOW_MS, lines, alarms, events: state.events.slice(0, 100).map(e => ({ ...e, name: configs.find(c => c.id === e.line)?.name || e.line })) }
}

/** Saved between restarts: alarms, events and counters. Live values are not, so old readings never look current. */
function snapshot (state) {
  const lines = Object.fromEntries(Object.entries(state.lines).map(([id, { starts, trips, runMs, lastStop }]) => [id, { starts, trips, runMs, lastStop }]))
  return { alarms: state.alarms, events: state.events, lines }
}

function restore (saved, configs, now) {
  const state = newState(now)
  if (!saved || typeof saved !== 'object') return state
  const known = id => configs.some(c => c.id === id)
  state.events = Array.isArray(saved.events) ? saved.events : []
  for (const [key, alarm] of Object.entries(saved.alarms || {})) if (known(alarm.line)) state.alarms[key] = { ...alarm }
  for (const [id, counters] of Object.entries(saved.lines || {})) if (known(id)) Object.assign(lineState(state, id), counters)
  return state
}

if (typeof module !== 'undefined') module.exports = { newState, sample, refuse, status, tick, command, view, snapshot, restore }
