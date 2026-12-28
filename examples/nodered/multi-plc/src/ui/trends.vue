<template>
  <div class="tr">
    <div class="tr-bar">
      <label>Add a signal
        <select :value="''" :disabled="picked.length >= 4" @change="add($event.target.value)">
          <option value="">{{ picked.length >= 4 ? 'Remove a chart first (4 at most)' : 'Choose…' }}</option>
          <optgroup v-for="g in groups" :key="g.plc" :label="g.plc"><option v-for="s in g.signals" :key="s.key" :value="s.key">{{ s.name }}{{ s.unit ? ' (' + s.unit + ')' : '' }}</option></optgroup>
        </select>
      </label>
      <div v-if="charts.length && !error" class="tr-save">
        <label><input v-model="comma" type="checkbox" @change="save()"> Decimal comma (5,2)</label>
        <a :href="'../api/trends?format=csv&minutes=' + minutes + (comma ? '&decimal=comma&' : '&') + query" download>Save as CSV</a>
      </div>
      <div role="group" aria-label="Time shown"><button v-for="m in [10, 60]" :key="m" :aria-pressed="minutes === m" @click="minutes = m; save()">{{ m === 60 ? '1 hour' : m + ' min' }}</button></div>
    </div>
    <p v-if="error" class="tr-down" role="status"><strong>Not live.</strong> The HMI does not answer{{ data ? ', the charts stopped at ' + clock(data.now) : '' }}.</p>
    <p v-if="!picked.length" class="tr-note">Choose a signal to see its last hour. Numbers only.</p>
    <section v-for="c in charts" :key="c.key" :aria-label="c.name" :class="{ old: error }">
      <header>
        <h2>{{ c.name }} <small>{{ c.plc }}{{ c.description ? ' · ' + c.description : '' }}</small></h2>
        <strong v-if="c.state" class="tr-why">{{ c.state }}</strong><strong v-else>{{ show(c, c.value) }}</strong>
        <button @click="remove(c.key)" :aria-label="'Remove ' + c.name">Remove</button>
      </header>
      <template v-if="c.first">
        <div class="tr-plot" :style="{ paddingLeft: c.axis + 'ch' }">
          <div class="tr-area" @pointermove="point($event, c)" @pointerdown="point($event, c)" @pointerleave="at = null">
            <span v-for="t in c.ticks" :key="t.y" class="tr-y" :style="{ top: t.y + '%' }">{{ t.text }}</span>
            <svg viewBox="0 0 1000 100" preserveAspectRatio="none" role="img" :aria-label="`${c.name}: lowest ${show(c, c.lowest)}, highest ${show(c, c.highest)}`">
              <line v-for="t in c.ticks" :key="t.y" class="grid" x1="0" x2="1000" :y1="t.y" :y2="t.y" />
              <polygon v-for="(p, i) in c.shapes" :key="i" :points="p" />
              <line v-for="l in c.lines" :key="l.side" class="limit" x1="0" x2="1000" :y1="l.y" :y2="l.y" />
              <line v-if="at !== null" class="cursor" :x1="(at + .5) / c.count * 1000" :x2="(at + .5) / c.count * 1000" y1="0" y2="100" />
            </svg>
            <span v-for="l in c.lines" :key="l.side" class="tr-limit" :class="l.side" :style="{ top: l.y + '%' }">Alarm {{ l.side }} {{ show(c, l.value) }}</span>
          </div>
          <div class="tr-x"><span v-for="t in c.times" :key="t">{{ t }}</span></div>
        </div>
        <p class="tr-note">{{ readout(c) }}</p>
      </template>
      <p v-else class="tr-note">No valid value in the last {{ minutes === 60 ? 'hour' : minutes + ' minutes' }}.</p>
    </section>
    <p v-if="charts.length" class="tr-note">A gap means that there was no valid value. The history starts again when the HMI restarts.</p>
  </div>
</template>

<script>
export default {
  data () {
    let saved = {}
    try { saved = JSON.parse(localStorage.getItem('hmi-trends')) || {} } catch {}
    return { signals: [], picked: Array.isArray(saved.picked) ? saved.picked : [], minutes: saved.minutes === 60 ? 60 : 10, comma: saved.comma ?? (1.5).toLocaleString().includes(','), data: null, error: false, at: null }
  },
  mounted () { this.load(); this.timer = setInterval(this.load, 2000) },
  unmounted () { clearInterval(this.timer) },
  computed: {
    query () { return this.picked.map(key => 'signal=' + encodeURIComponent(key)).join('&') },
    groups () {
      const free = this.signals.filter(s => !this.picked.includes(s.key))
      return [...new Set(free.map(s => s.plc))].map(plc => ({ plc, signals: free.filter(s => s.plc === plc) }))
    },
    charts () { return this.data ? this.picked.map(key => this.data.series.find(s => s.key === key)).filter(Boolean).map(this.chart) : [] }
  },
  methods: {
    async get (query) {
      const response = await fetch('../api/trends' + query, { signal: AbortSignal.timeout(4000) })
      if (!response.ok) throw new Error(response.status)
      return response.json()
    },
    async load () {
      if (this.busy) return
      this.busy = true
      try {
        if (!this.signals.length) {
          this.signals = (await this.get('')).signals
          if (this.signals.length) this.picked = this.picked.filter(key => this.signals.some(s => s.key === key)).slice(0, 4)
        }
        if (this.picked.length) this.data = await this.get('?' + this.query)
        this.error = false
      } catch { this.error = true } finally { this.busy = false }
    },
    save () { try { localStorage.setItem('hmi-trends', JSON.stringify({ picked: this.picked, minutes: this.minutes, comma: this.comma })) } catch {} },
    add (key) { if (key) { this.picked.push(key); this.save(); this.load() } },
    remove (key) { this.picked = this.picked.filter(k => k !== key); this.save() },
    clock: ms => new Date(ms).toLocaleTimeString(),
    show (c, value) { return `${c.decimals === null ? (Number.isInteger(value) ? value : +value.toPrecision(7)) : value.toFixed(c.decimals)}${c.unit ? ' ' + c.unit : ''}` },
    chart (s) {
      const count = this.minutes * 60000 / this.data.stepMs
      const [low, high] = [s.low.slice(-count), s.high.slice(-count)]
      const known = low.map((v, i) => i).filter(i => low[i] !== null)
      const start = this.data.end - count * this.data.stepMs
      const base = { ...s, count, low, high, start, times: [0, .5, 1].map(f => new Date(start + f * count * this.data.stepMs).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })) }
      if (!known.length) return base
      const [lowest, highest] = [Math.min(...known.map(i => low[i])), Math.max(...known.map(i => high[i]))]
      const limits = Object.entries(s.limits).map(([side, value]) => ({ side, value }))
      // A failed sensor can be far outside its range. Keep the axis near the range, and draw such values at the edge.
      const inside = v => s.span ? Math.min(Math.max(v, s.span[0] - (s.span[1] - s.span[0]) * .1), s.span[1] + (s.span[1] - s.span[0]) * .1) : v
      let [bottom, top] = [Math.min(inside(lowest), ...limits.map(l => l.value)), Math.max(inside(highest), ...limits.map(l => l.value))]
      // Do not blow up the noise of a steady value to the full height.
      const least = s.span ? (s.span[1] - s.span[0]) * .1 : Math.max(Math.abs(top) * .02, 10 ** -(s.decimals ?? 0) * 10)
      const extra = Math.max((least - (top - bottom)) / 2, (top - bottom) * .05)
      bottom -= extra; top += extra
      const y = v => +(100 - (Math.min(Math.max(v, bottom), top) - bottom) / (top - bottom) * 100).toFixed(2)
      const x = n => +(n / count * 1000).toFixed(2)
      const unit = 10 ** Math.floor(Math.log10((top - bottom) / 3))
      const gap = [1, 2, 5, 10].map(n => n * unit).find(n => (top - bottom) / n <= 4.5)
      const places = Math.max(0, -Math.floor(Math.log10(gap) + 1e-9))
      const ticks = []
      for (let n = Math.ceil(bottom / gap); n * gap <= top; n++) ticks.push({ y: y(n * gap), text: (n * gap).toFixed(places) })
      const runs = []
      for (const i of known) { const last = runs.at(-1); if (last && last.at(-1) === i - 1) last.push(i); else runs.push([i]) }
      const shapes = runs.map(run => {
        const at = run.length > 1 ? run.map(i => [i, i + .5]) : [[run[0], run[0]], [run[0], run[0] + 1]]
        return [...at.map(([i, n]) => `${x(n)},${y(high[i])}`), ...at.reverse().map(([i, n]) => `${x(n)},${y(low[i])}`)].join(' ')
      })
      return { ...base, first: true, axis: Math.max(4, ...ticks.map(t => t.text.length)) + 1, from: known[0], to: known.at(-1), lowest, highest, ticks, shapes, lines: limits.map(l => ({ ...l, y: y(l.value) })) }
    },
    point (event, c) {
      const box = event.currentTarget.getBoundingClientRect()
      this.at = Math.min(c.count - 1, Math.max(0, Math.floor((event.clientX - box.left) / box.width * c.count)))
    },
    readout (c) {
      if (this.at !== null && this.at < c.count) {
        const [low, high] = [c.low[this.at], c.high[this.at]]
        return `${this.clock(c.start + this.at * this.data.stepMs)}: ${low === null ? 'no valid value' : low === high ? this.show(c, low) : this.show(c, low) + ' to ' + this.show(c, high)}`
      }
      const change = +((c.low[c.to] + c.high[c.to] - c.low[c.from] - c.high[c.from]) / 2).toFixed(c.decimals ?? 6) + 0 // no -0
      return `Lowest ${this.show(c, c.lowest)}, highest ${this.show(c, c.highest)}, change since ${this.clock(c.start + c.from * this.data.stepMs)}: ${change > 0 ? '+' : ''}${this.show(c, change)}`
    }
  }
}
</script>

<style>
.tr { color: #e6e9ec; display: grid; gap: 20px; text-align: left; font-size: 15px; line-height: 1.4; }
.tr p { margin: 0; } .tr-note { color: #a3abb3; } .tr-down strong { color: #ff6b61; } .tr .tr-why { color: #f0b429; }
.tr-bar { display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: end; justify-content: space-between; }
.tr-bar label { display: grid; gap: 4px; flex: 0 1 420px; min-width: 0; color: #a3abb3; }
.tr :is(select, button, .tr-save a) { min-height: 44px; padding: 0 14px; border: 1px solid #66707a; border-radius: 4px; background: #2a2f35; color: #e6e9ec; font: inherit; cursor: pointer; }
.tr .tr-save { display: flex; flex-wrap: wrap; gap: 4px 16px; margin-left: auto; } .tr-save :is(a, label) { display: flex; align-items: center; min-height: 44px; text-decoration: none; }
.tr .tr-save label { flex: none; gap: 8px; cursor: pointer; } .tr-save input { width: 20px; height: 20px; accent-color: #8ab4d8; }
.tr select { appearance: auto; width: 100%; } .tr select:disabled { opacity: .6; }
.tr button[aria-pressed=true] { background: #e6e9ec; color: #111; } .tr [role=group] { display: flex; gap: 8px; }
.tr :is(select, button, a, input):focus-visible { outline: 3px solid #8ab4d8; outline-offset: 2px; }
.tr section { display: grid; gap: 10px; min-width: 0; padding-top: 16px; border-top: 1px solid #363c43; } .tr section.old { opacity: .5; }
.tr header { display: flex; gap: 8px 16px; align-items: center; } .tr header strong { font-size: 20px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.tr h2 { flex: 1; min-width: 0; margin: 0; font-size: 17px; font-weight: 600; overflow-wrap: anywhere; } .tr h2 small { display: block; font-size: 13px; font-weight: 400; color: #a3abb3; }
.tr-plot { font-variant-numeric: tabular-nums; }
.tr-area { position: relative; height: 180px; background: #15181b; touch-action: pan-y; } .tr-area svg { display: block; width: 100%; height: 100%; }
.tr-area :is(line, polygon) { vector-effect: non-scaling-stroke; } .tr-area polygon { fill: #8ab4d8; fill-opacity: .35; stroke: #8ab4d8; stroke-width: 2; stroke-linejoin: round; }
.tr-area .grid { stroke: #2b3036; } .tr-area .limit { stroke: #f0b429; stroke-width: 1.5; stroke-dasharray: 6 4; } .tr-area .cursor { stroke: #e6e9ec; }
.tr-y { position: absolute; right: 100%; margin-right: 8px; transform: translateY(-50%); text-align: right; font-size: 13px; color: #a3abb3; font-variant-numeric: tabular-nums; }
.tr-limit { position: absolute; left: 6px; padding: 0 4px; font-size: 13px; color: #f0b429; background: #15181bcc; pointer-events: none; } .tr-limit.low { transform: translateY(-100%); }
.tr-x { display: flex; justify-content: space-between; padding-top: 4px; font-size: 13px; color: #a3abb3; font-variant-numeric: tabular-nums; }
@media (max-width: 600px) { .tr header { flex-wrap: wrap; } .tr h2 { flex-basis: 100%; } .tr header button { margin-left: auto; } }
</style>
