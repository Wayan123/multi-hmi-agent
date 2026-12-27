// Node-RED settings. Values come from the environment or .env; see .env.example.
const fs = require('node:fs')
const path = require('node:path')
const util = require('node:util')
const { plcs } = require('./plcs.json')

// node-red-contrib-mcprotocol 1.2.1 calls util.log, which Node.js 24 removed.
util.log ??= (...args) => console.log(...args)

const env = process.env
const simulator = (env.HMI_SIMULATOR ??= '1') === '1'
const flowFile = path.resolve(__dirname, env.HMI_FLOWS || 'flows.json')
const flows = fs.readFileSync(flowFile, 'utf8')
const loopback = ['127.0.0.1', '::1', 'localhost']
const bind = env.HMI_BIND || '127.0.0.1'

if (!simulator && flows.includes('Simulator (127.0.0.1)')) {
  throw new Error('These flows include the simulator page. Build live flows first: node build.mjs --lines <your PLCs> --live --out live-flows.json, then set HMI_FLOWS=live-flows.json')
}
for (const plc of plcs) {
  if (!flows.includes(plc.example)) continue
  if (simulator) {
    env[plc.hostEnv] = '127.0.0.1' // simulator mode never contacts a real address
    env[plc.portEnv] = String(plc.simPort + Number(env.HMI_SIM_OFFSET || 0))
  } else if (!env[plc.hostEnv]) {
    throw new Error(`Set ${plc.hostEnv} to the address of the ${plc.name}, or build the flows without it`)
  }
  env[plc.portEnv] ||= String(plc.defaultPort)
  if (plc.id === 'codesys') env.CODESYS_ENDPOINT = `opc.tcp://${env[plc.hostEnv]}:${env[plc.portEnv]}`
}

const secured = env.HMI_USER && env.HMI_PASSWORD_HASH
if (!loopback.includes(bind) && !secured) {
  throw new Error('Set HMI_USER and HMI_PASSWORD_HASH before listening on the network (npx node-red admin hash-pw)')
}

module.exports = {
  flowFile,
  userDir: path.resolve(__dirname, env.HMI_DATA || '.data'),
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
