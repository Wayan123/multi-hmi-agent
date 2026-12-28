// Signal page state and alarm conditions. signals.mjs copies this file and alarms.js into the "Signals" function node.
// Pure functions: every call receives the time, so the tests control the clock.
const { COMM, update, prune, restoreAlarms } = require('./alarms.js')
const STALE_MS = 3000 // no sample for this long: the values are not live and are hidden
const PROBLEM_MS = 60 * 1000 // the PLC node repeats a problem on every retry
const DELAY = { on: 2000, off: 10000 } // a value must stay bad or good for this long, so noise does not repeat an alarm
// Part of the range that the raw value may exceed without an alarm. A 4-20 mA transmitter measures from 3.8 to 20.5 mA
// and reports its own failure below 3.6 or above 21 mA (NAMUR NE 43). Zero noise of a healthy sensor stays inside too.
const MARGIN = { below: 0.02, above: 0.05 }

const usable = value => typeof value === 'boolean' || Number.isFinite(value)

/** Store one poll result. `refused` has the reason for each signal the PLC refuses. A sample with neither ages into "no data". */
function sample (state, id, values, refused, now) {
  if (Object.values(values || {}).some(usable) || Object.keys(refused || {}).length) {
    const { values: before, at } = state[id] || {}
    state[id] = { values, refused: refused || {}, at: now, problem: null, before: at && now - at <= STALE_MS ? before : null }
  }
}

/** A cause found by the PLC node, such as a refused login. Shown until data arrives. */
function problem (state, id, { reason, action }, now) {
  state[id] = { values: null, at: 0, ...state[id], problem: { reason, action, at: now } }
}

/** Shown value of a raw PLC value. `range` tells that the raw value is outside the range the scale was made for. */
function scaled (raw, scale) {
  if (raw === null || !scale) return { value: raw }
  const { factor, offset, decimals, min, max } = scale
  return { value: Number((raw * factor + offset).toFixed(decimals)) + 0, raw, range: raw < min ? 'below' : raw > max ? 'above' : null }
}

/** Tells whether the shown value has reached one of its alarm limits. */
function limited (shown) {
  const { value, limits } = shown
  return limits ? { ...shown, limit: value === null ? null : value >= limits.high ? 'high' : value <= limits.low ? 'low' : null } : shown
}

function view (state, configs, now) {
  const plcs = configs.map(({ signals, ...config }) => {
    const { values, refused, at, before, problem: found } = state[config.id] || {}
    const live = !!at && now - at <= STALE_MS
    const cause = found && now - found.at < PROBLEM_MS ? found : { reason: 'No valid data from the PLC', action: 'Check power, network, PLC address and the signal list.' }
    return {
      ...config, live, age: at ? now - at : null,
      reason: live ? null : cause.reason,
      action: live ? null : cause.action,
      signals: signals.map(({ key, validKey, ...signal }) => {
        const raw = live && usable(values[key]) ? values[key] : null
        const shown = limited({ ...signal, ...scaled(raw, signal.scale), refused: (live && refused[key]) || null })
        if (!validKey || raw === null || values[validKey] === true) return shown
        // Some ladders turn the valid signal off during every request to the sensor. Show the last confirmed value for one update.
        if (values[validKey] === false && before?.[validKey] === true && usable(before[key])) return limited({ ...shown, ...scaled(before[key], signal.scale) })
        // Off for longer, refused or not read: only a valid signal that is On confirms the value.
        return { ...shown, value: null, range: null, limit: null, raw: typeof raw === 'number' ? raw : undefined, invalid: values[validKey] === false ? `${signal.valid} is off` : `${signal.valid} could not be read` }
      })
    }
  })
  return { now, plcs }
}

/** Alarms of one PLC, each with `present`: true, false, or undefined when it cannot be known right now. */
function conditions (plc, waiting) {
  const known = check => plc.live ? check() : undefined
  const list = [{ ...COMM, key: `${plc.id}:comm`, present: plc.live ? false : waiting ? undefined : true }]
  const add = (code, name, text, help, check) => list.push({ key: `${plc.id}:${code}:${name}`, prio: 2, text, help, ...DELAY, present: known(check) })
  const groups = new Map() // one alarm for each valid signal, not one for each value it covers
  for (const s of plc.signals) {
    if (s.alarm === 'off') continue
    if (s.valid) groups.set(s.valid, [...(groups.get(s.valid) || []), s])
    const { min, max } = s.scale || {}
    const ranged = min !== undefined
    if (!ranged && !s.limits && !s.valid) continue
    const unread = s.value === null && !s.invalid
    add('read', s.name, `${s.name} cannot be read`, 'The PLC refuses the address or sends no usable number. Check the signal list and the PLC program.', () => unread)
    const out = ranged && s.value !== null && (s.raw < min - (max - min) * MARGIN.below || s.raw > max + (max - min) * MARGIN.above)
    if (ranged) add('range', s.name, `${s.name} is far outside its range`, 'Check the sensor, its wiring and the analog module. The shown value is not reliable.', () => s.value === null ? undefined : out)
    for (const side of ['high', 'low']) {
      const at = s.limits?.[side]
      // A failed sensor says nothing about the process.
      if (at !== undefined) add(side, s.name, `${s.name} is ${at}${s.unit ? ' ' + s.unit : ''} or ${side === 'high' ? 'higher' : 'lower'}`, 'Check the process. The value is on the Signals page.', () => s.value === null || out ? undefined : s.limit === side)
    }
  }
  for (const [valid, members] of groups) {
    const names = members.map(s => s.name)
    add('valid', valid, `Not valid: ${names.slice(0, 3).join(', ')}${names.length > 3 ? ` and ${names.length - 3} more` : ''}`, `${valid} is off or cannot be read. Check the sensor, its wiring and its communication.`,
      () => members.some(s => s.invalid) ? true : members.some(s => s.value !== null) ? false : undefined)
  }
  return list
}

/** Raise and clear the alarms for one view. Returns the new ones. */
function check (state, { plcs }, now) {
  const raised = []
  for (const plc of plcs) {
    for (const { present, ...alarm } of conditions(plc, plc.age === null && now - state.since <= STALE_MS)) {
      const added = update(state, now, plc.id, alarm, present)
      if (added) raised.push(added)
    }
  }
  prune(state, now)
  return raised
}

/** Alarm state after a start. Saved alarms that the signal list no longer has are dropped, and the texts follow the list. */
function alarmState (saved, { plcs }, now) {
  const current = new Map(plcs.flatMap(plc => conditions(plc, true)).map(({ key, text, help }) => [key, { text, help }]))
  const state = { since: now, ...restoreAlarms(saved, alarm => current.has(alarm.key)) }
  for (const alarm of Object.values(state.alarms)) Object.assign(alarm, current.get(alarm.key))
  return state
}

if (typeof module !== 'undefined') module.exports = { sample, problem, view, check, alarmState }
