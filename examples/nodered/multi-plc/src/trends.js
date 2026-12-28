// Recent history of the number signals. signals.mjs copies this file into the "Signals" and "Trends" function nodes.
// Pure functions: every call receives the time, so the tests control the clock.
const STEP_MS = 5000
const POINTS = 720 // one hour
const SERIES_LIMIT = 4 // charts on one page

const newTrends = () => ({ step: 0, series: new Map() })

/** Add the shown values of one view. Each step keeps the lowest and highest value, so a short peak stays visible. A step without a valid value is a gap. */
function record (trends, { plcs }, now) {
  const step = Math.floor(now / STEP_MS)
  if (step < trends.step) trends.series.clear() // the clock was set back: old points would be drawn in the future
  for (let s = Math.max(trends.step + 1, step - POINTS + 1); s <= step; s++) {
    for (const { low, high } of trends.series.values()) low[s % POINTS] = high[s % POINTS] = NaN
  }
  trends.step = step
  const i = step % POINTS
  for (const plc of plcs) {
    for (const signal of plc.signals) {
      if (signal.type === 'BOOL') continue
      const key = `${plc.id}:${signal.name}`
      let line = trends.series.get(key)
      if (!line) trends.series.set(key, line = { low: new Float64Array(POINTS).fill(NaN), high: new Float64Array(POINTS).fill(NaN) })
      Object.assign(line, { plc: plc.name, signal, state: plc.live ? null : 'No data' })
      const { value } = signal
      if (typeof value !== 'number') continue
      if (!(line.low[i] <= value)) line.low[i] = value
      if (!(line.high[i] >= value)) line.high[i] = value
    }
  }
}

/** The signals that have a trend, or with `keys` the points of up to four of them, oldest first. Gaps are null. */
function trendData (trends, keys, now) {
  const about = ([key, { plc, signal: { name, unit, description, scale, limits } }]) => ({ key, plc, name, unit, description, decimals: scale?.decimals ?? null, limits: limits || {} })
  if (!keys) return { signals: [...trends.series].map(about) }
  const ordered = values => Array.from({ length: POINTS }, (_, n) => { const value = values[(trends.step + 1 + n) % POINTS]; return Number.isNaN(value) ? null : value })
  const span = ({ scale }) => {
    if (scale?.min === undefined) return null
    return [scale.min, scale.max].map(raw => Number((raw * scale.factor + scale.offset).toFixed(scale.decimals))).sort((a, b) => a - b)
  }
  return {
    now, stepMs: STEP_MS, end: (trends.step + 1) * STEP_MS,
    series: [...new Set(keys)].filter(key => trends.series.has(key)).slice(0, SERIES_LIMIT).map(key => {
      const line = trends.series.get(key)
      const { value, refused, invalid } = line.signal
      return { ...about([key, line]), span: span(line.signal), value, state: value !== null ? null : line.state || (refused ? 'Refused' : invalid ? 'Not valid' : 'No data'), low: ordered(line.low), high: ordered(line.high) }
    })
  }
}

if (typeof module !== 'undefined') module.exports = { STEP_MS, POINTS, newTrends, record, trendData }
