// Alarm list of both HMIs. build.mjs and signals.mjs copy this file into their function nodes.
// Pure functions: every call receives the time, so the tests control the clock.
const SHELVE_MS = 10 * 60 * 1000
const EVENT_LIMIT = 300
const NOTICE_LIMIT = 5
const NOTICE_MS = 8000 // how long a notice is shown; a new one replaces it
const COMM = { prio: 2, text: 'No valid data from the PLC', help: 'Check power, network and PLC address. Shown values are not live.' }

const newAlarms = () => ({ alarms: {}, events: [], pending: {} })

function log (state, now, line, text, prio) {
  state.events.unshift({ at: now, line, text, prio: prio || 0 })
  state.events.length = Math.min(state.events.length, EVENT_LIMIT)
}

/**
 * Raise or clear one alarm. `present` is true, false, or undefined when it cannot be known right now: the alarm then stays as it is.
 * A change must last for `on` or `off` ms. Returns the alarm if it is new and must be announced.
 */
function update (state, now, line, { key, prio, text, help, on = 0, off = 0 }, present) {
  const alarm = state.alarms[key]
  const active = !!alarm && !alarm.cleared
  if (present === undefined || present === active) { delete state.pending[key]; return }
  state.pending[key] ??= now
  if (now - state.pending[key] < (present ? on : off)) return
  delete state.pending[key]
  if (!present) {
    alarm.cleared = now
    log(state, now, line, `Cleared: ${alarm.text}`)
    return
  }
  state.alarms[key] = { key, line, prio, text, help, raised: now, cleared: 0, acked: 0, by: '', shelvedUntil: (alarm && alarm.shelvedUntil) || 0 }
  log(state, now, line, text, prio)
  if (!state.alarms[key].shelvedUntil) return state.alarms[key]
}

/** End expired shelving, and drop alarms that are both cleared and acknowledged. */
function prune (state, now) {
  for (const [key, alarm] of Object.entries(state.alarms)) {
    if (alarm.shelvedUntil && alarm.shelvedUntil <= now) { alarm.shelvedUntil = 0; log(state, now, alarm.line, `Shelving ended: ${alarm.text}`) }
    if (alarm.cleared && alarm.acked && !alarm.shelvedUntil) delete state.alarms[key]
  }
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

/** Alarms and events for the pages, the most urgent first. */
function listed (state, configs) {
  const name = id => configs.find(c => c.id === id)?.name || id
  return {
    alarms: Object.values(state.alarms).map(a => ({ ...a, name: name(a.line) }))
      .sort((a, b) => !!a.acked - !!b.acked || !!a.cleared - !!b.cleared || a.prio - b.prio || b.raised - a.raised),
    events: state.events.slice(0, 100).map(e => ({ ...e, name: name(e.line) }))
  }
}

/** Message shown on every page for new alarms of priority 1 and 2, or null. It repeats those of the notice it may replace. */
function notice (state, raised, configs, now) {
  if (!raised.some(a => a.prio < 3)) return null
  const urgent = Object.values(state.alarms).filter(a => a.prio < 3 && !a.acked && !a.shelvedUntil && now - a.raised < NOTICE_MS)
    .sort((a, b) => a.prio - b.prio || b.raised - a.raised)
  const rows = urgent.slice(0, NOTICE_LIMIT).map(a => `${configs.find(c => c.id === a.line).name}: ${a.text}`)
  if (urgent.length > NOTICE_LIMIT) rows.push(`and ${urgent.length - NOTICE_LIMIT} more on the Alarms page`)
  return { payload: rows.join('; '), ui_update: { color: urgent.some(a => a.prio === 1) ? '#c62828' : '#8a5a00' } }
}

/** Alarms and events of a saved state. `keep` tells which alarms still exist in this HMI. */
function restoreAlarms (saved, keep) {
  const state = newAlarms()
  if (!saved || typeof saved !== 'object') return state
  if (Array.isArray(saved.events)) state.events = saved.events
  for (const alarm of Object.values(saved.alarms || {})) if (keep(alarm)) state.alarms[alarm.key] = { ...alarm }
  return state
}

if (typeof module !== 'undefined') module.exports = { COMM, newAlarms, log, update, prune, command, listed, notice, restoreAlarms }
