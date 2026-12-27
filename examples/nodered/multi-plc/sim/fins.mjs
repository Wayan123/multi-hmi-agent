// Omron FINS/UDP: multiple memory area read (01 04) of bits only.
import dgram from 'node:dgram'

const AREAS = { 0x30: 'CIO', 0x31: 'W' }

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
        const area = AREAS[msg[i]]
        if (!area) { end = [0x11, 0x01]; break } // area classification missing
        items.push(msg[i], +plc.at(`${area}${msg.readUInt16BE(i + 1)}.${String(msg[i + 3]).padStart(2, '0')}`))
      }
    }
    socket.send(Buffer.concat([head, Buffer.from(end), Buffer.from(end[0] ? [] : items)]), peer.port, peer.address)
  })
  return new Promise((resolve, reject) => {
    socket.once('error', reject)
    socket.bind(port, '127.0.0.1', () => resolve({ drop () {}, close: () => socket.close() }))
  })
}
