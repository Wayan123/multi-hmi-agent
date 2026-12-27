// One read-only OPC UA session. The password leaves this computer only over an encrypted
// channel to a server whose certificate thumbprint matches the configured one.
const { createHash } = require('node:crypto')
const {
  AttributeIds, MessageSecurityMode, OPCUACertificateManager, OPCUAClient, SecurityPolicy, StatusCodes, UserTokenType
} = require('node-opcua')

const POLICIES = [SecurityPolicy.Aes256_Sha256_RsaPss, SecurityPolicy.Basic256Sha256, SecurityPolicy.Aes128_Sha256_RsaOaep]
const HIDDEN = [StatusCodes.BadNodeIdUnknown, StatusCodes.BadUserAccessDenied, StatusCodes.BadNotReadable]
const TIMEOUT_MS = 5000

/** A cause the operator can act on. Network failures stay ordinary errors. */
class Problem extends Error {
  constructor (reason, action) {
    super(reason)
    this.action = action
  }
}

const thumbprints = certificate => ['sha1', 'sha256'].map(name => createHash(name).update(certificate).digest('hex'))
const normalize = text => text.toLowerCase().replace(/[^0-9a-f]/g, '')

function explain (error, user) {
  const text = String(error && error.message)
  // An anonymous client finds no unencrypted endpoint on a PLC with active user management.
  if (/BadUserAccessDenied|BadIdentityToken/.test(text) || (!user && /End point must exist/.test(text))) {
    return new Problem('The PLC refused the login', user
      ? 'The network works. Check the user name, password and access rights in the user management of the PLC.'
      : 'The network works, but this PLC needs a login. Set a user, password and certificate thumbprint for this HMI.')
  }
  if (/BadCertificateTimeInvalid/.test(text)) return new Problem('A certificate has expired', 'Check the date and the OPC UA certificates of the PLC and this HMI.')
  if (/BadCertificateUntrusted|BadSecurityChecksFailed|BadCertificate/.test(text)) {
    return new Problem('The PLC does not trust this HMI yet', 'On the PLC, move the certificate of this HMI to the trusted certificates. If it stays refused, restart the OPC UA server.')
  }
  return error
}

function limit (promise, what) {
  let timer
  return Promise.race([
    promise,
    new Promise((resolve, reject) => { timer = setTimeout(() => reject(new Error(`${what} timed out`)), TIMEOUT_MS) })
  ]).finally(() => clearTimeout(timer))
}

const settings = {
  applicationName: 'multi-plc-hmi',
  endpointMustExist: false,
  connectionStrategy: { maxRetry: 0 },
  requestedSessionTimeout: 60000
}

/** Pick the strongest encrypted endpoint and check who is behind it. Nothing secret is sent here. */
async function findServer (endpoint, thumbprint, clientCertificateManager) {
  const client = OPCUAClient.create({ ...settings, clientCertificateManager })
  let endpoints
  try {
    await limit(client.connect(endpoint), 'Connection')
    endpoints = await limit(client.getEndpoints(), 'Endpoint list')
  } finally {
    await limit(client.disconnect(), 'Disconnect').catch(() => {})
  }
  const encrypted = policy => endpoints.find(e => e.securityMode === MessageSecurityMode.SignAndEncrypt && e.securityPolicyUri === policy && e.serverCertificate)
  const securityPolicy = POLICIES.find(encrypted)
  if (!securityPolicy) {
    throw new Problem('The PLC offers no encrypted connection', 'Create an OPC UA server certificate on the PLC and restart its runtime. The password was not sent.')
  }
  const { serverCertificate, userIdentityTokens } = encrypted(securityPolicy)
  const known = thumbprints(serverCertificate)
  if (!known.includes(normalize(thumbprint))) {
    throw new Problem(thumbprint ? 'The PLC certificate does not match' : 'This HMI does not trust the PLC yet',
      `Compare the thumbprint ${known[0].toUpperCase()} with the OPC UA server certificate shown in the PLC software. Set it for this HMI only if both are the same. The password was not sent.`)
  }
  // A TwinCAT server offers no user login before its first setup.
  if (!(userIdentityTokens || []).some(token => token.tokenType === UserTokenType.UserName)) {
    throw new Problem('The PLC does not accept a user login', 'Finish the setup of its OPC UA server and allow user names. The password was not sent.')
  }
  return { securityPolicy, serverCertificate }
}

/** Connect and log in. Without a user the connection is anonymous and not encrypted, as a test runtime allows. */
async function connect ({ endpoint, user, password, thumbprint = '', pkiFolder }) {
  const clientCertificateManager = new OPCUACertificateManager({ rootFolder: pkiFolder, automaticallyAcceptUnknownCertificate: false })
  let client
  async function close () {
    if (client) await limit(client.disconnect(), 'Disconnect').catch(() => {})
    await clientCertificateManager.dispose() // stops its folder watchers
  }
  try {
    await clientCertificateManager.initialize()
    let security = { securityMode: MessageSecurityMode.None, securityPolicy: SecurityPolicy.None }
    let identity = { type: UserTokenType.Anonymous }
    if (user) {
      const server = await findServer(endpoint, thumbprint, clientCertificateManager)
      await clientCertificateManager.trustCertificate(server.serverCertificate)
      security = { securityMode: MessageSecurityMode.SignAndEncrypt, ...server }
      identity = { type: UserTokenType.UserName, userName: user, password }
    }
    client = OPCUAClient.create({ ...settings, ...security, clientCertificateManager })
    await limit(client.connect(endpoint), 'Connection')
    const session = await limit(client.createSession(identity), 'Login')
    const namespaces = await limit(session.readNamespaceArray(), 'Namespace list')
    // The index of a namespace can change with the PLC configuration, so "nsu=<URI>;" is looked up per connection.
    const resolve = nodeId => nodeId.replace(/^nsu=([^;]+)/, (_, uri) => {
      const index = namespaces.indexOf(uri)
      if (index < 0) throw new Problem('The PLC program is not published', `The OPC UA server has no namespace ${uri}. Check that the PLC program runs and publishes its variables.`)
      return `ns=${index}`
    })
    return { session, resolve, close }
  } catch (error) {
    await close()
    throw error instanceof Problem ? error : explain(error, user)
  }
}

/** The HMI's view of a session: { read(nodeIds), close() }. It cannot write. */
async function openReader (options) {
  const { session, resolve, close } = await connect(options)
  return {
    /** Values in the order of the node IDs; undefined where the PLC did not report a good value. With `partial`, hidden variables are undefined too, unless all are hidden. */
    async read (nodeIds, partial = false) {
      const values = await limit(session.read(nodeIds.map(nodeId => ({ nodeId: resolve(nodeId), attributeId: AttributeIds.Value }))), 'Read')
      const hidden = values.filter(v => HIDDEN.includes(v.statusCode)).length
      if (partial ? hidden === values.length : hidden) {
        throw new Problem(partial ? 'The PLC shows none of the variables' : 'The PLC does not show all variables', 'Check which variables the PLC program publishes and the read rights of this login.')
      }
      return values.map(v => v.statusCode === StatusCodes.Good ? v.value.value : undefined)
    },
    close
  }
}

module.exports = { connect, openReader, Problem }
