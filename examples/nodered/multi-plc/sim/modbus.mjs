// Modbus TCP, read functions 1 and 2 only. Delta DVP device numbering:
// S 0x0000, X 0x0400, Y 0x0500, T 0x0600, M 0x0800 (X and Y are octal).
import { tcpServer } from './tcp.mjs'

const AREAS = [[0x0800, 'M', 10], [0x0600, 'T', 10], [0x0500, 'Y', 8], [0x0400, 'X', 8], [0x0000, 'S', 10]]
const device = n => { const [base, letter, radix] = AREAS.find(a => n >= a[0]); return letter + (n - base).toString(radix) }

export const serveModbus = (plc, port) => tcpServer(plc, port,
  b => b.length >= 6 && 6 + b.readUInt16BE(4),
  frame => {
    const fn = frame[7]
    const count = frame.readUInt16BE(10)
    let pdu
    if (fn !== 1 && fn !== 2) pdu = Buffer.from([fn | 0x80, 1])
    else if (count < 1 || count > 2000) pdu = Buffer.from([fn | 0x80, 3])
    else {
      const bytes = Buffer.alloc(Math.ceil(count / 8))
      for (let i = 0; i < count; i++) if (plc.at(device(frame.readUInt16BE(8) + i))) bytes[i >> 3] |= 1 << (i % 8)
      pdu = Buffer.concat([Buffer.from([fn, bytes.length]), bytes])
    }
    const head = Buffer.from(frame.subarray(0, 7))
    head.writeUInt16BE(pdu.length + 1, 4)
    return Buffer.concat([head, pdu])
  })
