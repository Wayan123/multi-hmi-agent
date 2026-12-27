// The encrypted OPC UA login, against a real node-opcua server with user management.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { after, before, test } from 'node:test'
import { ROOT, plcs } from '../sim/index.mjs'
import { serveOpcua } from '../sim/opcua.mjs'

const require = createRequire(import.meta.url)
const { openReader } = require('../nodes/opcua-session.js')
const PORT = 23840 // hmi.test.mjs runs at the same time and uses 24840
const PASSWORD = 'only-for-this-test-7431'
const config = plcs.find(p => p.id === 'codesys')
const data = mkdtempSync(path.join(tmpdir(), 'hmi-opcua-'))
const plc = { online: true, bits: Object.fromEntries(Object.keys(config.tags).map(tag => [tag, tag === 'motor'])) }
const nodeIds = Object.values(config.tags).map(name => config.nodePrefix + name)
const logins = []
let sim
let thumbprint

const open = change => openReader({ endpoint: `opc.tcp://127.0.0.1:${PORT}`, user: 'hmi', password: PASSWORD, thumbprint, pkiFolder: path.join(data, 'client'), ...change })
const fails = (change, reason) => assert.rejects(open(change), error => {
  assert.equal(error.message, reason)
  assert.ok(error.action && !`${error.stack}${error.action}`.includes(PASSWORD))
  return true
})

before(async () => {
  sim = await serveOpcua(plc, PORT, config, data, { user: 'hmi', get password () { logins.push(1); return PASSWORD } })
  thumbprint = createHash('sha256').update(sim.server.getCertificate()).digest('hex')
})
after(async () => {
  await sim.close()
  rmSync(data, { recursive: true, force: true, maxRetries: 5 })
})

test('no login leaves the HMI until both sides trust each other', async () => {
  await fails({ thumbprint: '' }, 'This HMI does not trust the PLC yet')
  await fails({ thumbprint: '0'.repeat(40) }, 'The PLC certificate does not match')
  await fails({}, 'The PLC does not trust this HMI yet')
  assert.equal(logins.length, 0)
  const own = readFileSync(path.join(data, 'client', 'own', 'certs', 'client_certificate.pem'), 'utf8')
  const der = Buffer.from(own.replace(/-----[^-]+-----|\s/g, ''), 'base64')
  await sim.server.serverCertificateManager.trustCertificate(der)
})

test('an encrypted login reads every variable; a wrong password or no login is refused', async () => {
  const reader = await open({ thumbprint: thumbprint.toUpperCase().match(/../g).join(' ') })
  assert.deepEqual(await reader.read(nodeIds), Object.keys(config.tags).map(tag => tag === 'motor'))
  await assert.rejects(reader.read([config.nodePrefix + 'Missing']), /does not show all variables/)
  assert.deepEqual(Object.keys(reader), ['read', 'close'])
  await reader.close()
  await fails({ password: 'wrong' }, 'The PLC refused the login')
  await fails({ user: '', password: '' }, 'The PLC refused the login')
})

test('a namespace given by URI is found at any index, and a missing one is explained', async () => {
  const twincat = plcs.find(p => p.id === 'twincat')
  const ids = Object.values(twincat.tags).map(name => twincat.nodePrefix + name)
  const server = await serveOpcua(plc, PORT + 2, twincat, path.join(data, 'twincat'))
  const reader = await open({ endpoint: `opc.tcp://127.0.0.1:${PORT + 2}`, user: '', password: '', pkiFolder: path.join(data, 'client-twincat') })
  try {
    assert.notEqual(server.server.engine.addressSpace.getNamespaceIndex('urn:BeckhoffAutomation:Ua:PLC1'), 4)
    assert.deepEqual(await reader.read(ids), Object.keys(twincat.tags).map(tag => tag === 'motor'))
    await assert.rejects(reader.read(['nsu=urn:BeckhoffAutomation:Ua:PLC2;s=MAIN.Motor']), /program is not published/)
  } finally {
    await reader.close()
    await server.close()
  }
})

test('a server without its first setup is explained', async () => {
  const { MessageSecurityMode, OPCUACertificateManager, OPCUAServer, SecurityPolicy, UserTokenType } = require('node-opcua')
  const server = new OPCUAServer({
    port: PORT + 3,
    host: '127.0.0.1',
    hostname: '127.0.0.1',
    securityPolicies: [SecurityPolicy.Basic256Sha256],
    securityModes: [MessageSecurityMode.SignAndEncrypt],
    userTokenTypes: [UserTokenType.Anonymous],
    serverCertificateManager: new OPCUACertificateManager({ rootFolder: path.join(data, 'new-server') })
  })
  await server.start()
  try {
    await fails({ endpoint: `opc.tcp://127.0.0.1:${PORT + 3}`, thumbprint: createHash('sha1').update(server.getCertificate()).digest('hex') }, 'The PLC does not accept a user login')
  } finally {
    await server.shutdown(0)
  }
})

test('a password is never sent to a PLC without encryption', async () => {
  const plain = await serveOpcua(plc, PORT + 1, config, path.join(data, 'plain'))
  try {
    await fails({ endpoint: `opc.tcp://127.0.0.1:${PORT + 1}` }, 'The PLC offers no encrypted connection')
  } finally {
    await plain.close()
  }
})

test('settings keep the password out of the environment and check the login', () => {
  const clean = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^(HMI|CODESYS|SYSMAC|TWINCAT)_/.test(name)))
  const load = extra => spawnSync(process.execPath, ['-e', `
    const { build } = require('./build.mjs')
    require('fs').writeFileSync(process.env.HMI_FLOWS, JSON.stringify(build({ lines: (process.env.LINES || 'codesys').split(','), live: process.env.HMI_SIMULATOR === '0' })))
    const s = require('./settings.cjs')
    console.log(JSON.stringify([s.opcuaServers.codesys, Object.keys(process.env).some(name => name.endsWith('_PASSWORD')), s.opcuaServers]))`],
  { cwd: ROOT, encoding: 'utf8', env: { ...clean, HMI_FLOWS: path.join(data, 'flows.json'), HMI_SIMULATOR: '0', CODESYS_HOST: '10.0.0.5', ...extra } })
  const login = { CODESYS_USER: 'hmi', CODESYS_PASSWORD: PASSWORD, CODESYS_THUMBPRINT: 'AB'.repeat(20) }
  assert.deepEqual(JSON.parse(load({ ...login, TWINCAT_PASSWORD: 'unused' }).stdout).slice(0, 2), [{ endpoint: 'opc.tcp://10.0.0.5:4840', user: 'hmi', password: PASSWORD, thumbprint: 'AB'.repeat(20) }, false])
  assert.ok(!load(login).stderr.includes(PASSWORD))
  assert.deepEqual(JSON.parse(load({ ...login, HMI_SIMULATOR: '1' }).stdout)[0], { endpoint: 'opc.tcp://127.0.0.1:14840' })
  // Each PLC keeps its own login; one never receives the password of another.
  const [, , servers] = JSON.parse(load({ ...login, LINES: 'codesys,sysmac,twincat', SYSMAC_HOST: '10.0.0.6', TWINCAT_HOST: '10.0.0.7', TWINCAT_USER: 'viewer', TWINCAT_PASSWORD: 'other' }).stdout)
  assert.deepEqual([servers.sysmac.password, servers.twincat.user, servers.twincat.password, servers.twincat.endpoint], ['', 'viewer', 'other', 'opc.tcp://10.0.0.7:4840'])
  assert.match(load({ CODESYS_USER: 'hmi' }).stderr, /both CODESYS_USER and CODESYS_PASSWORD/)
  assert.match(load({ ...login, CODESYS_THUMBPRINT: 'abc' }).stderr, /CODESYS_THUMBPRINT must be/)
})
