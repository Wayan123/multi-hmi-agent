// Node-RED node "opcua read": polls OPC UA variables. It can only read.
const path = require('node:path')
const { setErrorLogger, setWarningLogger } = require('node-opcua')
const { openReader, Problem } = require('./opcua-session.js')

// The library prints every failed attempt. This node reports each cause once instead.
setErrorLogger(() => {})
setWarningLogger(() => {})

const RETRY_MS = 5000
const PROBLEM_RETRY_MS = 15000 // someone must act first; do not hammer the login of the PLC

module.exports = function (RED) {
  function OpcuaRead (config) {
    RED.nodes.createNode(this, config)
    const node = this
    // Never copy the password into a node property or the flow: Node-RED can show and export those.
    const server = (RED.settings.opcuaServers || {})[config.server]
    if (!server) return node.error(`settings.cjs has no OPC UA server "${config.server}"`)
    const items = config.items
    let stopped = false
    let wake = () => {}
    const sleep = ms => stopped ? undefined : new Promise(resolve => { const timer = setTimeout(resolve, ms); wake = () => { clearTimeout(timer); resolve() } })

    let reported = ''
    function report (error) {
      const problem = error instanceof Problem ? { reason: error.message, action: error.action } : null
      if (problem) node.send([null, { payload: problem }])
      node.status({ fill: 'red', shape: 'ring', text: error.message.slice(0, 60) })
      const text = problem ? `${problem.reason}. ${problem.action}` : error.message
      if (text !== reported) node.warn(text) // once per cause, however long the PLC stays off
      reported = text
    }

    const running = (async () => {
      while (!stopped) {
        let session
        let retry = RETRY_MS
        try {
          session = await openReader({
            ...server,
            pkiFolder: path.join(RED.settings.userDir, 'opcua-client-pki', config.server) // one certificate per PLC
          })
          node.status({ fill: 'green', shape: 'dot', text: server.user ? `encrypted, ${server.user}` : 'anonymous, not encrypted' })
          if (reported) node.log('Connected')
          reported = ''
          while (!stopped) {
            const values = await session.read(items.map(item => item.nodeId), config.partial)
            const refused = Object.fromEntries(items.filter((_, i) => values[i] === undefined).map(item => [item.tag, 'Not published, no read right, or no good value']))
            node.send([{ payload: Object.fromEntries(items.map((item, i) => [item.tag, values[i]])), ...(config.partial && { refused }) }, null])
            await sleep(Number(config.interval) * 1000)
          }
        } catch (error) {
          if (stopped) break
          report(error)
          if (error instanceof Problem) retry = PROBLEM_RETRY_MS
        } finally {
          if (session) await session.close()
        }
        await sleep(retry)
      }
    })()

    node.on('close', done => {
      stopped = true
      wake()
      running.then(() => done())
    })
  }
  RED.nodes.registerType('opcua read', OpcuaRead)
}
