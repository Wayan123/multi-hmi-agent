// S7comm over ISO-on-TCP: connect, set up communication and read variables in the I, Q, M and DB areas.
import { tcpServer } from './tcp.mjs'

const AREAS = { 0x81: 'I', 0x82: 'Q', 0x83: 'M', 0x84: 'DB' }
const wrap = s7 => Buffer.concat([Buffer.from([3, 0, 0, s7.length + 7, 2, 0xf0, 0x80]), s7])

function readItem (plc, item) {
  const [size, count, area, address] = [item[3], item.readUInt16BE(4), AREAS[item[8]] === 'DB' ? `DB${item.readUInt16BE(6)}.` : AREAS[item[8]], item.readUIntBE(9, 3)]
  if (!area || (plc.has && !Array.from({ length: size === 1 ? 1 : count }, (_, i) => `${area}${(address >> 3) + i}`).every(plc.has))) return Buffer.from([0x05, 0, 0, 0]) // address out of range
  if (size === 1) return Buffer.from([0xff, 0x03, 0, 1, +plc.at(`${area}${address >> 3}.${address & 7}`)])
  const bytes = Buffer.alloc(count)
  for (let i = 0; i < count * 8; i++) if (plc.at(`${area}${(address >> 3) + (i >> 3)}.${i & 7}`)) bytes[i >> 3] |= 1 << (i & 7)
  return Buffer.concat([Buffer.from([0xff, 0x04, (count * 8) >> 8, (count * 8) & 0xff]), bytes])
}

export const serveS7 = (plc, port) => tcpServer(plc, port,
  b => b.length >= 4 && b.readUInt16BE(2),
  frame => {
    if (frame[5] === 0xe0) { // connection request: confirm with the caller's reference and TSAPs
      const reply = Buffer.from(frame)
      reply[5] = 0xd0
      frame.copy(reply, 6, 8, 10)
      reply.writeUInt16BE(1, 8)
      return reply
    }
    const s7 = frame.subarray(7)
    const param = s7.subarray(10, 10 + s7.readUInt16BE(6))
    const answer = (params, data = Buffer.alloc(0), error = 0) => {
      const head = Buffer.from([0x32, 3, 0, 0, s7[4], s7[5], 0, params.length, data.length >> 8, data.length & 0xff, error, 0])
      return wrap(Buffer.concat([head, params, data]))
    }
    if (param[0] === 0xf0) return answer(Buffer.from([0xf0, 0, 0, 1, 0, 1, 0, 240]))
    if (param[0] !== 0x04) return answer(Buffer.from([param[0], 0]), undefined, 0x81) // writes and everything else are refused
    const parts = []
    for (let i = 0; i < param[1]; i++) {
      const data = readItem(plc, param.subarray(2 + i * 12, 14 + i * 12))
      parts.push(data)
      if (data.length % 2 && i < param[1] - 1) parts.push(Buffer.alloc(1))
    }
    return answer(Buffer.from([4, param[1]]), Buffer.concat(parts))
  })
