<template>
  <div class="hmi">
    <div v-if="!data" class="hmi-empty">Waiting for the HMI core…</div>
    <template v-else>
      <a v-if="top" class="hmi-banner" :class="'p' + top.prio" href="./alarms">
        <span class="hmi-prio" :class="'p' + top.prio">{{ top.prio }}</span>
        <strong>{{ top.name }}: {{ top.text }}</strong>
        <span class="hmi-banner-more">{{ unacked.length }} unacknowledged</span>
      </a>
      <div v-if="data.lines.some(l => l.simulated)" class="hmi-sim">Simulated PLCs. No real machine is connected.</div>

      <div class="hmi-cards" role="group" aria-label="Lines">
        <button v-for="l in data.lines" :key="l.id" class="hmi-card" :class="[l.status.code, { selected: line.id === l.id }]" :aria-pressed="line.id === l.id" @click="selected = l.id">
          <span class="hmi-card-head"><span>{{ l.name }}</span><small>{{ l.protocol }}</small></span>
          <span class="hmi-state">{{ l.status.label }}<small v-if="l.status.remaining"> {{ (l.status.remaining / 1000).toFixed(1) }} s</small></span>
          <span class="hmi-reason">{{ l.status.reason }}</span>
          <svg class="hmi-belt" viewBox="0 0 220 46" aria-hidden="true">
            <g :class="{ moving: l.status.code === 'running' }">
              <line x1="16" y1="16" x2="204" y2="16" class="belt" /><line x1="16" y1="36" x2="204" y2="36" class="belt" />
              <g v-for="x in [16, 63, 110, 157, 204]" :key="x" :transform="`translate(${x} 26)`"><g class="roller"><circle r="10" /><line x1="-7" x2="7" /></g></g>
            </g>
          </svg>
          <span class="hmi-strip"><i v-for="(s, i) in strip(l)" :key="i" :class="s.code" :style="{ left: s.left + '%', width: s.width + '%' }"></i></span>
        </button>
      </div>

      <section class="hmi-detail" :aria-label="line.name">
        <header>
          <div><h2>{{ line.name }}</h2><p>{{ line.cpu }} · {{ line.endpoint }}</p></div>
          <p class="hmi-next" :class="line.status.code"><strong>{{ line.status.label }}</strong><span>{{ line.status.action || line.status.reason }}</span></p>
        </header>

        <div class="hmi-rung" :class="{ dead: !line.live }">
          <span class="rail" :class="{ on: line.live }"></span>
          <template v-for="c in contacts" :key="c.tag">
            <span class="wire" :class="{ on: c.fed }"></span>
            <span class="contact" :class="{ on: c.closed, open: c.closed === false, na: !c.address }">
              <b>{{ c.label }}</b><em aria-hidden="true"></em><small>{{ c.address || 'not read' }}</small><span>{{ c.text }}</span>
            </span>
          </template>
          <span class="wire" :class="{ on: running }"></span>
          <span class="coils">
            <span class="coil" :class="{ on: tag('horn') }"><b>Horn, 3 s</b><small>{{ line.addresses.horn }}</small><span>{{ onOff('horn') }}</span></span>
            <span class="coil" :class="{ on: tag('motor') }"><b>Motor command</b><small>{{ line.addresses.motor }}</small><span>{{ onOff('motor') }}</span></span>
          </span>
        </div>

        <dl class="hmi-facts">
          <div><dt>Last stop</dt><dd>{{ lastStop }}</dd></div>
          <div><dt>Starts seen</dt><dd>{{ line.starts }}</dd></div>
          <div><dt>Trips seen</dt><dd>{{ line.trips }}</dd></div>
          <div><dt>Observed run time</dt><dd>{{ duration(line.runMs) }}</dd></div>
          <div><dt>Last sample</dt><dd>{{ line.age === null ? 'none' : (line.age / 1000).toFixed(1) + ' s ago' }}</dd></div>
        </dl>

        <div class="hmi-history">
          <h3>Last 10 minutes</h3>
          <div class="hmi-strip tall"><i v-for="(s, i) in strip(line)" :key="i" :class="s.code" :style="{ left: s.left + '%', width: s.width + '%' }" :title="names[s.code]"></i></div>
          <ul><li v-for="code in used" :key="code"><i :class="code"></i>{{ names[code] }}</li></ul>
        </div>
      </section>
    </template>
  </div>
</template>

<script>
export default {
  data () {
    return {
      selected: null,
      names: { waiting: 'Connecting', offline: 'No data', fault: 'Fault', running: 'Running', starting: 'Starting', blocked: 'Blocked', release: 'Release Start', ready: 'Ready' }
    }
  },
  computed: {
    data () { return this.msg && this.msg.payload && this.msg.payload.lines ? this.msg.payload : null },
    line () { return this.data.lines.find(l => l.id === this.selected) || this.data.lines[0] },
    unacked () { return this.data.alarms.filter(a => !a.acked && !a.shelvedUntil) },
    top () { return this.unacked[0] },
    running () { return !!(this.tag('horn') || this.tag('motor')) },
    contacts () {
      const label = { stopOk: 'Stop', estopOk: 'E-stop', guardOk: 'Guard', ...this.line.labels }
      const start = this.tag('start')
      const list = [{ tag: 'start', label: 'Start or seal-in', address: this.line.addresses.start, closed: this.line.live ? this.running || !!start : undefined, text: !this.line.live ? 'unknown' : this.running ? 'sealed in' : start ? 'pressed' : 'not pressed' }]
      for (const tag of ['stopOk', 'estopOk', 'guardOk']) {
        const address = this.line.addresses[tag]
        const closed = address ? this.tag(tag) : undefined
        list.push({ tag, label: label[tag], address, closed, text: !address ? 'not in program' : closed === undefined ? 'unknown' : closed ? 'healthy' : 'open' })
      }
      let fed = this.line.live
      for (const c of list) { c.fed = fed; fed = fed && (c.closed || !c.address) }
      return list
    },
    lastStop () {
      const s = this.line.lastStop
      if (!s) return 'none seen'
      const cause = s.first.length ? s.first.join(' and ') + (s.together ? ' (same poll)' : ' first') : 'cause not seen'
      return `${cause}, ${new Date(s.at).toLocaleTimeString()}`
    },
    used () { return [...new Set(this.line.history.map(h => h.code))] }
  },
  methods: {
    tag (name) { return this.line.live && this.line.tags ? this.line.tags[name] : undefined },
    onOff (name) { const v = this.tag(name); return v === undefined ? 'unknown' : v ? 'on' : 'off' },
    duration (ms) { const s = Math.floor(ms / 1000); return `${Math.floor(s / 3600)} h ${Math.floor(s / 60) % 60} min ${s % 60} s` },
    strip (l) {
      const start = this.data.now - this.data.windowMs
      return l.history.map((h, i) => {
        const from = Math.max(h.from, start)
        const to = i + 1 < l.history.length ? l.history[i + 1].from : this.data.now
        return { code: h.code, left: (from - start) / this.data.windowMs * 100, width: Math.max(0, (to - from) / this.data.windowMs * 100) }
      })
    }
  }
}
</script>

<style>
.hmi { --ink: #e6e9ec; --dim: #a3abb3; --line: #363c43; --panel: #1f2327; --live: #f4f6f8; --p1: #ff6b61; --p2: #f2b134; --p3: #8ab4d8; color: var(--ink); display: grid; gap: 16px; font-size: 15px; line-height: 1.4; text-align: left; }
.hmi small { font-size: 13px; }
.hmi-empty, .hmi-sim { color: var(--dim); }
.hmi-sim { border-left: 3px solid var(--dim); padding-left: 10px; font-size: 14px; }
.hmi-banner { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 8px 14px; border: 2px solid; border-radius: 4px; color: var(--ink); text-decoration: none; flex-wrap: wrap; }
.hmi-banner.p1 { border-color: var(--p1); } .hmi-banner.p2 { border-color: var(--p2); } .hmi-banner.p3 { border-color: var(--p3); }
.hmi-banner-more { margin-left: auto; color: var(--dim); }
.hmi-prio { display: inline-grid; place-items: center; width: 26px; height: 26px; font-weight: 700; color: #111; flex: none; }
.hmi-prio.p1 { background: var(--p1); }
.hmi-prio.p2 { background: var(--p2); clip-path: polygon(50% 0, 100% 100%, 0 100%); padding-top: 6px; font-size: 13px; }
.hmi-prio.p3 { background: var(--p3); border-radius: 50%; }
.hmi-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
.hmi-card { display: grid; gap: 6px; align-content: start; padding: 14px; background: var(--panel); border: 1px solid var(--line); border-radius: 4px; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.hmi-card:hover { border-color: #66707a; }
.hmi-card.selected { outline: 2px solid var(--live); outline-offset: -1px; }
.hmi :is(button, a):focus-visible { outline: 3px solid #8ab4d8; outline-offset: 2px; }
.hmi-card-head { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
.hmi-card-head small, .hmi-reason { color: var(--dim); }
.hmi-state { font-size: 26px; font-weight: 600; line-height: 1.2; }
.hmi-state small { margin-left: 8px; font-size: 18px; font-variant-numeric: tabular-nums; }
.hmi-reason { min-height: 1.4em; }
.hmi :is(.fault, .offline) .hmi-state, .hmi-next:is(.fault, .offline) strong { color: var(--p1); }
.hmi .blocked .hmi-state, .hmi-next:is(.blocked, .release) strong, .hmi .release .hmi-state { color: var(--p2); }
.hmi-belt { width: 100%; height: 46px; }
.hmi-belt .belt { stroke: #66707a; stroke-width: 2; }
.hmi-belt circle { fill: none; stroke: #66707a; stroke-width: 2; }
.hmi-belt .roller line { stroke: #66707a; stroke-width: 2; }
.hmi-belt .moving :is(.belt, circle, line) { stroke: var(--live); }
.hmi-belt .moving .roller { animation: hmi-roll 1.2s linear infinite; }
@keyframes hmi-roll { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .hmi-belt .moving .roller { animation: none; } }
.hmi-strip { position: relative; display: block; height: 8px; background: #15181b; overflow: hidden; }
.hmi-strip.tall { height: 28px; }
.hmi-strip i { position: absolute; top: 0; bottom: 0; }
.hmi i.running { background: var(--live); } .hmi i.starting { background: #8ab4d8; } .hmi i.ready { background: #59626b; } .hmi i.blocked { background: var(--p2); } .hmi i.release { background: #a8781c; } .hmi i.fault { background: var(--p1); }
.hmi i:is(.offline, .waiting) { background: repeating-linear-gradient(135deg, #59626b 0 3px, #15181b 3px 7px); }
.hmi-detail { display: grid; gap: 20px; padding: 18px; background: var(--panel); border: 1px solid var(--line); border-radius: 4px; min-width: 0; }
.hmi-detail header { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.hmi-detail h2 { font-size: 20px; font-weight: 600; } .hmi-detail h3 { font-size: 15px; font-weight: 600; margin-bottom: 8px; }
.hmi-detail header p { color: var(--dim); overflow-wrap: anywhere; }
.hmi-next { display: grid; max-width: 46ch; } .hmi-next strong { color: var(--ink); font-size: 18px; } .hmi-next span { color: var(--ink); }
.hmi-rung { display: flex; align-items: center; overflow-x: auto; padding: 6px 0; }
.hmi-rung .rail { width: 5px; align-self: stretch; background: #59626b; flex: none; }
.hmi-rung .wire { flex: 1 0 14px; height: 3px; background: #59626b; }
.hmi-rung .on:is(.rail, .wire) { background: var(--live); }
.contact, .coil { display: grid; justify-items: center; padding: 8px 10px; border: 1px solid var(--line); border-radius: 4px; text-align: center; color: var(--dim); min-width: 104px; flex: none; }
.contact b, .coil b { font-weight: 600; color: var(--ink); }
.contact em { width: 26px; height: 18px; margin: 4px 0; border: solid currentColor; border-width: 0 3px; }
.contact.on em { background: linear-gradient(currentColor, currentColor) center / 100% 4px no-repeat; }
.contact.on, .coil.on { border-color: var(--live); color: var(--ink); }
.contact.open { border-style: dashed; }
.contact.open:not(:nth-of-type(3)) { border-color: var(--p2); border-width: 2px; } .contact.open:not(:nth-of-type(3)) > span { color: var(--p2); font-weight: 600; }
.contact.na { opacity: .65; }
.coils { display: grid; gap: 8px; flex: none; } .coil { border-radius: 24px; padding: 8px 20px; }
.hmi-rung.dead { opacity: .6; }
.hmi-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; }
.hmi-facts dt { color: var(--dim); font-size: 14px; } .hmi-facts dd { font-size: 17px; font-variant-numeric: tabular-nums; }
.hmi-history ul { display: flex; flex-wrap: wrap; gap: 6px 18px; list-style: none; padding: 8px 0 0; font-size: 14px; color: var(--dim); } .hmi-history li i { display: inline-block; width: 12px; height: 12px; margin-right: 6px; }
@media (max-width: 760px) {
  .hmi-rung { display: grid; justify-items: stretch; overflow: visible; } .hmi-rung .rail { width: 100%; height: 5px; } .hmi-rung .wire { width: 3px; height: 14px; justify-self: center; }
  .coils { grid-template-columns: 1fr 1fr; }
}
</style>
