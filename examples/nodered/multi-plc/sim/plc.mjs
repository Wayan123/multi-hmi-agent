// Scan model of the five-rung "start/stop, interlock and horn" example.
// It stands in for a PLC so the HMI can be tried and tested without hardware.
// It is not a vendor simulator.
export const PRESET_MS = 3000

export class Plc {
  constructor (config) {
    this.id = config.id
    this.tags = config.tags
    this.omron = config.id === 'omron' // its ladder clears Armed while running
    this.online = true
    this.elapsed = 0
    this.bits = { start: false, stopOk: true, estopOk: true, guardOk: true, armed: false, run: false, horn: false, motor: false }
  }

  scan (ms) {
    const b = this.bits
    const ok = b.stopOk && b.guardOk && (b.estopOk || !('estopOk' in this.tags))
    if (this.omron) {
      b.run = ((b.start && b.armed) || b.run) && ok
      b.armed = (!b.start || b.armed) && ok && !b.run
    } else {
      b.armed = (b.armed || !b.start) && ok
      b.run = (b.run || (b.start && b.armed)) && ok
    }
    this.elapsed = b.run ? Math.min(this.elapsed + ms, PRESET_MS) : 0
    const done = b.run && this.elapsed >= PRESET_MS
    b.horn = b.run && !done
    b.motor = done
  }

  /** Value of the bit at a PLC address; unmapped addresses read as 0. */
  at (address) {
    const tag = Object.keys(this.tags).find(k => this.tags[k] === address)
    return tag ? this.bits[tag] : false
  }
}
