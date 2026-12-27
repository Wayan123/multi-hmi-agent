<template>
  <div class="hmi sim">
    <p class="sim-note">These switches change the local PLC simulators, not a real PLC. The HMI pages only read.</p>
    <div v-if="!lines.length" class="sim-note">The simulator is not running. Start it with: npm run demo</div>
    <div class="sim-grid">
      <fieldset v-for="l in lines" :key="l.id">
        <legend>{{ l.name }}</legend>
        <button class="start" :disabled="!l.online" @click="press(l.id)">Press Start</button>
        <label v-for="s in switches.filter(s => s.key === 'online' || l.tags.includes(s.key))" :key="s.key">
          <input type="checkbox" :checked="l[s.key]" @change="set(l.id, { [s.key]: $event.target.checked })"> {{ s.label }}
        </label>
      </fieldset>
    </div>
  </div>
</template>

<script>
export default {
  data () {
    return { switches: [{ key: 'stopOk', label: 'Stop circuit healthy' }, { key: 'estopOk', label: 'E-stop healthy' }, { key: 'guardOk', label: 'Guard or permissive healthy' }, { key: 'online', label: 'Network connected' }] }
  },
  computed: { lines () { return this.msg && Array.isArray(this.msg.payload) ? this.msg.payload : [] } },
  methods: {
    set (line, change) { this.send({ payload: { line, change } }) },
    press (line) { this.set(line, { start: true }); setTimeout(() => this.set(line, { start: false }), 700) }
  }
}
</script>

<style>
.sim { color: #e6e9ec; display: grid; gap: 16px; text-align: left; font-size: 15px; }
.sim-note { color: #a3abb3; }
.sim-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
.sim fieldset { display: grid; align-content: start; gap: 4px; padding: 12px 14px; border: 1px solid #363c43; border-radius: 4px; background: #1f2327; }
.sim legend { padding: 0 6px; font-weight: 600; }
.sim label { display: flex; align-items: center; gap: 10px; min-height: 40px; cursor: pointer; }
.sim input { width: 20px; height: 20px; accent-color: #8ab4d8; }
.sim .start { min-height: 48px; border: 1px solid #66707a; border-radius: 4px; background: #2a2f35; color: inherit; font: inherit; font-weight: 600; cursor: pointer; }
.sim .start:hover:not(:disabled) { background: #363c43; } .sim .start:disabled { opacity: .45; }
.sim :is(button, input):focus-visible { outline: 3px solid #8ab4d8; outline-offset: 2px; }
</style>
