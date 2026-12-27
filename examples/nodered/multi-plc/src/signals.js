// Signal page state. signals.mjs copies this file into the "Signals" function node.
// Pure functions: every call receives the time, so the tests control the clock.
const STALE_MS = 3000 // no sample for this long: the values are not live and are hidden
const PROBLEM_MS = 60 * 1000 // the PLC node repeats a problem on every retry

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
        const shown = { ...signal, ...scaled(raw, signal.scale), refused: (live && refused[key]) || null }
        if (!validKey || raw === null || values[validKey] === true) return shown
        // Some ladders turn the valid signal off during every request to the sensor. Show the last confirmed value for one update.
        if (values[validKey] === false && before?.[validKey] === true && usable(before[key])) return { ...shown, ...scaled(before[key], signal.scale) }
        // Off for longer, refused or not read: only a valid signal that is On confirms the value.
        return { ...shown, value: null, range: null, raw: typeof raw === 'number' ? raw : undefined, invalid: values[validKey] === false ? `${signal.valid} is off` : `${signal.valid} could not be read` }
      })
    }
  })
  return { now, plcs }
}

if (typeof module !== 'undefined') module.exports = { sample, problem, view }
