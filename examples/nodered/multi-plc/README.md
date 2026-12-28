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

1. Install the server with `tcpkg install TF6100.OpcUaServer.XAR` and license **TC1200** and **TF6100**. A 7-day trial license is enough for a test.
2. Set the server up once, for example with the TwinCAT OPC UA Configurator. It asks for a Windows account that becomes its administrator. On a usermode runtime, create this account in Windows first.
3. Put these two lines before each of the eight variables in `MAIN`. The second makes the variable read-only for OPC UA. Without it, the user of the HMI could write the variable:

   ```iecst
   {attribute 'OPC.UA.DA' := '1'}
   {attribute 'OPC.UA.DA.Access' := '1'}
   StartPB : BOOL;
   ```

4. In the PLC project, open the **Settings** tab and select **TMC File** under **Target Files**. Then activate the configuration. Without this file the server shows no variables.

The HMI looks for the namespace `urn:BeckhoffAutomation:Ua:PLC1`, the default name of the first PLC runtime. If you renamed it in the TwinCAT OPC UA Configurator, change `nodePrefix` in `plcs.json`.

If something else on the computer already uses port 4840, such as the OPC UA Local Discovery Server, change the port in `<Url>` in `%ProgramData%\Beckhoff\TF6100-OPC-UA\TcOpcUaServer\TcUaServerConfig.xml`, restart TwinCAT and set the same number as `TWINCAT_PORT`.

On a **usermode runtime**, two more settings are needed. Activate the project for the platform **TwinCAT OS (x64)**. In `TcUaDaConfig.xml`, replace `[BootDir]` in `<AutoCfgSymFile>` with the full path of the runtime, for example `C:\ProgramData\Beckhoff\TwinCAT\3.1\Runtimes\UmRT_Default\3.1\Boot`.

### Encrypted login

CODESYS, Sysmac and TwinCAT refuse anonymous clients by default. Keep it that way and give the HMI its own login:

1. Make sure the PLC has an OPC UA server certificate, and note its thumbprint. In CODESYS, create it for **OPC UA Server** in the **Security Screen**, then restart the runtime. Sysmac Studio shows it under the **OPC UA Settings**. TwinCAT creates its own in `%ProgramData%\Beckhoff\TF6100-OPC-UA\TcOpcUaServer\PKI\CA\own\certs`.
2. Add a user for the HMI only:
   - CODESYS: in the group **Watch**, which can read but not write.
   - Sysmac: in the **Security Settings** of the OPC UA server.
   - TwinCAT: a separate Windows account in the group **Users** of the OPC UA server, not its administrator.
3. In `.env`, set the user, password and thumbprint for this PLC, for example `CODESYS_USER`, `CODESYS_PASSWORD` and `CODESYS_THUMBPRINT`. The other prefixes are `SYSMAC_` and `TWINCAT_`. The HMI sends the password only to a PLC with this certificate, and only encrypted.
4. Run `npm start`. The HMI shows **The PLC does not trust this HMI yet**. In the PLC software, move the certificate `multi-plc-hmi` from the rejected or quarantined certificates to the trusted ones. In CODESYS, restart the runtime afterwards. TwinCAT trusts every client by default and skips this step. To turn that off, set `AutomaticallyTrustAllClientCertificates` to `false` in `TcUaServerConfig.xml`.

If you replace the PLC certificate, the HMI stops logging in and shows **The PLC certificate does not match** until you update the thumbprint. If you change the IP address of an Omron CPU, you must also regenerate its certificate. Protect `.env` and the `.data` folder: they hold the passwords and the private keys of the HMI. Anyone who can use the flow editor can read them.

Without a user, the HMI connects anonymously and without encryption. Use this only with a separate test runtime.

## Show your own signals

The Lines page expects the start and stop ladder of the examples. For any other program, build a page from a signal list. It shows each signal with its live value and never writes to the PLC.

1. Save the list as a CSV file. Most `signals.csv` files of [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent/tree/main/examples) work as they are. The Siemens lists with only data block symbols do not.

   ```csv
   signal,reference,data_type,role,unit,description
   Motor,Y0,BOOL,output,,Conveyor motor
   Level,D100,INT,,mm,Tank level
   ```

2. Check the list. This writes nothing. It shows which signals cannot be read, and why:

   ```sh
   node signals.mjs delta=signals.csv
   ```

3. Write the flows to a new file. You can add more PLCs, one list each:

   ```sh
   node signals.mjs delta=signals.csv siemens=press.csv --out live-flows-hall1.json
   ```

4. Set `HMI_FLOWS=live-flows-hall1.json` and the addresses of the PLCs in `.env`, run `npm start` and open <http://127.0.0.1:1880/dashboard/signals>. `GET /api/signals` returns the same data and the alarms as JSON.
5. [Compare the values](#compare-with-the-plc-software) with the online monitor of your PLC software. A wrong address can look like a valid value.

A page keeps the code of the version that built it. After you update this repository or change the list, repeat step 3 with a new file name and change `HMI_FLOWS`.

An AI agent can do steps 2 and 3 with the MCP tool `nodered_build_flows` of [this repository](../../../README.md).

| PLC in the command | Addresses |
| --- | --- |
| `siemens` | `I0.0`, `Q0.0`, `M0.0`, `IW96`, `MD20`, `DB1.DBX0.0`, `DB1.DBW2`. No symbols or optimized data blocks |
| `omron` | `0.00`, `W0.01`, `H`, `A` and `D` with or without a bit number |
| `mitsubishi` | `X`, `Y`, `M`, `D`. No timers or counters |
| `delta` | `X`, `Y`, `M`, `D`, and the contacts of `T` and `C` |
| `codesys`, `sysmac`, `twincat` | Variable names. Publish them and set up the login as described above |

Data types: `BOOL`, `INT`, `UINT`, `WORD`, `DINT`, `UDINT`, `DWORD` and `REAL`. A list can have 500 signals.

If the PLC refuses an address, the page shows **Refused** and the reason next to that signal. The other values stay visible. Search for `refused` to find these signals. The HMI tries a refused address again after 5 s or more, so it recovers after you download a corrected program. The Mitsubishi node reads bits in groups of 16, such as X0 to X17, so one refused bit also hides the others in its group.

The HMI listens on this computer only. To open it on the network, set `HMI_BIND`, `HMI_USER` and `HMI_PASSWORD_HASH` in `.env`; it refuses to start without a login. The login is sent over plain HTTP, so put an HTTPS proxy in front of it. Set `HMI_EDITOR=0` on an operator station.

To change addresses or pages, edit `plcs.json`, `src/engine.js` or `src/ui`, then run `npm run build`. If you deploy changes in the flow editor instead, the next build overwrites them.

### Compare with the PLC software

Do this once for each new list, with the HMI running and the online monitor of your PLC software open:

```sh
npm run compare -- --receipt compared-hall1.json
```

It asks for each signal. Type the raw value that the PLC software shows, and only then does it show the value of the HMI. It reads the HMI only and never writes to the PLC.

- Type numbers as the PLC software shows them: `-5`, `16#00FF`, `#00FF` or `&100`. Press Enter to skip a signal and `q` to stop.
- For a difference, it names the usual cause if it finds one: swapped words of a 32-bit value, a wrong sign, or a value typed after scaling.
- A match at 0 or Off is counted apart, because a wrong address often reads 0 too. Compare it again when the process gives it another value. Do not force values on a running machine for this.
- Use `--plc omron` or `--find Level` for a part of the list. The receipt is optional, has no network addresses, and never replaces a file.
- If the HMI has a login, set `HMI_USER` and `CHECK_PASSWORD` in the environment.

### Show values in real units

Without a scale, the page shows the raw PLC value. Add one of these to the list to show it in its unit:

| Columns | Use it for | Example |
| --- | --- | --- |
| `factor`, `offset` | Values with a fixed step. `offset` is optional | `0.1` shows 235 as 23.5 °C |
| `raw_min`, `raw_max`, `value_min`, `value_max` | Analog signals. All four are needed | `0,27648,0,100` shows 13824 as 50.0 % |

```csv
signal,reference,data_type,unit,factor,raw_min,raw_max,value_min,value_max
Room temperature,D100,INT,°C,0.1,,,,
Tank level,D102,INT,%,,0,27648,0,100
```

- The raw value stays visible below the scaled value, so you can compare it with your PLC software.
- A raw value outside `raw_min` to `raw_max` is marked. The scaled value is still shown, but it can be meaningless: a broken wire often looks like this. Far outside, it also raises [an alarm](#alarms-for-signals).
- To reverse a signal, swap `value_min` and `value_max`.
- Write numbers with a decimal point. An incomplete scale, a decimal comma or a unit such as `0.1 degC` next to a scale stops the build, and the message names the signal.
- In `GET /api/signals`, `value` is the scaled value and `raw` is the PLC value.

### Hide values that are not valid

Some programs publish a bit that tells whether a value can be trusted. When a sensor fails, they often clear the value to 0, and a 4–20 mA scale then shows 4 mA as if it were measured. Name that bit in `valid_signal`:

```csv
signal,reference,data_type,unit,raw_min,raw_max,value_min,value_max,valid_signal
Pressure,D101,INT,mA,0,6000,4,20,Pressure valid
Pressure valid,W0.01,BOOL,,,,,,
```

- While the bit is off, the page shows **Not valid** and the raw value instead of the scaled value. It does the same when the bit itself could not be read.
- If the bit is off for only one update, the page keeps the last valid value. Some ladders, such as the XY-MD02 examples, turn the bit off during every request to a healthy sensor. A real failure therefore shows one update (0.5 s) later. If the bit stays off for longer than one update each time, the page still switches between the value and **Not valid**.
- The bit must be a `BOOL` signal of the same list, and on must mean valid.
- If the PLC protocol cannot read the bit at all, the value is left out of the page. The build names both signals.
- The value and its bit can come from different requests, so a change can show one update (0.5 s) late.

### Alarms for signals

The flows also have an Alarms page. New alarms show a notice on every page. You can acknowledge them, or shelve them for 10 minutes. The list survives a restart. It never writes to the PLC.

| Alarm | When |
| --- | --- |
| No valid data from the PLC | No reading for 3 s |
| Far outside its range | The raw value is more than 2 % below `raw_min` or 5 % above `raw_max`, as part of the whole range |
| Not valid | The `valid_signal` is off or cannot be read. Values that share a bit share one alarm |
| At a limit | The shown value has reached `alarm_low` or `alarm_high` |
| Cannot be read | The PLC refuses a signal that has one of the alarms above |

Set limits in the unit that the page shows. You can use one or both:

```csv
signal,reference,data_type,unit,raw_min,raw_max,value_min,value_max,alarm_low,alarm_high,alarm
Tank level,D102,INT,%,0,27648,0,100,10,90,
Spare input,D103,INT,%,0,27648,0,100,,,off
```

- Signals with a range or a `valid_signal` have alarms without any extra column. Write `off` in `alarm` for a value without a sensor, such as a spare input.
- An alarm comes after 2 s and clears after 10 s of good values, so noise does not repeat it. The page marks the value at once.
- For 4–20 mA, the range alarm starts below 3.68 mA and above 20.8 mA. Transmitters that follow NAMUR NE 43 measure from 3.8 to 20.5 mA and report their own failure outside 3.6 to 21 mA. A module that cannot report values that far out never raises it.
- While a sensor has failed or the PLC is lost, limit alarms stay as they were.
- A limit that the signal can never reach stops the build.
- These alarms need this HMI to be running, and they depend on its polling. Do not use them for safety functions or as the only protection of a machine.

### Trends

The Trends page shows the last 10 minutes or the last hour of up to four signals, one chart each. Choose them there, or press **Trend** next to a value on the Signals page. Any signal with a number has a trend, without an extra column.

- The chart has one point for every 5 s, from the lowest to the highest value read in that time. A short peak that the HMI read stays visible.
- A gap means that there was no valid value: the PLC was lost or refused the address, or the `valid_signal` was off.
- Dashed lines show `alarm_low` and `alarm_high`. Point at the chart to read a value.
- The vertical axis follows the values and the limits, so compare the numbers, not the slope of two charts. A value far outside its range is drawn at the edge.
- **Save as CSV** saves the charts of the chosen time, with the lowest and highest value of each 5 s. A gap is an empty cell. If Excel shows everything in one column, tick **Decimal comma** and save again: Excel follows the region of Windows.
- The history is kept in memory. It starts again when the HMI restarts, and it is not a record for quality or audits.
- `GET /api/trends` lists the signals. `GET /api/trends?signal=omron:Pressure` returns the points of one signal; repeat `signal` for up to four. Add `&format=csv&minutes=10` for a CSV file, and `&decimal=comma` for a decimal comma with semicolons.

## What was tested

- `npm test` starts Node-RED with the published flows and reads all seven PLCs through the real PLC nodes. It checks every status bit, the start sequence, a guard trip and recovery after a dropped network. It passed on Windows with Node.js 24.15 and on Linux (WSL) with Node.js 22.22.
- For signal lists, `npm test` also reads positive and negative numbers of 16 and 32 bits, `REAL` values and octal addresses through Node-RED, from simulators of S7comm, FINS, MC protocol, Modbus TCP and OPC UA. Alarms were checked for noise, short drops, broken sensors, lost connections and a restart. `compare.mjs` was checked with a list that had a wrong address, a wrong sign and swapped words. Trends were checked for peaks, gaps, a full hour and a clock that was set back. Scales were checked with both kinds of columns, reversed and out of range, and values with a valid signal that is on, off and unreadable. The simulators also refuse an address next to a good one, and accept it later. No list was read from a real PLC.
- The pages were checked in Chromium at 1600 px and 390 px.
- **CODESYS Control Win V3 x64 3.5.21.0**, 2026-12-27, with user management on: the HMI logged in over an encrypted connection as a user of the **Watch** group and read the native runtime running [example 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock). The displayed states and all eight variables matched the runtime in 14 steps, including the 3 s start delay, the guard and E-stop trips and no restart with Start held. The runtime refused every write by this user. A wrong password, an unknown PLC certificate and an untrusted HMI each showed their own message. The HMI reconnected 6 s after the stopped runtime was started again. Repeat the steps with [check-live.mjs](check-live.mjs).
- In that test, the certificates were created and trusted as files in the runtime folder, and the user was added by script. The Security Screen steps above follow the CODESYS documentation and were not run.
- **TwinCAT 3.1 build 4026 usermode runtime with TF6100 5.4.32**, 2026-12-27: the HMI logged in over an encrypted connection as a Windows user in the group **Users** and read [example 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/beckhoff/01-digital-interlock). The same 14 steps matched. Writes to variables with the read-only line were refused. The messages for a wrong password, an unknown PLC certificate and an untrusted HMI were correct. The HMI reconnected 8 s after TwinCAT was restarted. For the 14 steps the four inputs were built without the read-only line.
- In that test the server was set up through its OPC UA interface, not with the TwinCAT OPC UA Configurator.
- **Not tested:** PLC hardware, the other five PLCs outside the simulators, the OPC UA server of Sysmac, Ethernet modules and gateways. The simulators in `sim/` implement only the read requests used here.

## Limits

- The E-stop and guard shown here are status only. Use independent safety hardware for safety functions.
- The HMI polls every 0.5 s. It can miss shorter events, and says so when it did not see why a line stopped.
- After a network drop, Siemens can take about 15 s to reconnect.
- OPC UA uses the small read-only node in `nodes/`. If you import `flows.json` into another Node-RED installation, copy this folder, install `node-opcua` and add `opcuaServers` from `settings.cjs`.
- `node-red-contrib-modbus` downloads one dependency from its maintainer's own server instead of npm. The lockfile pins its hash.
- `settings.cjs` corrects three faults in `node-red-contrib-mcprotocol` 1.2.1: a function missing on Node.js 24, reading that never resumes if the connection drops during a request, and refused addresses that look like a PLC that does not answer. Copy these parts if you import the Mitsubishi flow elsewhere.
- `nodes/s7-read.js` reads S7 variables with the library of `node-red-contrib-s7`, because the node of that package drops every value when the PLC refuses one variable. Also copy this file and `nodes/s7-read.html` if you import the Siemens flow elsewhere.
- `npm audit` reports 39 issues (14 high) inside Node-RED 5.0.12, the latest version on 27 December 2026. They are in the `html` node, the package installer, the `node-red admin` command and the version check of installed nodes. These flows do not use the `html` node, and `settings.cjs` turns package installation off. Do not run `npm audit fix --force`: it installs Node-RED 1.3.7. Update when a fixed release is available.
