# Node-RED HMI for seven PLCs

**English** · [Bahasa Indonesia](README.id.md)

One dashboard shows seven PLCs from six brands at the same time: Siemens, Omron, Mitsubishi, Delta, CODESYS and Beckhoff. Try it on your computer with the included PLC simulators, then point it at real PLCs.

![Lines page: seven PLCs, with the open guard on the Mitsubishi line highlighted in its permissive chain](lines.png)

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

All seven run the same ladder: start with a 3 s horn, stopped by Stop, E-stop or guard status. The addresses come from examples in [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent), listed in [plcs.json](plcs.json).

| PLC | Protocol | Before you connect |
| --- | --- | --- |
| [Siemens S7-1200](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/siemens/01-digital-interlock) | S7comm | Enable PUT/GET access. This also lets other S7 clients write, so restrict the network |
| [Omron CP1H](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/01-cp1h-x40dt-d) | FINS/UDP | Add an Ethernet option board. This program has a process permissive and no E-stop status |
| [Mitsubishi FX3U](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/mitsubishi/01-digital-interlock) | MC protocol 1E | Add an Ethernet module and open a TCP port for MC protocol in binary code |
| [Delta DVP-SS2](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/delta/01-digital-interlock) | Modbus TCP | Use a Modbus RTU to TCP gateway, unit ID 1 |
| [CODESYS Control Win](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock) | OPC UA | [Publish the variables](#codesys-control-win), then set up the [login](#encrypted-login) |
| [Omron NX102](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/sysmac/01-digital-interlock) (Sysmac Studio) | OPC UA | [Publish the variables](#omron-sysmac), then set up the [login](#encrypted-login) |
| [Beckhoff TwinCAT 3](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/beckhoff/01-digital-interlock) | OPC UA | Install TF6100, [publish the variables](#beckhoff-twincat-3), then set up the [login](#encrypted-login) |

## Connect real PLCs

1. Build flows with only the PLCs you have:

   ```sh
   node build.mjs --lines siemens,delta --live --out live-flows.json
   ```

2. Copy `.env.example` to `.env` and set the address of each PLC. Remove the others.
3. Compare every address in `plcs.json` with your PLC program. A wrong address can look like a healthy signal.
4. Run `npm start`.

### CODESYS Control Win

1. Add a **Symbol configuration** with OPC UA support to your project. Give the eight variables listed in `plcs.json` read access, then build and download. [publish_symbols.py](codesys/publish_symbols.py) does this in a copy of the example project and writes an offline boot application.
2. If another OPC UA server already uses port 4840, set `NetworkPort` under `[CmpOPCUAServer]` in `CODESYSControl.cfg` and the same number as `CODESYS_PORT` in `.env`.

### Omron Sysmac

The OPC UA server is built into the NX102, NX502, NX701 and NJ501 CPUs. The NX1P2 of the example has none, so use its ladder on one of these CPUs.

1. Make the eight variables listed in `plcs.json` global and set **Network Publish** to **Publish Only**.
2. In the **OPC UA Settings**, enable the server and download the project. Restart the controller, which then creates its certificate. On CPUs with two EtherNet/IP ports, connect the HMI to port 1.

**Publish Only** does not stop OPC UA clients from writing. Every user that can log in can write these variables, and Omron roles do not apply to global variables. The HMI never writes, but keep its login private and restrict who can reach port 4840.

### Beckhoff TwinCAT 3

1. Install and license **TF6100 OPC UA Server** on the controller. Its first start asks you to create an administrator.
2. Put these two lines before each of the eight variables in `MAIN`. The second makes the variable read-only for OPC UA:

   ```iecst
   {attribute 'OPC.UA.DA' := '1'}
   {attribute 'OPC.UA.DA.Access' := '1'}
   StartPB : BOOL;
   ```

3. Enable the download of the **TMC file** in the PLC project settings, then activate the configuration.

The HMI looks for the namespace `urn:BeckhoffAutomation:Ua:PLC1`, the default name of the first PLC runtime. If you renamed it in the TwinCAT OPC UA Configurator, change `nodePrefix` in `plcs.json`.

### Encrypted login

CODESYS, Sysmac and TwinCAT refuse anonymous clients by default. Keep it that way and give the HMI its own login:

1. Make sure the PLC has an OPC UA server certificate, and note its thumbprint. In CODESYS, create it for **OPC UA Server** in the **Security Screen**, then restart the runtime. Sysmac Studio shows it under the **OPC UA Settings**. TwinCAT creates its own in `%ProgramData%\Beckhoff\TF6100-OPC-UA\TcOpcUaServer\PKI\CA\own\certs`.
2. Add a user for the HMI only:
   - CODESYS: in the group **Watch**, which can read but not write.
   - Sysmac: in the **Security Settings** of the OPC UA server.
   - TwinCAT: in the group **Users** of the OPC UA Configurator, not the administrator from the first start. If the server uses Windows accounts, create the account there too.
3. In `.env`, set the user, password and thumbprint for this PLC, for example `CODESYS_USER`, `CODESYS_PASSWORD` and `CODESYS_THUMBPRINT`. The other prefixes are `SYSMAC_` and `TWINCAT_`. The HMI sends the password only to a PLC with this certificate, and only encrypted.
4. Run `npm start`. The HMI shows **The PLC does not trust this HMI yet**. In the PLC software, move the certificate `multi-plc-hmi` from the rejected or quarantined certificates to the trusted ones. In CODESYS, restart the runtime afterwards.

If you replace the PLC certificate, the HMI stops logging in and shows **The PLC certificate does not match** until you update the thumbprint. If you change the IP address of an Omron CPU, you must also regenerate its certificate. Protect `.env` and the `.data` folder: they hold the passwords and the private keys of the HMI. Anyone who can use the flow editor can read them.

Without a user, the HMI connects anonymously and without encryption. Use this only with a separate test runtime.

The HMI listens on this computer only. To open it on the network, set `HMI_BIND`, `HMI_USER` and `HMI_PASSWORD_HASH` in `.env`; it refuses to start without a login. The login is sent over plain HTTP, so put an HTTPS proxy in front of it. Set `HMI_EDITOR=0` on an operator station.

To change addresses or pages, edit `plcs.json`, `src/engine.js` or `src/ui`, then run `npm run build`. If you deploy changes in the flow editor instead, the next build overwrites them.

## What was tested

- `npm test` starts Node-RED with the published flows and reads all seven PLCs through the real PLC nodes. It checks every status bit, the start sequence, a guard trip and recovery after a dropped network. It passed on Windows with Node.js 24.15 and on Linux (WSL) with Node.js 22.22.
- The pages were checked in Chromium at 1600 px and 390 px.
- **CODESYS Control Win V3 x64 3.5.21.0**, 2026-12-27, with user management on: the HMI logged in over an encrypted connection as a user of the **Watch** group and read the native runtime running [example 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock). The displayed states and all eight variables matched the runtime in 14 steps, including the 3 s start delay, the guard and E-stop trips and no restart with Start held. The runtime refused every write by this user. A wrong password, an unknown PLC certificate and an untrusted HMI each showed their own message. The HMI reconnected 6 s after the stopped runtime was started again. Repeat the steps with [check-live.mjs](codesys/check-live.mjs).
- In that test, the certificates were created and trusted as files in the runtime folder, and the user was added by script. The Security Screen steps above follow the CODESYS documentation and were not run.
- **TwinCAT XAE 4026.27**, offline, 2026-12-27: a copy of [example 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/beckhoff/01-digital-interlock) with the two OPC UA lines built with 0 errors and 0 warnings. Its TMC file publishes exactly the eight variables, all read-only.
- **Not tested:** PLC hardware, the other six PLCs outside the simulators, the OPC UA servers of Sysmac and TwinCAT, Ethernet modules and gateways. The simulators in `sim/` implement only the read requests used here.

## Limits

- The E-stop and guard shown here are status only. Use independent safety hardware for safety functions.
- The HMI polls every 0.5 s. It can miss shorter events, and says so when it did not see why a line stopped.
- After a network drop, Siemens can take about 15 s to reconnect.
- OPC UA uses the small read-only node in `nodes/`. If you import `flows.json` into another Node-RED installation, copy this folder, install `node-opcua` and add `opcuaServers` from `settings.cjs`.
- `node-red-contrib-modbus` downloads one dependency from its maintainer's own server instead of npm. The lockfile pins its hash.
- `settings.cjs` corrects two faults in `node-red-contrib-mcprotocol` 1.2.1: a function missing on Node.js 24, and reading that never resumes if the connection drops during a request. Copy both parts if you import the Mitsubishi flow elsewhere.
- `npm audit` still reports issues inside Node-RED 5.0.12 itself. Update when a fixed release is available.
