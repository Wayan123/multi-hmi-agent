// Node-RED settings. Values come from the environment or .env; see .env.example.
const fs = require('node:fs')
const path = require('node:path')
const util = require('node:util')
const { plcs } = require('./plcs.json')

// node-red-contrib-mcprotocol 1.2.1 calls util.log, which Node.js 24 removed.
util.log ??= (...args) => console.log(...args)

// It also keeps counting a request that was lost with its connection, then never sends another one.
const McProtocol = require('node-red-contrib-mcprotocol/mcprotocol/mcprotocol.js')
const cleanup = McProtocol.prototype.connectionCleanup
McProtocol.prototype.connectionCleanup = function () {
  cleanup.call(this)
  this.parallelJobsNow = 0
}

// It logs several lines for each refused address. The flows report a refusal and its reason themselves.
const { setDebugLevel } = McProtocol.prototype
McProtocol.prototype.setDebugLevel = function (level) { setDebugLevel.call(this, /^(debug|trace)$/i.test(level) ? level : 'ERROR') }

// It also drops the answer when the PLC refuses an address, so that looks like a PLC that does not answer.
const onResponse = McProtocol.prototype.onResponse
McProtocol.prototype.onResponse = function (data) {
  if (this.frame !== '1E' || this.isAscii || data.length < 2 || !data[1] || !this.isReading()) return onResponse.call(this, data)
  const error = `MC end code ${data[1].toString(16).toUpperCase().padStart(2, '0')}H`
  for (const { itemReference } of this.globalReadBlockList) {
    for (const item of itemReference) {
      const reply = item.cb
      item.cb = (problem, result) => reply(true, Object.assign(result, { error }))
    }
  }
  this.readResponse(undefined, { valid: false, lastError: error })
}

const env = process.env
const simulator = (env.HMI_SIMULATOR ??= '1') === '1'
const flowFile = path.resolve(__dirname, env.HMI_FLOWS || 'flows.json')
const flows = fs.readFileSync(flowFile, 'utf8')
const loopback = ['127.0.0.1', '::1', 'localhost']
const bind = env.HMI_BIND || '127.0.0.1'

if (!simulator && flows.includes('Simulator (127.0.0.1)')) {
  throw new Error('These flows include the simulator page. Build live flows first: node build.mjs --lines <your PLCs> --live --out live-flows.json, then set HMI_FLOWS=live-flows.json')
}
// Keep the password out of the environment: function nodes can read that.
const opcuaServers = {}
function opcuaServer (plc) {
  const prefix = plc.id.toUpperCase()
  const [user, password, thumbprint] = ['USER', 'PASSWORD', 'THUMBPRINT'].map(name => env[`${prefix}_${name}`] || '')
  delete env[`${prefix}_PASSWORD`]
  const endpoint = `opc.tcp://${env[plc.hostEnv]}:${env[plc.portEnv]}`
  if (simulator) return { endpoint } // the simulator has no users; never send it a real login
  if (!user !== !password) throw new Error(`Set both ${prefix}_USER and ${prefix}_PASSWORD, or neither`)
  if (thumbprint && ![40, 64].includes(thumbprint.replace(/[^0-9a-f]/gi, '').length)) {
    throw new Error(`${prefix}_THUMBPRINT must be the SHA-1 (40 digits) or SHA-256 (64 digits) thumbprint of the PLC certificate`)
  }
  return { endpoint, user, password, thumbprint }
}
for (const plc of plcs) {
  if (!flows.includes(plc.hostEnv)) {
    delete env[`${plc.id.toUpperCase()}_PASSWORD`]
    continue
  }
  if (simulator) {
    env[plc.hostEnv] = '127.0.0.1' // simulator mode never contacts a real address
    env[plc.portEnv] = String(plc.simPort + Number(env.HMI_SIM_OFFSET || 0))
  } else if (!env[plc.hostEnv]) {
    throw new Error(`Set ${plc.hostEnv} to the address of the ${plc.name}, or build the flows without it`)
  }
  env[plc.portEnv] ||= String(plc.defaultPort)
  if (plc.protocol === 'OPC UA') opcuaServers[plc.id] = opcuaServer(plc)
}

const secured = env.HMI_USER && env.HMI_PASSWORD_HASH
if (!loopback.includes(bind) && !secured) {
  throw new Error('Set HMI_USER and HMI_PASSWORD_HASH before listening on the network (npx node-red admin hash-pw)')
}

module.exports = {
  flowFile,
  userDir: path.resolve(__dirname, env.HMI_DATA || '.data'),
  nodesDir: path.join(__dirname, 'nodes'),
  opcuaServers,
  uiHost: bind,
  uiPort: Number(env.HMI_PORT || 1880),
  httpAdminRoot: '/editor',
  httpNodeRoot: '/',
  disableEditor: env.HMI_EDITOR === '0',
  adminAuth: secured ? { type: 'credentials', users: [{ username: env.HMI_USER, password: env.HMI_PASSWORD_HASH, permissions: '*' }] } : undefined,
  httpNodeAuth: secured ? { user: env.HMI_USER, pass: env.HMI_PASSWORD_HASH } : undefined,
  contextStorage: { default: { module: 'memory' }, disk: { module: 'localfilesystem' } },
  functionExternalModules: false,
  externalModules: { autoInstall: false, palette: { allowInstall: false } },
  telemetry: { enabled: false },
  diagnostics: { enabled: false, ui: false },
  runtimeState: { enabled: false, ui: false },
  logging: { console: { level: env.HMI_LOG || 'info', metrics: false, audit: false } },
  editorTheme: { projects: { enabled: false }, tours: false, header: { title: 'Multi-PLC HMI' } }
}
