// Node-RED node "s7 read": reads the S7 variables named in msg.names. It can only read.
// The "s7 in" node drops every value when the PLC refuses one variable; this node lets the flow choose what to read.
const path = require('node:path')
const contrib = path.dirname(require.resolve('node-red-contrib-s7/package.json'))
const { S7ItemGroup } = require(require.resolve('@st-one-io/nodes7', { paths: [contrib] }))

module.exports = function (RED) {
  function S7Read (config) {
    RED.nodes.createNode(this, config)
    const server = RED.nodes.getNode(config.endpoint)
    if (!server || !server.endpoint) return this.error('Choose an S7 endpoint')
    this.on('input', async (msg, send, done) => {
      const group = new S7ItemGroup(server.endpoint)
      try {
        group.setTranslationCB(name => server._vars[name])
        group.addItems(msg.names)
        send({ ...msg, payload: await group.readAllItems() })
        done()
      } catch (error) {
        done(error)
      } finally {
        group.destroy()
      }
    })
  }
  RED.nodes.registerType('s7 read', S7Read)
}
