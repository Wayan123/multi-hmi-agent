# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-28

Pages built from a signal list now show trends, and a new command compares them with your PLC software. Both were checked with simulators only, not with PLC hardware or a real online monitor.

### Before you update
- **Build your signal pages again to get trends.** An old page still runs, with its alarms, but without trends. Run `node signals.mjs` with a new file name and change `HMI_FLOWS` in `.env`. Saved alarms and events are kept.
- Your signal lists need no change. `npm run compare` also works with a page built by 0.3.0.

The Lines page, the screen inspection, and the Weintek and Haiwell tools did not change.

### Added
- [Trends](examples/nodered/multi-plc/README.md#trends): a page with the last 10 minutes or hour of up to four signals and their alarm limits. Each point covers 5 s, from the lowest to the highest value, so short peaks stay visible. Lost or invalid data is a gap.
- **Save as CSV** on the Trends page. In regions where Windows uses a decimal comma, such as Indonesia, tick **Decimal comma** so that Excel reads the columns.
- `GET /api/trends` returns the same points as JSON or CSV.
- [Compare with the PLC software](examples/nodered/multi-plc/README.md#compare-with-the-plc-software): `npm run compare` asks for the values that the online monitor shows, compares them with the HMI, and names the usual causes of a difference, such as swapped words or a wrong sign. It can write a receipt. It reads the HMI only.

### Known issues
- The trend history is kept in memory. It starts again when the HMI restarts, and it is not a record for quality or audits.
- A peak between two readings (0.5 s) is not seen.
- The known issues of 0.3.0 still apply.

## [0.3.0] - 2026-12-28

Pages built from a signal list now raise alarms for failed sensors, a lost PLC and your own limits. They were checked with simulators only, not with PLC hardware. Do not use them for safety functions.

### Before you update
- **Build your signal pages again to get alarms.** An old page still runs and shows the same values, but it has no alarms. Run `node signals.mjs` with a new file name and change `HMI_FLOWS` in `.env`.
- **Expect alarms without changing your list.** A signal with a raw range or a `valid_signal` has them after the build. Write `off` in the new column `alarm` for an input without a sensor.
- **Check your own lists for these column names:** `alarm`, `alarm_low` and `alarm_high`. Version 0.2.0 ignored them. Now a doubtful entry stops the build with a message that names the signal.

Alarms and events saved by the Lines page of 0.2.0 are kept. The screen inspection, and the Weintek and Haiwell tools did not change.

### Added
- [Alarms for signals](examples/nodered/multi-plc/README.md#alarms-for-signals): an Alarms page to acknowledge or shelve alarms, with an event log that survives a restart. A new alarm shows a notice on every page. `GET /api/signals` also returns the alarms and events.
- Alarms for a lost PLC, a raw value far outside its range, a value that is not valid, and a signal with alarms that the PLC refuses.
- Limits in the columns `alarm_low` and `alarm_high`, in the unit that the page shows.
- Signal alarms wait 2 s before they appear and 10 s before they clear, so noise does not repeat them. A lost PLC is reported after 3 s without data.

### Fixed
- A new alarm notice no longer hides the alarms of the notice it replaces. This also applies to the Lines page.

### Known issues
- An analog module that cannot report values far outside its range never raises the range alarm.
- An error bit, where on means a fault, cannot be used as `valid_signal`.
- If a validity bit stays off for longer than 0.5 s during each sensor request, the page still switches between the value and **Not valid**. The request time of a real sensor was not measured.
- The known issues of 0.1.0 still apply.

## [0.2.0] - 2026-12-27

The Node-RED signal page can show values in real units and hide values that are not valid. Both were checked with simulators only, not with PLC hardware.

### Before you update
- **Build your signal pages again.** A page keeps the code of the version that built it. An old page still runs, but it has none of the changes below. Run `node signals.mjs` with a new file name and change `HMI_FLOWS` in `.env`.
- **Do not use the newer analog lists of multi-plc-agent with a page built by 0.1.0.** Their `unit` is the unit after scaling, and 0.1.0 ignores the scale. It shows 5 V as 3000 V.
- **Check your own lists for these column names:** `factor`, `offset`, `raw_min`, `raw_max`, `value_min`, `value_max` and `valid_signal`. Version 0.1.0 ignored them. Now they change the page, and an incomplete or doubtful entry stops the build with a message that names the signal.

A list without these columns works as before. The Lines page, the screen inspection, and the Weintek and Haiwell tools did not change.

### Added
- [Real units](examples/nodered/multi-plc/README.md#show-values-in-real-units): scale a value with a factor and offset, or with a raw and value range. The raw value stays visible, and a raw value outside its range is marked. In `GET /api/signals`, `value` is then the scaled value and `raw` is the PLC value.
- [Values that are not valid](examples/nodered/multi-plc/README.md#hide-values-that-are-not-valid): name the validity bit of a value in the column `valid_signal`. The page shows the value only while the bit is on. A broken 4–20 mA channel then shows **Not valid** instead of 4 mA.
- A validity bit that is off for only one update keeps the last valid value, because some ladders turn it off during every request to a healthy sensor. A real failure shows one update (0.5 s) later.

### Known issues
- A raw value outside its range is only marked. It does not raise an alarm.
- An error bit, where on means a fault, cannot be used as `valid_signal`.
- If a validity bit stays off for longer than 0.5 s during each sensor request, the page still switches between the value and **Not valid**. The request time of a real sensor was not measured.
- The known issues of 0.1.0 still apply.

## [0.1.0] - 2026-12-27

First release. It has a read-only web HMI for seven PLCs, an MCP server that inspects HMI screens, and separate tools that build Haiwell and Weintek projects. No part has been tested with PLC hardware or a physical HMI panel.

### Web HMI (Node-RED)
- [One dashboard for seven PLCs](examples/nodered/multi-plc/README.md): Siemens S7-1200, Omron CP1H and NX102, Mitsubishi FX3U, Delta DVP-SS2, CODESYS and Beckhoff TwinCAT 3. It reads S7comm, FINS, MC protocol, Modbus TCP and OPC UA. It cannot write to a PLC.
- It shows why a line is stopped and what to do next, manages alarms, and hides values that are older than 3 s.
- PLC simulators are included, so you can try it with `npm run demo`.
- [Your own signals](examples/nodered/multi-plc/README.md#show-your-own-signals): build a page from a CSV list, with `node signals.mjs` or the MCP tool `nodered_build_flows`. The MCP server writes a file only when started with `--nodered-output`, and never replaces one.
- If the PLC refuses an address, the page names it and shows the reason. The other values stay visible.
- Encrypted OPC UA login for CODESYS, Sysmac and TwinCAT. The password is sent only to a PLC whose certificate matches the thumbprint you set.
- Checked against a CODESYS Control Win runtime and a TwinCAT usermode runtime with TF6100. The other five PLCs were checked with simulators only.

### Screen inspection (MCP)
- `python -m hmi_agent` starts a read-only server without dependencies. It reads Haiwell `.hwExport` and Omron NB-Designer `.nbp` and `.whe` screens.
- `hmi_check_layout` reports overlaps, small touch targets, missing bindings and other layout problems, each with a fix. A project it cannot check fails instead of passing. Items of unknown types are listed in `unclassified_items`.
- Wireframe previews of a screen as SVG, or as PNG with the `render` extra.
- Encrypted or binary Kinco, Delta DOPSoft and Mitsubishi GT Designer3 projects are refused with the reason.

### Weintek EasyBuilder Pro
- A separate, attended writer for cMT3071 projects: create from blank, edit objects on a copy, compile, reopen, compare the saved properties and run the local simulation. It works only with the English version 6.10.01.371s.
- A [four-window tank example](outputs/weintek-process-trainer.md) with recipes, a trend and an alarm.
- A [replay of six Omron CP2E lamps](docs/operations/weintek-offline.md#cp2e-six-lamp-replay). The simulation matched the PLC scan model in all 51 steps.

### Haiwell SCADA
- [Eight greenhouse displays and a six-lamp display](examples/haiwell/README.md) to import by hand. The operator reported a successful import.
- `haiwell-export` creates an offline package with CP2E lamps, after a preview.
- Attended PowerShell tools that inspect the editor and fill in the settings of an offline PC project. They are not available through MCP.

### Omron NB-Designer
- An [offline source kit](docs/operations/omron-nb-offline.md) for a trainer. It is not a compiled project.

### Shared signals
- [`examples/conveyor/signals.csv`](examples/conveyor/signals.csv) maps the HMI tags of a conveyor to the addresses in 8 of 9 PLC tools of [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent). [How to read it](docs/conveyor-signals.md).

### Known issues
- After a complete Weintek simulation, the editor can still exit with 10 and the runtime with 62097. The tool reports this as a warning. Engineering crashes happen sometimes and count as failures.
- The Haiwell editor runs as Administrator and shows no usable controls to automation, so the agent cannot build a project in it. The [conveyor example](docs/operations/haiwell-path-a-import.md) waits for a seed export from the editor.
- `npm audit` reports issues inside Node-RED 5.0.12, the latest version. [Which parts are affected](examples/nodered/multi-plc/README.md#limits).

[Unreleased]: https://github.com/Wayan123/multi-hmi-agent/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/Wayan123/multi-hmi-agent/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Wayan123/multi-hmi-agent/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Wayan123/multi-hmi-agent/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Wayan123/multi-hmi-agent/releases/tag/v0.1.0
