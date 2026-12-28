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

/** The same points as a CSV file: one row for each finished step, from the first one with a value. A gap is an empty cell.
 * `comma` writes 5,2 and separates with semicolons: Excel needs that where Windows uses a decimal comma, such as in Indonesia and most of Europe. */
function trendCsv (trends, keys, minutes, now, comma = false) {
  const { series, end } = trendData(trends, keys, now)
  const local = date => {
    const [month, day, hours, minutes, seconds] = [date.getMonth() + 1, date.getDate(), date.getHours(), date.getMinutes(), date.getSeconds()].map(n => String(n).padStart(2, '0'))
    return `${date.getFullYear()}-${month}-${day} ${hours}:${minutes}:${seconds}`
  }
  const quote = text => /[",;\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
  const cell = value => value === null ? '' : String(Number.isInteger(value) ? value : +value.toPrecision(7)).replace('.', comma ? ',' : '.') // a REAL has 7 digits
  const rows = [['time_local', 'time_utc', ...series.flatMap(s => ['lowest', 'highest'].map(side => quote(`${s.plc}: ${s.name} ${side}${s.unit ? ` (${s.unit})` : ''}`)))]]
  for (let n = Math.max(0, POINTS - 1 - minutes * 60000 / STEP_MS); n < POINTS - 1; n++) { // the last step is not finished
    const values = series.flatMap(s => [s.low[n], s.high[n]])
    if (rows.length === 1 && values.every(v => v === null)) continue
    const at = new Date(end - (POINTS - n) * STEP_MS)
    rows.push([local(at), at.toISOString().replace('.000', ''), ...values.map(cell)])
  }
  return {
    name: `trend-${local(new Date(now)).slice(0, 16).replace(/[ :]/g, '-')}.csv`,
    text: '\uFEFF' + rows.map(row => row.join(comma ? ';' : ',') + '\r\n').join('') // Excel needs the mark to read °C
  }
}

if (typeof module !== 'undefined') module.exports = { STEP_MS, POINTS, newTrends, record, trendData, trendCsv }
