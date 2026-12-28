# Roadmap

"Not examined" means no project file was available to inspect. See the [operational evidence](docs/operations) for tested editor versions and limitations.

## Weintek EasyBuilder Pro

| Scope | Evidence and limits |
| --- | --- |
| Offline cMT3071 authoring | [Attended writer](docs/operations/weintek-offline.md): create from blank, inspect and edit selected objects on copies, build with fonts, reopen and compare saved properties. English 6.10.01.371s only. |
| Tank trainer | Four windows, six navigation routes, 1 s sampling, three recipe levels and high-level acknowledgement and recovery observed in local simulation. No live bindings. |
| Shutdown diagnostics | [Control study](outputs/weintek-exit-evidence.md): the simulator has a runtime child. Track all three exits; the meaning of nonzero simulation codes and the cause of intermittent engineering failures remain open. |
| [CP2E six-lamp replay](docs/operations/weintek-offline.md#cp2e-six-lamp-replay) | Fresh build and independent readback matched. A separate offline simulation matched all 51 steps with shutdown warnings. A clean single-run exit remains unverified. No deployment or device access. |

## Haiwell SCADA: manual display import, native automation pending

The operator reported a successful manual display import. The [PC walkthrough](examples/haiwell/README.md) includes eight static greenhouse displays and a six-lamp example. This is not per-file certification. The [CP2E writer](README.md#haiwell-cp2e) checks files, not the Haiwell interpreter. The next step is to compare fresh exports after save/reopen and record compiler diagnostics separately from simulation. The conveyor still needs its own seed.

| Path | Status | Evidence | Next step |
| --- | --- | --- | --- |
| Drive the editor through UI Automation | **Blocked** | The [initial probe](docs/operations/haiwell-native-probe.md) had unequal privileges. The operator's equal-integrity inspection found 46 controls and zero actionable controls. | Keep the default MCP read-only. |
| Identify start-page menus | **Observed, read-only** | [MSAA and cropped OCR](docs/operations/haiwell-runner-verification.md) identified the same seven English labels. The standard Win32 menu API found none. | Keep supplied evidence separate from live controls. |
| Project → New project | **Attended dialog verified** | [Windows PowerShell test](docs/operations/haiwell-runner-verification.md) identified both menu items uniquely and observed the owned modal after two MSAA actions on English 3.50.1.19. | Keep foreground and single-target checks. |
| Empty offline PC project | **Attended profile verified** | [Configure and manual confirmation](README.md#attended-offline-pc-project) produced the expected local-only PC profile. Automated OK did not establish that result. | Verify object creation and independent save/reopen on an authorized disposable project. No PLC or simulator evidence. |
| **Path A**: the agent generates a `.hwExport`, the user imports it | **Waiting for the user's seed export** `Haiwell_Conveyor_Seed` | None of the 80 vendor `.hwExport` files contain a variable group or a task, so their required fields are unknown ([haiwell-path-a-import.md](docs/operations/haiwell-path-a-import.md)) | After the seed: map its fields with `hwexport.py`, write the generator for all 13 tags, the task from `conveyor.task.js` and one conveyor screen, round-trip it offline, then the user imports, compiles and simulates `Haiwell_Conveyor_Test` |

Ready for path A: `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` (9 Node tests), `tags.csv` (13 tags) and the read-only reader `tools/haiwell/hwexport.py`. The Haiwell script interpreter has not run the task script yet.

### First milestone

Before listing Haiwell as writable, import the generated `Haiwell_Conveyor_Test`, compile it, reopen and verify the saved logic and run the [conveyor scenarios](tests/conveyor.test.cjs) in the vendor simulator.

## Node-RED: seven PLCs in one web HMI

| Scope | Evidence and limits |
| --- | --- |
| [Read-only dashboard](examples/nodered/multi-plc/README.md) for S7comm, FINS, MC protocol 1E, Modbus TCP and OPC UA | Node-RED 5.0.12 reads all seven through the real PLC nodes from local protocol simulators, and recovers after a dropped network. A native CODESYS Control Win 3.5.21.0 runtime matched in 14 steps over an encrypted OPC UA login, with its user management on. A TwinCAT usermode runtime with TF6100 5.4.32 matched in the same 14 steps. No PLC hardware, Ethernet module or gateway was tested. |
| [Signal page from a list](examples/nodered/multi-plc/README.md#show-your-own-signals), by command or the MCP tool `nodered_build_flows` | Reads the `signals.csv` format of multi-plc-agent. It has alarms for limits, failed sensors and lost connections, and trends of the last hour. Numbers, octal addresses, refused addresses, scales, alarms and lost connections were checked against simulators of five protocols. |
| Next | Read one hardware PLC and compare each displayed bit with the vendor's online monitor. Read Sysmac through its own OPC UA server; so far only a simulator with node IDs from user examples was read. Read a generated signal page from a hardware PLC, and keep the receipt of `npm run compare`. Writing to a PLC is out of scope. |

## Next brands

Status per HMI editor installed on the development machine ([hmi-agent-multibrand.md](docs/operations/hmi-agent-multibrand.md)).

| Brand / software | Status | Reason |
| --- | --- | --- |
| Haiwell SCADA 3.50.1.19 | Read, generate CP2E exports, manual display import | No unattended native authoring or verified runtime |
| Omron NB-Designer 1.61 | Read (`.nbp` then `.whe`) | [Offline source kit](docs/operations/omron-nb-offline.md); native authoring and simulation on hold |
| Omron CX-Designer | Not examined | No sample project found |
| Siemens WinCC (TIA Portal V20) | Not examined | No sample project found. vaveinn/TIA-HMI-MCP covers WinCC Unified on TIA V21 only and has no license ([security review](outputs/security-review-tia-hmi-mcp.md)) |
| Kinco DTools 4.4 / DToolsPro 1.7 | Refused | `.dpj` starts with `KINCOEN` and is encrypted |
| Delta DOPSoft 4.00.16 | Refused | `.dpa` is binary |
| Mitsubishi GT Designer3 | Refused | `.GTX` is binary |

No empty adapter is added for a brand before a real project can be read.

## Router: only once a second writable vendor exists

The default server hosts both screen readers. Weintek is the only native writer and requires its own explicit authorization. A cross-vendor write router is deferred until a second writer meets the same evidence requirements.

## PLC ↔ HMI link through the shared signal map

| Item | Status |
| --- | --- |
| [`examples/conveyor/signals.csv`](examples/conveyor/signals.csv) maps each conveyor HMI tag to the addresses used in the multi-plc-agent demos | **Done** for 8 of 9 PLC tools; the GX Works2 column is empty (no text source), the Haiwell Happy column is partial (read from the recording) |
| Bind the Haiwell HMI tags to a PLC instead of internal variables | **Planned**. Needs path A first. No PLC, serial, cloud or device network is connected today |
| E-stop on the HMI | Status display only, never a safety function ([conveyor-signals.md](docs/conveyor-signals.md)) |

### Planned bindings: DIADesigner SV3 and TwinCAT CX7000

The sibling [multi-plc-agent roadmap](https://github.com/Wayan123/multi-plc-agent/blob/main/ROADMAP.md) covers PLC engineering. This project does not compile those PLC projects or duplicate their ladder logic.

After agent-generated projects have native build and read-back evidence, introduce reviewed logical signal bindings to canonical PLC manifests, following the ownership/pinning pattern documented in [the Omron integration](docs/operations/omron-examples.md). Do not copy the existing Omron-specific checker unchanged: its model/example sets are fixed. Preserve exact target identity, types, units, polarity and read-only access; missing source evidence remains missing rather than receiving guessed addresses or placeholder hashes.

No new bindings or adapters are implemented for these targets yet. Existing conveyor mappings remain unchanged: `delta_wplsoft` describes DVP-SS2, not SV3. A Delta PLC backend does not make DOPSoft writable; a Beckhoff PLC backend does not establish TwinCAT HMI support. Native HMI creation, PLC communication, simulator operation and physical hardware verification remain separate acceptance gates.


## Optional

| Target | Note |
| --- | --- |
| Factory I/O simulation of the conveyor | Not tested. Requires an appropriately licensed installation with Web API support. |
