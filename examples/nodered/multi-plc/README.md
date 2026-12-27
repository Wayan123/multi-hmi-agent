# Node-RED HMI for five PLC brands

**English** · [Bahasa Indonesia](README.id.md)

One dashboard shows five PLCs at the same time, each over its own protocol. Try it on your computer with the included PLC simulators, then point it at real PLCs.

![Lines page: five PLCs, with the open guard on the Mitsubishi line highlighted in its permissive chain](lines.png)

*Simulated PLCs. No real machine was connected.*

Built with Node-RED 5.0.12 and FlowFuse Dashboard 1.41.0. The HMI only reads from PLCs.

## Try it

You need Node.js 22.9 or later. In this folder:

```sh
npm ci --ignore-scripts
npm run demo
```

1. Open <http://127.0.0.1:1880/dashboard/lines>.
2. Go to **Simulator** and select **Press Start** for a line. The horn sounds for 3 s, then the motor starts.
3. Clear **Guard or permissive healthy**. The line stops, and **Lines** shows which contact opened and what to do next.
4. Clear **Network connected**. After 3 s the line shows **No data** instead of its last values.

The flow editor is at <http://127.0.0.1:1880/editor/>. Press Ctrl+C to stop.

## What each page does

| Page | Use it to |
| --- | --- |
| Lines | See the state of every line, why it is not running, the next step, the first stop cause and the last 10 minutes |
| Alarms | Acknowledge alarms, shelve them for 10 minutes and read the event log. Priority 1 alarms cannot be shelved |
| Connections | Check protocol, address, data age and the time between samples |
| Simulator | Operate the simulated inputs. Live flows do not have this page |

Alarms, events and counters survive a restart. The pages work on phones, and the browser can install them as an app. `GET /api/lines` returns the same data as JSON.

## PLCs

All five run the same ladder: start with a 3 s horn, stopped by Stop, E-stop or guard status. The addresses come from examples in [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent), listed in [plcs.json](plcs.json).

| PLC | Protocol | Before you connect |
| --- | --- | --- |
| [Siemens S7-1200](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/siemens/01-digital-interlock) | S7comm | Enable PUT/GET access. This also lets other S7 clients write, so restrict the network |
| [Omron CP1H](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/01-cp1h-x40dt-d) | FINS/UDP | Add an Ethernet option board. This program has a process permissive and no E-stop status |
| [Mitsubishi FX3U](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/mitsubishi/01-digital-interlock) | MC protocol 1E | Add an Ethernet module and open a TCP port for MC protocol in binary code |
| [Delta DVP-SS2](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/delta/01-digital-interlock) | Modbus TCP | Use a Modbus RTU to TCP gateway, unit ID 1 |
| [CODESYS Control Win](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock) | OPC UA | Add a Symbol configuration with read access. The flow connects without security |

## Connect real PLCs

1. Build flows with only the PLCs you have:

   ```sh
   node build.mjs --lines siemens,delta --live --out live-flows.json
   ```

2. Copy `.env.example` to `.env` and set the address of each PLC. Remove the others.
3. Compare every address in `plcs.json` with your PLC program. A wrong address can look like a healthy signal.
4. Run `npm start`.

The HMI listens on this computer only. To open it on the network, set `HMI_BIND`, `HMI_USER` and `HMI_PASSWORD_HASH` in `.env`; it refuses to start without a login. The login is sent over plain HTTP, so put an HTTPS proxy in front of it. Set `HMI_EDITOR=0` on an operator station.

To change addresses or pages, edit `plcs.json`, `src/engine.js` or `src/ui`, then run `npm run build`. If you deploy changes in the flow editor instead, the next build overwrites them.

## What was tested

- `npm test` starts Node-RED with the published flows and reads all five protocols through the real PLC nodes. It checks every status bit, the start sequence, a guard trip and recovery after a dropped network. It passed on Windows with Node.js 24.15 and on Linux (WSL) with Node.js 22.22.
- The pages were checked in Chromium at 1600 px and 390 px.
- **Not tested:** any real PLC, vendor simulator, Ethernet module or gateway. The simulators in `sim/` implement only the read requests used here.

## Limits

- The E-stop and guard shown here are status only. Use independent safety hardware for safety functions.
- The HMI polls every 0.5 s. It can miss shorter events, and says so when it did not see why a line stopped.
- After a network drop, Siemens can take about 15 s to reconnect.
- `node-red-contrib-opcua` pins an old OPC UA library with known critical vulnerabilities. `package.json` replaces it with a fixed version. Importing `flows.json` into another Node-RED installation does not.
- `node-red-contrib-modbus` downloads one dependency from its maintainer's own server instead of npm. The lockfile pins its hash.
- `settings.cjs` restores a function that `node-red-contrib-mcprotocol` needs on Node.js 24. Copy that line if you import the Mitsubishi flow elsewhere.
- `npm audit` still reports issues inside Node-RED 5.0.12 itself. Update when a fixed release is available.
