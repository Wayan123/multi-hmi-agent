<template>
  <div class="hmi alarms">
    <div v-if="!data" class="hmi-empty">Waiting for the HMI core…</div>
    <template v-else>
      <div class="al-bar">
        <h2>{{ active.length }} active, {{ unacked.length }} to acknowledge</h2>
        <button :disabled="!unacked.length" @click="act('ackAll')">Acknowledge all</button>
      </div>
      <p v-if="!shown.length" class="hmi-empty">No active or unacknowledged alarms.</p>
      <ul v-else class="al-list">
        <li v-for="a in shown" :key="a.key" :class="{ cleared: a.cleared, unacked: !a.acked }">
          <span class="hmi-prio" :class="'p' + a.prio" :aria-label="'Priority ' + a.prio">{{ a.prio }}</span>
          <div class="al-text"><strong>{{ a.name }}: {{ a.text }}</strong><span>{{ a.help }}</span></div>
          <div class="al-meta"><span>{{ a.cleared ? 'Cleared' : 'Active' }}, {{ a.acked ? 'acknowledged by ' + a.by : 'not acknowledged' }}</span><time>{{ time(a.raised) }}</time></div>
          <div class="al-actions">
            <button :disabled="!!a.acked" @click="act('ack', a.key)">Acknowledge</button>
            <button v-if="a.prio > 1" @click="act('shelve', a.key)">Shelve 10 min</button>
          </div>
        </li>
      </ul>

      <section v-if="shelved.length">
        <h3>Shelved</h3>
        <ul class="al-list">
          <li v-for="a in shelved" :key="a.key" class="cleared">
            <span class="hmi-prio" :class="'p' + a.prio">{{ a.prio }}</span>
            <div class="al-text"><strong>{{ a.name }}: {{ a.text }}</strong><span>{{ a.cleared ? 'Cleared' : 'Still active' }}</span></div>
            <div class="al-meta"><span>Returns at</span><time>{{ time(a.shelvedUntil) }}</time></div>
            <div class="al-actions"><button @click="act('unshelve', a.key)">Unshelve</button></div>
          </li>
        </ul>
      </section>

      <section>
        <h3>Events</h3>
        <label class="al-filter">{{ source }} <select v-model="filter"><option value="">All</option><option v-for="l in data.lines || data.plcs" :key="l.id" :value="l.id">{{ l.name }}</option></select></label>
        <p v-if="!events.length" class="hmi-empty">No events yet.</p>
        <table v-else>
          <thead><tr><th>Time</th><th>{{ source }}</th><th>Event</th></tr></thead>
          <tbody><tr v-for="(e, i) in events" :key="e.at + '-' + i"><td>{{ time(e.at) }}</td><td>{{ e.name }}</td><td>{{ e.text }}</td></tr></tbody>
        </table>
      </section>
      <p class="hmi-sim">Acknowledging or shelving changes this list only. It does not reset or control a PLC.</p>
    </template>
  </div>
</template>

<script>
export default {
  data () { return { filter: '' } },
  computed: {
    data () { return this.msg && this.msg.payload && this.msg.payload.alarms ? this.msg.payload : null },
    source () { return this.data.lines ? 'Line' : 'PLC' },
    shown () { return this.data.alarms.filter(a => !a.shelvedUntil) },
    shelved () { return this.data.alarms.filter(a => a.shelvedUntil) },
    active () { return this.shown.filter(a => !a.cleared) },
    unacked () { return this.shown.filter(a => !a.acked) },
    events () { return this.data.events.filter(e => !this.filter || e.line === this.filter) }
  },
  methods: {
    act (action, key) { this.send({ payload: { action, key } }) },
    time (ms) {
      const d = new Date(ms)
      return (d.toDateString() === new Date().toDateString() ? '' : d.toLocaleDateString() + ' ') + d.toLocaleTimeString()
    }
  }
}
</script>

<style>
.hmi { --ink: #e6e9ec; --dim: #a3abb3; --line: #363c43; --panel: #1f2327; --live: #f4f6f8; --p1: #ff6b61; --p2: #f2b134; --p3: #8ab4d8; color: var(--ink); display: grid; gap: 16px; font-size: 15px; line-height: 1.4; text-align: left; }
.hmi-prio { display: inline-grid; place-items: center; width: 26px; height: 26px; font-weight: 700; color: #111; flex: none; }
.hmi-prio.p1 { background: var(--p1); }
.hmi-prio.p2 { background: var(--p2); clip-path: polygon(50% 0, 100% 100%, 0 100%); padding-top: 6px; font-size: 13px; }
.hmi-prio.p3 { background: var(--p3); border-radius: 50%; }
.hmi-empty, .hmi-sim { color: var(--dim); } .hmi-sim { font-size: 14px; }
.alarms h2 { font-size: 20px; font-weight: 600; } .alarms h3 { font-size: 16px; font-weight: 600; margin: 8px 0; }
.al-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.alarms button, .alarms select { min-height: 44px; padding: 0 16px; border: 1px solid #66707a; border-radius: 4px; background: #2a2f35; color: var(--ink); font: inherit; cursor: pointer; }
.alarms select { appearance: auto; }
.alarms button:hover:not(:disabled) { background: #363c43; } .alarms button:disabled { opacity: .45; cursor: default; }
.alarms :is(button, select):focus-visible { outline: 3px solid #8ab4d8; outline-offset: 2px; }
.al-list { list-style: none; padding: 0; display: grid; gap: 8px; }
.al-list li { display: grid; grid-template-columns: 26px minmax(220px, 1fr) minmax(170px, auto) auto; gap: 14px; align-items: center; padding: 12px 14px; background: var(--panel); border: 1px solid var(--line); border-radius: 4px; }
.al-list li.unacked { border-color: var(--ink); } .al-list li.cleared .hmi-prio { opacity: .5; }
.al-text, .al-meta { display: grid; } .al-text span, .al-meta { color: var(--dim); } .al-meta { font-size: 14px; font-variant-numeric: tabular-nums; }
.al-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.al-filter { display: inline-flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.alarms table { width: 100%; border-collapse: collapse; } .alarms th, .alarms td { text-align: left; padding: 8px 12px 8px 0; border-bottom: 1px solid var(--line); vertical-align: top; } .alarms th { color: var(--dim); font-weight: 500; } .alarms td:first-child { white-space: nowrap; font-variant-numeric: tabular-nums; }
@media (max-width: 900px) { .al-list li { grid-template-columns: 26px 1fr; } .al-meta, .al-actions { grid-column: 2; } }
</style>
