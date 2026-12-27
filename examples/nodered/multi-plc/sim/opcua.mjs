// OPC UA server with the node IDs that CODESYS, Sysmac and TwinCAT publish. All variables are read-only.
import { createRequire } from 'node:module'
import path from 'node:path'

const { OPCUAServer, OPCUACertificateManager, DataType, Variant, StatusCodes, SecurityPolicy, MessageSecurityMode } =
  createRequire(import.meta.url)('node-opcua')

// With `login` it behaves like a runtime with active user management: only an encrypted login works,
// and an unknown client certificate waits in <dataDir>/opcua-server-pki/rejected until trusted.
export async function serveOpcua (plc, port, config, dataDir, login) {
  const server = new OPCUAServer({
    port,
    host: '127.0.0.1',
    hostname: '127.0.0.1',
    allowAnonymous: !login,
    securityPolicies: [login ? SecurityPolicy.Basic256Sha256 : SecurityPolicy.None],
    securityModes: [login ? MessageSecurityMode.SignAndEncrypt : MessageSecurityMode.None],
    userManager: login && { isValidUser: (user, password) => user === login.user && password === login.password },
    serverCertificateManager: new OPCUACertificateManager({ rootFolder: path.join(dataDir, 'opcua-server-pki') }),
    userCertificateManager: new OPCUACertificateManager({ rootFolder: path.join(dataDir, 'opcua-user-pki') })
  })
  await server.initialize()
  const space = server.engine.addressSpace
  const root = space.getOwnNamespace().addFolder(space.rootFolder.objects, { browseName: 'PLC_PRG' })
  // TwinCAT names its namespace by URI. Give it an unusual index, so that a client with a fixed index fails.
  const [, index, uri] = /^(?:ns=(\d+)|nsu=([^;]+));/.exec(config.nodePrefix)
  while (space.getNamespaceArray().length < (uri ? 6 : +index + 1)) space.registerNamespace(`urn:multi-plc-hmi:sim:${space.getNamespaceArray().length}`)
  const ns = uri ? space.registerNamespace(uri) : space.getNamespace(+index)
  for (const [tag, name] of Object.entries(config.tags)) {
    ns.addVariable({
      organizedBy: root,
      nodeId: `${config.nodePrefix}${name}`.replace(/^nsu?=[^;]+;/, ''),
      browseName: name,
      dataType: config.types?.[tag] || 'Boolean',
      accessLevel: 'CurrentRead',
      userAccessLevel: 'CurrentRead',
      minimumSamplingInterval: 100,
      value: { get: () => plc.online ? new Variant({ dataType: DataType[config.types?.[tag] || 'Boolean'], value: plc.bits[tag] }) : StatusCodes.BadNoCommunication }
    })
  }
  await server.start()
  return { server, close: () => server.shutdown(0) }
}
