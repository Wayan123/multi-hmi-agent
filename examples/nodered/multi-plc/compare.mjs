// Compares the values of the running signal page with the ones you see in your PLC software. It only reads the HMI.
//   npm run compare -- [--plc omron] [--find Level] [--receipt new-file.json]
// You type what the online monitor shows, and only then see the value of the HMI. With an HMI login, set
// HMI_USER and CHECK_PASSWORD.
import { writeFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const WIDTH = { INT: 16, UINT: 16, WORD: 16, DINT: 32, UDINT: 32, DWORD: 32, REAL: 32 }
const SIGNED = { INT: 'UINT', UINT: 'INT', WORD: 'INT', DINT: 'UDINT', UDINT: 'DINT', DWORD: 'DINT' }

/** What a person typed, as { value, tolerance }. Hex and constants may be written as in the PLC software: 16#FF, 0xFF, #FF, HFF, &10, K10. */
export function parseEntry (text, type) {
  if (type === 'BOOL') {
    if (/^(1|on|true)$/i.test(text)) return { value: true }
    if (/^(0|off|false)$/i.test(text)) return { value: false }
    throw new Error('Type 1 or 0, on or off')
  }
  const hex = /^(?:16#|0x|#|H)([\da-f]{1,8})$/i.exec(text)
  if (hex && type !== 'REAL') {
    const value = parseInt(hex[1], 16)
    const full = 2 ** WIDTH[type]
    if (value >= full) throw new Error(`${text} does not fit the type ${type}`)
    return { value: /^D?INT$/.test(type) && value >= full / 2 ? value - full : value, tolerance: 0 }
  }
  const number = /^[&K]?([+-]?\d+(?:\.(\d*))?(?:e([+-]?\d+))?)$/i.exec(text)
  if (!number || (type !== 'REAL' && !Number.isInteger(+number[1]))) throw new Error(type === 'REAL' ? 'Type a number such as 12.5' : 'Type the whole number that the PLC software shows, before scaling, or hex such as 16#00FF')
  // The PLC software rounds a REAL, so the last typed digit may be off by one half.
  return { value: +number[1], tolerance: type === 'REAL' ? Math.max(0.51 * 10 ** ((+number[3] || 0) - (number[2]?.length || 0)), Math.abs(+number[1]) * 1e-6) : 0 }
}

function bits (value, type) {
  const buffer = Buffer.alloc(4)
  if (type === 'REAL') buffer.writeFloatBE(value)
  else buffer.writeUInt32BE(value >>> 0)
  return buffer.readUInt32BE() & (WIDTH[type] === 16 ? 0xffff : 0xffffffff)
}

/** The usual reason for a difference, or an empty text. `read` is the value of the HMI. */
function hint ({ value, tolerance }, read, { type, scale }) {
  if (type === 'BOOL') return 'Check the address, and whether both show the same bit and not an inverted contact.'
  if (scale && Math.abs(value - (read * scale.factor + scale.offset)) <= 0.51 * 10 ** -scale.decimals) return 'That is the value after scaling. Compare the raw value.'
  const [typed, seen] = [bits(value, type), bits(read, type)]
  if (typed === seen && SIGNED[type]) return `Same bits, other sign. Use the data type ${SIGNED[type]} in the list if the PLC software is right.`
  if (WIDTH[type] === 32) {
    const swapped = Buffer.alloc(4)
    swapped.writeUInt32BE(((seen << 16) | (seen >>> 16)) >>> 0)
    if (type === 'REAL' ? Math.abs(swapped.readFloatBE() - value) <= tolerance : swapped.readUInt32BE() === typed >>> 0) return 'The two words are in the other order. Do not use this value until the word order is solved.'
    if (type !== 'REAL' && [seen & 0xffff, seen >>> 16].includes(typed)) return 'This is one half of the 32-bit value. Check whether the PLC program uses a 16-bit type here.'
  } else if ((((seen << 8) | (seen >>> 8)) & 0xffff) === typed) return 'The two bytes are in the other order. Check the address: it may be off by one byte.'
  return ''
}

/** Compares one entry with every value the HMI read while the person was typing. */
export function judge (entry, reads, signal) {
  const last = reads.at(-1)
  const { value, tolerance } = entry
  if (signal.type === 'BOOL') {
    if (reads.some(r => r !== last)) return { result: 'unclear', text: 'It changed while you were typing. Compare it again when it is steady.' }
    if (value !== last) return { result: 'different', text: hint(entry, last, signal) }
  } else if (value < Math.min(...reads) - tolerance || value > Math.max(...reads) + tolerance) {
    const why = hint(entry, last, signal)
    if (!why && reads.some(r => r !== last)) return { result: 'unclear', text: 'The value is moving. Compare it again when it is steady.' }
    return { result: 'different', text: why || 'Check the address and the data type in the list and in the PLC program.' }
  }
  return value ? { result: 'match', text: '' } : { result: 'zero', text: 'An unused or wrong address often reads 0 too. Compare it again when it has another value.' }
}

const show = value => typeof value === 'boolean' ? (value ? 'On' : 'Off') : String(Number.isInteger(value) ? value : +value.toPrecision(7))

async function main () {
  const { values: options } = parseArgs({ options: { plc: { type: 'string' }, find: { type: 'string', default: '' }, receipt: { type: 'string' } } })
  const { HMI_BIND: bind = '127.0.0.1', HMI_PORT: port = '1880', HMI_USER: user, CHECK_PASSWORD: password } = process.env
  const url = `http://${['0.0.0.0', '::'].includes(bind) ? '127.0.0.1' : bind}:${port}/api/signals`
  const headers = user && password ? { authorization: `Basic ${Buffer.from(`${user}:${password}`).toString('base64')}` } : {}
  const get = async () => {
    let response
    try { response = await fetch(url, { headers, signal: AbortSignal.timeout(4000) }) } catch { throw new Error(`The HMI does not answer at ${url}. Start it with npm start`) }
    if (response.status === 401) throw new Error('The HMI needs a login. Set HMI_USER and CHECK_PASSWORD')
    if (response.status === 404) throw new Error('These flows have no signal page. Build them with signals.mjs')
    if (!response.ok) throw new Error(`The HMI is not ready yet (${response.status})`)
    return (await response.json()).plcs
  }

  const plcs = (await get()).filter(p => !options.plc || p.id === options.plc)
  if (!plcs.length) throw new Error(`The HMI has no PLC ${options.plc}`)
  const wanted = options.find.toLowerCase()
  const list = plcs.flatMap(plc => plc.signals.filter(s => `${s.name} ${s.address} ${s.description}`.toLowerCase().includes(wanted)).map(signal => ({ plc, signal })))
  if (!list.length) throw new Error(`No signal matches ${options.find}`)
  if (options.receipt) writeFileSync(options.receipt, '', { flag: 'wx' }) // before anyone types: never replaces a file

  const results = []
  const add = ({ plc, signal: { name, address, type } }, rest) => { results.push({ plc: plc.id, name, address, type, ...rest }) }
  const now = async ({ plc, signal }) => {
    const state = (await get()).find(p => p.id === plc.id)
    const current = state?.signals.find(s => s.name === signal.name)
    if (!current) throw new Error('The HMI was restarted with another signal list')
    return state.live ? { read: current.raw ?? current.value, reason: current.refused || current.invalid || 'no usable value' } : { read: null, reason: state.reason }
  }

  const input = createInterface({ input: process.stdin, output: process.stdout, terminal: process.stdin.isTTY })
  input.on('SIGINT', () => input.close())
  const lines = input[Symbol.asyncIterator]()
  const ask = async question => { process.stdout.write(question); const { value, done } = await lines.next(); return done ? 'q' : value.trim() }
  console.log(`${list.length} signals. Type the raw value that the online monitor of the PLC software shows.\nEnter skips a signal, q ends. This tool reads the HMI only and never writes to the PLC.\n`)
  try {
    for (const item of list) {
      const { plc, signal } = item
      const first = await now(item)
      if (first.read === null) {
        console.log(`-- ${plc.name}, ${signal.name} (${signal.address}): not compared, ${first.reason}`)
        add(item, { result: 'unreadable', text: first.reason })
        continue
      }
      const reads = [first.read]
      let busy = false
      const timer = setInterval(async () => { // the value may move while the person types
        if (busy) return
        busy = true
        try { const { read } = await now(item); if (read !== null) reads.push(read) } catch {} finally { busy = false }
      }, 500)
      let text, entry
      try {
        while (!entry) {
          text = await ask(`${plc.name}, ${signal.name} (${signal.address}, ${signal.type}): `)
          if (!text || /^q$/i.test(text)) break
          try { entry = parseEntry(text, signal.type) } catch (error) { console.log(`   ${error.message}`) }
        }
      } finally { clearInterval(timer) }
      if (!entry) {
        if (text) break
        add(item, { result: 'skipped' })
        continue
      }
      const end = await now(item)
      if (end.read === null) { console.log(`   Not compared, ${end.reason}`); add(item, { result: 'unreadable', text: end.reason }); continue }
      const seen = [...reads, end.read]
      const { result, text: why } = judge(entry, seen, signal)
      const [low, high] = signal.type === 'BOOL' ? [end.read, end.read] : [Math.min(...seen), Math.max(...seen)]
      console.log(`   ${{ match: 'ok', zero: 'ok, but only 0', different: 'DIFFERENT', unclear: 'unclear' }[result]}. HMI: ${show(low)}${low === high ? '' : ' to ' + show(high)}${why ? '. ' + why : ''}`)
      add(item, { result, typed: entry.value, hmi: low === high ? low : [low, high], ...(why && { text: why }) })
    }
  } finally {
    input.close()
    const count = result => results.filter(r => r.result === result).length
    const counts = { match: count('match'), zero: count('zero'), different: count('different'), unclear: count('unclear'), unreadable: count('unreadable'), notCompared: list.length - results.length + count('skipped') }
    console.log(`\n${counts.match} match, ${counts.zero} match only at 0 or Off, ${counts.different} different, ${counts.unclear} unclear, ${counts.unreadable} not readable, ${counts.notCompared} not compared`)
    if (options.receipt) {
      writeFileSync(options.receipt, JSON.stringify({ created: new Date().toISOString(), note: 'Values were typed by a person from the PLC software and compared with the HMI.', plcs: plcs.map(({ id, name, protocol }) => ({ id, name, protocol })), counts, results }, null, 2) + '\n')
      console.log(`Written: ${options.receipt}`)
    }
    process.exitCode = counts.different || !(counts.match + counts.zero) ? 1 : 0
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main().catch(error => { console.error(error.message); process.exitCode = 1 })
