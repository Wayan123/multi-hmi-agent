// MC protocol 1E, binary: batch read of bit devices in bit units (00) and word units (01).
import { tcpServer } from './tcp.mjs'

const DEVICES = { 0x5820: ['X', 8], 0x5920: ['Y', 8], 0x4d20: ['M', 10], 0x5453: ['T', 10], 0x4420: ['D', 10] }

export const serveMc1e = (plc, port) => tcpServer(plc, port,
  b => b.length >= 12 && 12,
  frame => {
    const device = DEVICES[frame.readUInt16LE(8)]
    if (frame[0] > 1 || !device) return Buffer.from([frame[0] | 0x80, 0x50])
    const points = frame[10] || 256
    if (plc.has && !Array.from({ length: frame[0] && device[0] !== 'D' ? points * 16 : points }, (_, i) => device[0] + (frame.readUInt32LE(4) + i).toString(device[1])).every(plc.has)) return Buffer.from([frame[0] | 0x80, 0x56]) // a word of bits has 16 addresses
    const on = i => plc.at(device[0] + (frame.readUInt32LE(4) + i).toString(device[1]))
    const data = Buffer.alloc(frame[0] ? points * 2 : Math.ceil(points / 2))
    if (device[0] === 'D') for (let i = 0; i < points; i++) data.writeUInt16LE(plc.word(`D${frame.readUInt32LE(4) + i}`), i * 2)
    else if (frame[0]) for (let i = 0; i < points * 16; i++) data[i >> 3] |= on(i) << (i % 8)
    else for (let i = 0; i < points; i++) data[i >> 1] |= on(i) << (i % 2 ? 0 : 4)
    return Buffer.concat([Buffer.from([frame[0] | 0x80, 0x00]), data])
  })
