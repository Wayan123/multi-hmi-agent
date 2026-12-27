import net from 'node:net'

/** TCP server that cuts a frame with `size`, answers it with `reply` and goes silent while the PLC is offline. */
export function tcpServer (plc, port, size, reply) {
  const sockets = new Set()
  const server = net.createServer(socket => {
    if (!plc.online) return socket.destroy()
    sockets.add(socket)
    let buffer = Buffer.alloc(0)
    socket.on('error', () => {})
    socket.on('close', () => sockets.delete(socket))
    socket.on('data', data => {
      buffer = Buffer.concat([buffer, data])
      for (let n = size(buffer); n && buffer.length >= n; n = size(buffer)) {
        const answer = plc.online && reply(buffer.subarray(0, n), socket)
        buffer = buffer.subarray(n)
        if (answer) socket.write(answer)
      }
    })
  })
  return new Promise((resolve, reject) => {
    server.once('error', reject)
    server.listen(port, '127.0.0.1', () => resolve({
      drop: () => sockets.forEach(s => s.destroy()),
      close: () => { sockets.forEach(s => s.destroy()); server.close() }
    }))
  })
}
