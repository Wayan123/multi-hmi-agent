// Starts the PLC simulators and Node-RED together. Ctrl+C stops both.
import { spawn } from 'node:child_process'
import path from 'node:path'
import { startSimulators, ROOT } from './sim/index.mjs'

const sim = await startSimulators({ controlPort: Number(process.env.HMI_SIM_PORT || 18080), offset: Number(process.env.HMI_SIM_OFFSET || 0), dataDir: path.resolve(ROOT, process.env.HMI_DATA || '.data') })
const nodeRed = spawn(process.execPath, [path.join(ROOT, 'node_modules/node-red/red.js'), '--settings', path.join(ROOT, 'settings.cjs')], { cwd: ROOT, stdio: 'inherit', env: { ...process.env, HMI_SIMULATOR: '1' } })
const stop = () => nodeRed.kill('SIGTERM')
process.on('SIGINT', stop)
process.on('SIGTERM', stop)
nodeRed.on('exit', async code => { await sim.close(); process.exit(code ?? 0) })
console.log(`HMI: http://127.0.0.1:${process.env.HMI_PORT || 1880}/dashboard/lines`)
