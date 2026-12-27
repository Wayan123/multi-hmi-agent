// Turns a list of signals into Node-RED read nodes for one PLC. There is no write node in any driver.
// A signal is { key, address, type }.
import { flowId as id, POLL_S, read } from './flow.mjs'

/** Supported data types and the 16-bit words each one takes. */
export const TYPES = { BOOL: 0, INT: 1, UINT: 1, WORD: 1, DINT: 2, UDINT: 2, DWORD: 2, REAL: 2 }
const MAX_READS = 16 // read one after another every poll, so more would make the values old
const MAX_BITS = 128
const MAX_WORDS = 60

const fail = reason => { throw new Error(reason) }
const word = type => TYPES[type] || fail('a word address needs a number type, not BOOL')
const bit = type => type === 'BOOL' || fail(`a bit address needs the type BOOL, not ${type}`)

const S7_WORD = { INT: 'I', UINT: 'W', WORD: 'W', DINT: 'DI', UDINT: 'D', DWORD: 'D', REAL: 'R' }
const S7_DB = { INT: 'INT', UINT: 'WORD', WORD: 'WORD', DINT: 'DINT', UDINT: 'DWORD', DWORD: 'DWORD', REAL: 'REAL' }

function s7Address (text, type) {
  let m = /^%?([IEQAM])(\d+)\.([0-7])$/.exec(text)
  const area = letter => ({ E: 'I', A: 'Q' })[letter] || letter
  if (m) return bit(type) && `${area(m[1])}${m[2]}.${m[3]}`
  m = /^%?([IEQAM])([WD])(\d+)$/.exec(text)
  if (m) return (word(type) === 1) === (m[2] === 'W') ? `${area(m[1])}${S7_WORD[type]}${m[3]}` : fail(`${text} and ${type} have different sizes`)
  m = /^%?DB(\d+)\.DB(?:X(\d+)\.([0-7])|([WD])(\d+))$/.exec(text)
  if (m && m[2]) return bit(type) && `DB${m[1]},X${m[2]}.${m[3]}`
  if (m) return (word(type) === 1) === (m[4] === 'W') ? `DB${m[1]},${S7_DB[type]}${m[5]}` : fail(`${text} and ${type} have different sizes`)
  return fail('S7comm needs an absolute address such as I0.0, MW10 or DB1.DBW2. It cannot read symbols or optimized data blocks')
}

function finsAddress (text, type) {
  let m = /^(CIO|W|H|A|D)?(\d+)\.(\d{1,2})$/.exec(text)
  if (m) return bit(type) && (+m[3] < 16 ? `${m[1] || 'CIO'}${+m[2]}.${m[3].padStart(2, '0')}` : fail('bit numbers go from 00 to 15'))
  m = /^(CIO|W|H|A|D)?(\d+)$/.exec(text)
  if (m) return word(type) && Array.from({ length: TYPES[type] }, (_, i) => `${m[1] || 'CIO'}${+m[2] + i}`)
  return fail('use a CIO, W, H, A or D address, for example 0.00, W0.01 or D100')
}

function melsecAddress (text, type) {
  const m = /^([XYMD])([0-9]+)$/.exec(text)
  if (!m) return fail('use an X, Y, M or D address. Timers and counters are not read')
  if (m[1] === 'D') return word(type) && { area: 'D', at: +m[2] }
  if (m[1] !== 'M' && /[89]/.test(m[2])) return fail('X and Y numbers are octal and have no 8 or 9')
  return bit(type) && { area: m[1], at: parseInt(m[2], m[1] === 'M' ? 10 : 8) }
}

// Modbus addresses of a Delta DVP: [device, first number, last number, Modbus address of the first, node data type]
const DVP = [['X', 0, 255, 0x0400, 'Input'], ['Y', 0, 255, 0x0500, 'Coil'], ['T', 0, 255, 0x0600, 'Coil'], ['C', 0, 255, 0x0e00, 'Coil'], ['M', 0, 1535, 0x0800, 'Coil'], ['M', 1536, 4095, 0xb000, 'Coil'], ['D', 0, 4095, 0x1000, 'HoldingRegister'], ['D', 4096, 9999, 0x9000, 'HoldingRegister']]

function dvpAddress (text, type) {
  const m = /^([XYTCMD])([0-9]+)$/.exec(text)
  if (!m) return fail('use an X, Y, M, T, C or D address')
  const octal = m[1] === 'X' || m[1] === 'Y'
  if (octal && /[89]/.test(m[2])) return fail('X and Y numbers are octal and have no 8 or 9')
  const n = parseInt(m[2], octal ? 8 : 10)
  const range = DVP.find(([device, from, to]) => device === m[1] && n >= from && n <= to) || fail('this number is outside the DVP range')
  if (m[1] === 'D') word(type)
  else bit(type)
  return { area: range[4], at: range[3] + n - range[1] }
}

function opcuaName (plc, text) {
  if (!/^[A-Za-z_][\w.[\],]*$/.test(text)) return fail('use the variable name as the PLC program declares it')
  const program = /[^.;=]+\.$/.exec(plc.nodePrefix)
  return plc.nodePrefix + (program && text.startsWith(program[0]) ? text.slice(program[0].length) : text)
}

const PARSERS = {
  siemens: (_, a, t) => s7Address(a, t),
  omron: (_, a, t) => finsAddress(a, t),
  mitsubishi: (_, a, t) => melsecAddress(a, t),
  delta: (_, a, t) => dvpAddress(a, t),
  codesys: opcuaName,
  sysmac: opcuaName,
  twincat: opcuaName
}

/** Address in the form the PLC node needs. Throws an Error with the reason when this PLC cannot read it. */
export function parseAddress (plc, address, type) {
  if (!Object.hasOwn(TYPES, type)) fail(`the data type ${type || '(empty)'} is not supported. Use ${Object.keys(TYPES).join(', ')}`)
  return PARSERS[plc.id](plc, address.toUpperCase().startsWith('%') || !plc.nodePrefix ? address.toUpperCase() : address, type)
}

/** Join neighbouring addresses into one read. Gaps are never read: an address in between may not exist. */
function blocks (items) {
  const result = []
  let end
  for (const { key, type, parsed: { area, at } } of [...items].sort((a, b) => a.parsed.area < b.parsed.area ? -1 : a.parsed.area > b.parsed.area ? 1 : a.parsed.at - b.parsed.at)) {
    const item = { key, type, area, at, size: TYPES[type] || 1 }
    const first = result.at(-1)?.[0]
    const last = Math.max(end, at + item.size)
    if (first && first.area === area && at <= end && last - first.at <= (type === 'BOOL' ? MAX_BITS : MAX_WORDS)) {
      result.at(-1).push(item)
      end = last
    } else {
      result.push([item])
      end = at + item.size
    }
  }
  if (result.length > MAX_READS) throw new Error(`These signals need ${result.length} separate reads every ${POLL_S} s; the limit is ${MAX_READS}. Move them to neighbouring addresses in the PLC, or show fewer`)
  return result
}

// 32-bit values have the low word first in all of these PLCs.
const DECODE = `const decode = (data, i, type) => {
  if (type === 'BOOL') return data?.[i]
  const words = ['DINT', 'UDINT', 'DWORD', 'REAL'].includes(type) ? 2 : 1
  const bytes = Buffer.alloc(4)
  for (let n = 0; n < words; n++) {
    if (!Number.isInteger(data?.[i + n])) return undefined
    bytes.writeUInt16LE(data[i + n] & 0xffff, n * 2)
  }
  return { INT: () => bytes.readInt16LE(), DINT: () => bytes.readInt32LE(), REAL: () => bytes.readFloatLE() }[type]?.() ?? bytes.readUInt32LE()
}`
const BLOCK = `const first = group => Math.min(...group.map(i => i.at))
const count = group => Math.max(...group.map(i => i.at + i.size)) - first(group)
const values = (group, data) => Object.fromEntries(group.map(i => [i.key, decode([data].flat(), i.at - first(group), i.type)]))`

// Each reader returns:
//   config  connection nodes
//   node    the node that reads; it gets its address from the message
//   groups  the first requests, see src/poll.js
//   code    request(group): message for the node. values(group, payload): { <key>: value }.
//           refusal(text): why the PLC refused an address, or a falsy value when the error has another cause
const READERS = {
  siemens (plc, items) {
    return {
      // Cycle time 0: the endpoint does not read by itself.
      config: [{ id: id('s7'), type: 's7 endpoint', name: plc.name, transport: 'iso-on-tcp', address: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, rack: '0', slot: '1', localtsaphi: '01', localtsaplo: '00', remotetsaphi: '01', remotetsaplo: '00', connmode: 'rack-slot', adapter: '', busaddr: '2', cycletime: '0', timeout: '2000', verbose: 'default', vartable: items.map(i => ({ addr: i.parsed, name: i.key })) }],
      node: { type: 's7 read', name: 'Read variables', endpoint: id('s7') },
      groups: [items.map(i => ({ key: i.key }))],
      code: `const request = group => ({ names: group.map(i => i.key) })
const values = (group, data) => data
const refusal = text => /^Error returned from request of .*"(Accessing the object not allowed|Invalid address|Data type not supported|Data type inconsistent|Object does not exist)"$/.exec(text)?.[1]`
    }
  },
  omron (plc, items) {
    const groups = []
    let size = 0
    for (const { key, type, parsed } of items) {
      const addresses = [parsed].flat()
      size += addresses.length
      if (!groups.length || size > 80) { groups.push([]); size = addresses.length }
      groups.at(-1).push({ key, type, addresses })
    }
    return {
      config: [{ id: id('fins'), type: 'FINS Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, MODE: 'CS', MODEType: 'CS', protocol: '', protocolType: 'udp', ICF: '', DNA: '', DA1: '', DA2: '', SNA: '', SA1: '', SA2: '', autoConnect: true }],
      node: { type: 'FINS Read Multiple', name: 'Read addresses', connection: id('fins'), addressType: 'msg', address: 'address', msgPropertyType: 'msg', msgProperty: 'payload', outputFormatType: 'signed', outputFormat: '' },
      groups,
      code: `${DECODE}
const request = group => ({ address: group.flatMap(i => i.addresses).join(',') })
const values = (group, data) => {
  let at = 0
  return Object.fromEntries(group.map(i => [i.key, decode(data, (at += i.addresses.length) - i.addresses.length, i.type)]))
}
const refusal = text => {
  const [, code, reason] = /endCode: (11..), endCodeDescription:(?:Parameter Error: )?(.*?)[.]?$/.exec(text) || []
  return code && \`\${reason} (FINS end code \${code})\`
}`
    }
  },
  mitsubishi (plc, items) {
    return {
      config: [{ id: id('mc'), type: 'MC Protocol Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, protocol: 'TCP', frame: '1E', plcType: 'A', ascii: false, PLCStation: '0', PCStation: '255', PLCModuleNo: '', network: '', octalInputOutput: true, timeout: 1000 }],
      node: { type: 'MC Read', name: 'Read a block', topic: '', connection: id('mc'), address: 'address', addressType: 'msg', outputFormat: '1', errorHandling: 'throw', outputs: 1 },
      groups: blocks(items),
      reconnect: true, // node-red-contrib-mcprotocol 1.2.1 never reconnects by itself after a dropped connection
      // settings.cjs makes the node report the end code.
      code: `${DECODE}
${BLOCK}
const request = group => ({ address: \`\${group[0].area}\${first(group).toString('XY'.includes(group[0].area) ? 8 : 10)},\${count(group)}\` })
const refusal = text => /^MC end code 5[678]H$/.test(text) && \`Device or address not accepted (\${text})\``
    }
  },
  delta (plc, items) {
    return {
      config: [{ id: id('modbus'), type: 'modbus-client', name: plc.name, clienttype: 'tcp', bufferCommands: true, stateLogEnabled: false, queueLogEnabled: false, failureLogEnabled: true, tcpHost: `\${${plc.hostEnv}}`, tcpPort: `\${${plc.portEnv}}`, tcpType: 'DEFAULT', serialPort: '/dev/ttyUSB', serialType: 'RTU-BUFFERD', serialBaudrate: '9600', serialDatabits: '8', serialStopbits: '1', serialParity: 'none', serialConnectionDelay: '100', serialAsciiResponseStartDelimiter: '0x3A', unit_id: '1', commandDelay: '1', clientTimeout: '1000', reconnectOnTimeout: true, reconnectTimeout: '2000', parallelUnitIdsAllowed: true, showErrors: false, showWarnings: true, showLogs: true }],
      node: { type: 'modbus-flex-getter', name: 'Read a block', showStatusActivities: false, showErrors: true, showWarnings: true, logIOActivities: false, server: id('modbus'), useIOFile: false, ioFile: '', useIOForPayload: false, emptyMsgOnFail: false, keepMsgProperties: true, delayOnStart: false, enableDeformedMessages: false, startDelayTime: '', outputs: 2 },
      groups: blocks(items),
      code: `${DECODE}
${BLOCK}
const FUNCTIONS = { Coil: 1, Input: 2, HoldingRegister: 3 }
const request = group => ({ payload: { unitid: 1, fc: FUNCTIONS[group[0].area], address: first(group), quantity: count(group) } })
const refusal = text => {
  const [, code, reason] = /^Modbus exception ([23]): ([^(]*)/.exec(text) || []
  return code && \`\${reason.trim()} (Modbus exception \${code})\`
}`
    }
  }
}

/** Code of the "Poll" function node. Output 1 asks the read node, output 2 sends a complete sample. */
const pollCode = (plc, { groups, code, reconnect }) => `${read('src/poll.js').replace(/\nif \(typeof module[^\n]*\n/, '\n')}
// ---- ${plc.protocol} ----
const groups = [
${groups.map(g => `  ${JSON.stringify(g)}`).join(',\n')}
]
${code}

// ---- Node-RED glue ----
let state = context.get('poll')
if (!state) context.set('poll', state = newPoll(groups))
const now = Date.now()
let step
if (msg.topic === 'tick') step = tick(state, now)
else if (msg.poll !== state.number || !state.sentAt) return // a late answer
else if (!msg.error) step = answer(state, values(state.queue[0], msg.payload), now)
else {
  const text = msg.error.message.replace(/^Error: /, '')
  const reason = refusal(text)
  if (reason) step = refuse(state, reason, now)
  else {
    lose(state)
${reconnect ? "    if (text.startsWith('Not connected')) return [{ connect: true }, null]\n" : ''}    if (text && text !== context.get('reported')) node.warn(\`${plc.name}: \${text}\`) // once per cause, however long the PLC stays off
    context.set('reported', text)
    return
  }
}
if (step.group) return [{ ...request(step.group), poll: state.number }, null]
if (!step.sample) return
state.sentAt = 0
context.set('reported', '')
return [null, { topic: 'sample', line: '${plc.id}', tags: step.sample.values, refused: step.sample.refused }]`

/** How to read `signals` from one PLC. With `partial`, an OPC UA variable the PLC hides does not stop the others. */
export function reader (plc, signals, { partial = false } = {}) {
  const items = signals.map(s => ({ ...s, parsed: parseAddress(plc, s.address, s.type) }))
  if (plc.nodePrefix) return { config: [], opcua: { type: 'opcua read', name: 'Read variables', server: plc.id, interval: POLL_S, partial, items: items.map(i => ({ tag: i.key, nodeId: i.parsed })), outputs: 2 }, reads: 1 }
  const driver = READERS[plc.id](plc, items)
  return { ...driver, poll: pollCode(plc, driver), reads: driver.groups.length }
}
