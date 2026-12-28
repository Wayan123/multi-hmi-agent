<template>
  <div class="sig">
    <div v-if="!plcs.length" class="sig-note">Waiting for the first data…</div>
    <template v-else>
      <a v-if="unacked.length" class="sig-alarm" href="./alarms"><strong>{{ unacked[0].name }}: {{ unacked[0].text }}</strong><span>{{ unacked.length }} unacknowledged</span></a>
      <label class="sig-find">Find a signal <input v-model.trim="find" type="search" placeholder="Name, address or description"></label>
      <section v-for="p in plcs" :key="p.id" :aria-label="p.name">
        <header>
          <h2>{{ p.name }} <small>{{ p.protocol }} · {{ p.endpoint }}</small></h2>
          <p v-if="p.live" class="sig-note"><b v-if="refused(p)" class="sig-why">{{ refused(p) }} refused by the PLC.</b> Updated {{ (p.age / 1000).toFixed(1) }} s ago</p>
          <p v-else class="sig-down"><strong>No data.</strong> {{ p.reason }}. <span>{{ p.action }}</span></p>
        </header>
        <template v-for="g in groups(p)" :key="g.title">
          <h3>{{ g.title }}</h3>
          <dl>
            <div v-for="s in g.signals" :key="s.name" :class="{ on: s.value === true, none: s.value === null }">
              <dt>{{ s.name }}<small>{{ s.address }}<template v-if="s.description"> · {{ s.description }}</template><template v-if="s.type !== 'BOOL'"> · <a href="./trends" :aria-label="'Trend of ' + s.name" @click="trend(p.id + ':' + s.name)">Trend</a></template></small><small v-if="s.range" class="sig-why">Raw value {{ s.range }} the range {{ s.scale.min }} to {{ s.scale.max }}</small><small v-if="s.limit" class="sig-why">At or {{ s.limit === 'high' ? 'above' : 'below' }} the alarm limit {{ s.limits[s.limit] }}{{ s.unit ? ' ' + s.unit : '' }}</small><small v-if="s.refused || s.invalid" class="sig-why">{{ s.refused || s.invalid }}</small></dt>
              <dd>{{ text(s) }}<small v-if="s.raw !== undefined">raw {{ raw(s) }}</small></dd>
            </div>
          </dl>
        </template>
        <details v-if="p.skipped.length" class="sig-note">
          <summary>{{ p.skipped.length }} {{ p.skipped.length === 1 ? 'signal is' : 'signals are' }} not read</summary>
          <ul><li v-for="s in p.skipped" :key="s.name"><b>{{ s.name }}</b> ({{ s.address }}): {{ s.reason }}</li></ul>
        </details>
      </section>
      <p v-if="find && !plcs.some(p => groups(p).length)" class="sig-note">No signal matches “{{ find }}”.</p>
    </template>
  </div>
</template>

<script>
export default {
  data () { return { find: '' } },
  computed: {
    plcs () { return (this.msg && this.msg.payload && this.msg.payload.plcs) || [] },
    unacked () { return this.msg.payload.alarms.filter(a => !a.acked && !a.shelvedUntil) }
  },
  methods: {
    trend (key) { // the Trends page opens with this signal first
      try {
        const saved = JSON.parse(localStorage.getItem('hmi-trends')) || {}
        localStorage.setItem('hmi-trends', JSON.stringify({ ...saved, picked: [key, ...(saved.picked || []).filter(k => k !== key)].slice(0, 4) }))
      } catch {}
    },
    refused: plc => plc.signals.filter(s => s.refused).length,
    groups (plc) {
      const wanted = this.find.toLowerCase()
      const found = plc.signals.filter(s => `${s.name} ${s.address} ${s.description} ${s.refused ? 'refused ' + s.refused : ''} ${s.invalid ? 'not valid ' + s.invalid : ''}`.toLowerCase().includes(wanted))
      return [['Inputs', 'input'], ['Outputs', 'output'], [plc.signals.some(s => s.role) ? 'Other signals' : 'Signals', '']]
        .map(([title, role]) => ({ title, signals: found.filter(s => s.role === role) }))
        .filter(g => g.signals.length)
    },
    raw: s => s.type === 'REAL' ? +s.raw.toPrecision(7) : s.raw,
    text (s) {
      if (s.value === null) return s.refused ? 'Refused' : s.invalid ? 'Not valid' : 'No data'
      if (typeof s.value === 'boolean') return s.value ? 'On' : 'Off'
      const value = s.scale ? s.value.toFixed(s.scale.decimals) : s.type === 'REAL' ? +s.value.toPrecision(7) : s.value
      return `${value}${s.unit ? ' ' + s.unit : ''}`
    }
  }
}
</script>

<style>
.sig { color: #e6e9ec; display: grid; gap: 24px; text-align: left; font-size: 15px; line-height: 1.4; }
.sig-note { color: #a3abb3; margin: 0; }
.sig-alarm { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; min-height: 48px; padding: 8px 14px; border: 2px solid #f0b429; border-radius: 4px; color: inherit; text-decoration: none; } .sig-alarm span { margin-left: auto; color: #a3abb3; }
.sig-find { display: grid; gap: 4px; max-width: 420px; color: #a3abb3; }
.sig-find input { min-height: 44px; padding: 0 12px; border: 1px solid #66707a; border-radius: 4px; background: #15181b; color: #e6e9ec; font: inherit; }
.sig section { display: grid; gap: 10px; }
.sig header { display: flex; flex-wrap: wrap; gap: 4px 20px; align-items: baseline; justify-content: space-between; border-bottom: 1px solid #363c43; padding-bottom: 8px; }
.sig h2 { margin: 0; font-size: 20px; font-weight: 600; } .sig h2 small { margin-left: 8px; font-size: 14px; font-weight: 400; color: #a3abb3; }
.sig h3 { margin: 4px 0 0; font-size: 15px; font-weight: 600; color: #a3abb3; }
.sig-down { margin: 0; } .sig-down strong { color: #ff6b61; } .sig-down span { color: #a3abb3; }
.sig dl { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 290px), 1fr)); gap: 0 24px; margin: 0; }
.sig dl div { display: flex; justify-content: space-between; align-items: center; gap: 16px; min-height: 48px; padding: 6px 0; border-bottom: 1px solid #2b3036; }
.sig dt { min-width: 0; overflow-wrap: anywhere; } .sig dt small { display: block; font-size: 13px; color: #a3abb3; }
.sig dt a { display: inline-block; min-height: 24px; color: #8ab4d8; }
.sig .sig-why, .sig dt .sig-why { color: #f0b429; }
.sig dd { margin: 0; flex: none; padding: 2px 10px; border: 1px solid transparent; border-radius: 4px; font-weight: 600; font-variant-numeric: tabular-nums; text-align: right; }
.sig dd small { display: block; font-size: 13px; font-weight: 400; color: #a3abb3; }
.sig .on dd { background: #f4f6f8; color: #111; } .sig .none dd { color: #a3abb3; font-weight: 400; }
.sig summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; text-decoration: underline; } .sig ul { margin: 0; padding-left: 20px; }
.sig :is(a, input, summary):focus-visible { outline: 3px solid #8ab4d8; outline-offset: 2px; }
</style>
