// Turns a list of signals into Node-RED read nodes for one PLC. There is no write node in any driver.
// A signal is { key, address, type }. The chain ends in code that defines `tags`: { <key>: value }.
import { flowId as id, POLL_S } from './flow.mjs'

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
  for (const item of [...items].sort((a, b) => a.area < b.area ? -1 : a.area > b.area ? 1 : a.at - b.at)) {
    const size = TYPES[item.type] || 1
    const last = result.at(-1)
    const count = last && Math.max(last.count, item.at + size - last.at)
    if (last && last.area === item.area && item.at <= last.at + last.count && count <= (item.type === 'BOOL' ? MAX_BITS : MAX_WORDS)) last.count = count
    else result.push({ area: item.area, at: item.at, count: size })
    item.block = result.length - 1
    item.offset = item.at - result.at(-1).at
  }
  if (result.length > MAX_READS) throw new Error(`These signals need ${result.length} separate reads every ${POLL_S} s; the limit is ${MAX_READS}. Move them to neighbouring addresses in the PLC, or show fewer`)
  return result
}

// Copies rather than moves: modbus-getter ignores a message without a payload.
const keep = i => ({ type: 'change', name: `Keep as msg.r${i}`, rules: [{ t: 'set', p: `r${i}`, pt: 'msg', to: 'payload', tot: 'msg' }] })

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

function chained (reads, items) {
  const chain = reads.flatMap((node, i) => i < reads.length - 1 ? [node, keep(i)] : [node])
  const raw = reads.map((_, i) => i < reads.length - 1 ? `msg.r${i}` : 'msg.payload')
  return {
    chain,
    map: `// [signal, read, position, data type]\nconst plan = ${JSON.stringify(items.map(i => [i.key, i.block, i.offset, i.type]))}\nconst raw = [${raw.join(', ')}].map(data => [data].flat()) // MC Read returns one value without an array\n${DECODE}\nconst tags = Object.fromEntries(plan.map(([key, read, i, type]) => [key, decode(raw[read], i, type)]))`
  }
}

const READERS = {
  siemens (plc, items) {
    return {
      config: [{ id: id('s7'), type: 's7 endpoint', name: plc.name, transport: 'iso-on-tcp', address: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, rack: '0', slot: '1', localtsaphi: '01', localtsaplo: '00', remotetsaphi: '01', remotetsaplo: '00', connmode: 'rack-slot', adapter: '', busaddr: '2', cycletime: String(POLL_S * 1000), timeout: '2000', verbose: 'default', vartable: items.map(i => ({ addr: i.parsed, name: i.key })) }],
      polled: true, // this node polls by itself
      chain: [{ type: 's7 in', name: 'Read variables', endpoint: id('s7'), mode: 'all', variable: '', diff: false }],
      map: 'const tags = msg.payload'
    }
  },
  omron (plc, items) {
    const reads = []
    for (const item of items) {
      const addresses = [item.parsed].flat()
      if (!reads.length || reads.at(-1).length + addresses.length > 80) reads.push([])
      Object.assign(item, { block: reads.length - 1, offset: reads.at(-1).length })
      reads.at(-1).push(...addresses)
    }
    return {
      config: [{ id: id('fins'), type: 'FINS Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, MODE: 'CS', MODEType: 'CS', protocol: '', protocolType: 'udp', ICF: '', DNA: '', DA1: '', DA2: '', SNA: '', SA1: '', SA2: '', autoConnect: true }],
      ...chained(reads.map(list => ({ type: 'FINS Read Multiple', name: `Read ${list.length} addresses`, connection: id('fins'), addressType: 'str', address: list.join(','), msgPropertyType: 'msg', msgProperty: 'payload', outputFormatType: 'signed', outputFormat: '' })), items)
    }
  },
  mitsubishi (plc, items) {
    const text = (area, n) => area + n.toString(area === 'X' || area === 'Y' ? 8 : 10)
    return {
      config: [{ id: id('mc'), type: 'MC Protocol Connection', name: plc.name, host: `\${${plc.hostEnv}}`, port: `\${${plc.portEnv}}`, protocol: 'TCP', frame: '1E', plcType: 'A', ascii: false, PLCStation: '0', PCStation: '255', PLCModuleNo: '', network: '', octalInputOutput: true, timeout: 1000 }],
      ...chained(blocks(items).map(b => ({ type: 'MC Read', name: `Read ${text(b.area, b.at)}-${text(b.area, b.at + b.count - 1)}`, topic: '', connection: id('mc'), address: `${text(b.area, b.at)},${b.count}`, addressType: 'str', outputFormat: '1', errorHandling: 'throw', outputs: 1 })), items),
      reconnect: true // node-red-contrib-mcprotocol 1.2.1 never reconnects by itself after a dropped connection
    }
  },
  delta (plc, items) {
    return {
      config: [{ id: id('modbus'), type: 'modbus-client', name: plc.name, clienttype: 'tcp', bufferCommands: true, stateLogEnabled: false, queueLogEnabled: false, failureLogEnabled: true, tcpHost: `\${${plc.hostEnv}}`, tcpPort: `\${${plc.portEnv}}`, tcpType: 'DEFAULT', serialPort: '/dev/ttyUSB', serialType: 'RTU-BUFFERD', serialBaudrate: '9600', serialDatabits: '8', serialStopbits: '1', serialParity: 'none', serialConnectionDelay: '100', serialAsciiResponseStartDelimiter: '0x3A', unit_id: '1', commandDelay: '1', clientTimeout: '1000', reconnectOnTimeout: true, reconnectTimeout: '2000', parallelUnitIdsAllowed: true, showErrors: false, showWarnings: true, showLogs: true }],
      ...chained(blocks(items).map(b => ({ type: 'modbus-getter', name: `Read ${b.count} x ${b.area} from 0x${b.at.toString(16).padStart(4, '0')}`, showStatusActivities: false, showErrors: true, showWarnings: true, logIOActivities: false, unitid: '', dataType: b.area, adr: String(b.at), quantity: String(b.count), server: id('modbus'), useIOFile: false, ioFile: '', useIOForPayload: false, emptyMsgOnFail: false, keepMsgProperties: true, delayOnStart: false, enableDeformedMessages: false, startDelayTime: '', outputs: 2 })), items)
    }
  }
}

function opcua (plc, items, partial) {
  return {
    config: [],
    polled: true,
    chain: [{ type: 'opcua read', name: 'Read variables', server: plc.id, interval: POLL_S, partial, items: items.map(i => ({ tag: i.key, nodeId: i.parsed })), outputs: 2 }],
    problems: { from: 0, output: 1 },
    map: 'const tags = msg.payload'
  }
}

/** Nodes that read `signals` from one PLC. With `partial`, an OPC UA variable the PLC hides does not stop the others. */
export function reader (plc, signals, { partial = false } = {}) {
  const items = signals.map(s => { const parsed = parseAddress(plc, s.address, s.type); return { ...s, parsed, ...(parsed.area && parsed) } })
  return plc.nodePrefix ? opcua(plc, items, partial) : READERS[plc.id](plc, items)
}
