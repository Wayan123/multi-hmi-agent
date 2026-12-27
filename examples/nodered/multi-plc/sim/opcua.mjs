// OPC UA server with the node IDs a CODESYS symbol configuration publishes. All variables are read-only.
import { createRequire } from 'node:module'
import path from 'node:path'

const { OPCUAServer, OPCUACertificateManager, DataType, Variant, StatusCodes, SecurityPolicy, MessageSecurityMode } =
  createRequire(import.meta.url)('node-opcua')

export async function serveOpcua (plc, port, config, dataDir) {
  const server = new OPCUAServer({
    port,
    host: '127.0.0.1',
    hostname: '127.0.0.1',
    allowAnonymous: true,
    securityPolicies: [SecurityPolicy.None],
    securityModes: [MessageSecurityMode.None],
    serverCertificateManager: new OPCUACertificateManager({ rootFolder: path.join(dataDir, 'opcua-server-pki') }),
    userCertificateManager: new OPCUACertificateManager({ rootFolder: path.join(dataDir, 'opcua-user-pki') })
  })
  await server.initialize()
  const space = server.engine.addressSpace
  const root = space.getOwnNamespace().addFolder(space.rootFolder.objects, { browseName: 'PLC_PRG' })
  while (space.getNamespaceArray().length < 5) space.registerNamespace(`urn:multi-plc-hmi:sim:${space.getNamespaceArray().length}`)
  const ns = space.getNamespace(4)
  for (const [tag, name] of Object.entries(config.tags)) {
    ns.addVariable({
      organizedBy: root,
      nodeId: `${config.nodePrefix}${name}`.replace(/^ns=\d+;/, ''),
      browseName: name,
      dataType: 'Boolean',
      accessLevel: 'CurrentRead',
      userAccessLevel: 'CurrentRead',
      minimumSamplingInterval: 100,
      value: { get: () => plc.online ? new Variant({ dataType: DataType.Boolean, value: plc.bits[tag] }) : StatusCodes.BadNoCommunication }
    })
  }
  await server.start()
  return { drop () {}, close: () => server.shutdown(0) }
}
