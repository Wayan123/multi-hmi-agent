// Omron FINS/UDP: multiple memory area read (01 04) of bits and words.
import dgram from 'node:dgram'

const AREAS = { 0x30: 'CIO', 0x31: 'W', 0x32: 'H', 0x33: 'A', 0x02: 'D' }
const WORDS = { 0xb0: 'CIO', 0xb1: 'W', 0xb2: 'H', 0xb3: 'A', 0x82: 'D' }

export function serveFins (plc, port) {
  const socket = dgram.createSocket('udp4')
  socket.on('message', (msg, peer) => {
    if (!plc.online || msg.length < 12) return
    const head = Buffer.from([0xc0, 0, 2, msg[6], msg[7], msg[8], msg[3], msg[4], msg[5], msg[9], msg[10], msg[11]])
    const items = []
    let end = [0, 0]
    if (msg.readUInt16BE(10) !== 0x0104) end = [0x04, 0x01] // undefined command
    else {
      for (let i = 12; i + 4 <= msg.length; i += 4) {
        if (plc.has && !plc.has((WORDS[msg[i]] || AREAS[msg[i]]) + msg.readUInt16BE(i + 1))) { end = [0x11, 0x03]; break } // address range error
        if (WORDS[msg[i]] && plc.word) {
          const value = plc.word(WORDS[msg[i]] + msg.readUInt16BE(i + 1))
          items.push(msg[i], value >> 8, value & 0xff)
          continue
        }
        const area = AREAS[msg[i]]
        if (!area) { end = [0x11, 0x01]; break } // area classification missing
        items.push(msg[i], +plc.at(`${area}${msg.readUInt16BE(i + 1)}.${String(msg[i + 3]).padStart(2, '0')}`))
      }
    }
    socket.send(Buffer.concat([head, Buffer.from(end), Buffer.from(end[0] ? [] : items)]), peer.port, peer.address)
  })
  return new Promise((resolve, reject) => {
    socket.once('error', reject)
    socket.bind(port, '127.0.0.1', () => resolve({ close: () => socket.close() }))
  })
}
