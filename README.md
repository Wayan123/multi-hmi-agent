# multi-hmi-agent

[Bahasa Indonesia](README.id.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Show PLC values on a read-only web page, inspect HMI screens through the Model Context Protocol (MCP), generate a Haiwell offline export candidate or build a Weintek trainer on Windows. The default MCP server cannot control an editor. None of the MCP servers connects to a physical PLC or HMI.

| Editor | What works offline | Limits |
| --- | --- | --- |
| Weintek EasyBuilder Pro | Create a cMT3071 project from blank, edit selected objects on a copy, compile with fonts, reopen and verify saved properties, run local simulation | Attended, English 6.10.01.371s only. [Native evidence](docs/operations/weintek-offline.md) |
| Haiwell SCADA | [Import eight greenhouse displays or six CP2E lamps](examples/haiwell/README.md), inspect layouts and [generate CP2E exports](#haiwell-cp2e) | Manual import reported by the operator. No automatic import, verified simulation or live data. |
| Omron NB-Designer | Inspect `.nbp` / `.whe` screens and check layouts | [Source kit](docs/operations/omron-nb-offline.md), not a compiled NB project |

Kinco, Delta DOPSoft and Mitsubishi GT Designer3 formats are not supported. This is an early release (0.x), so tools and options can still change. A working simulation is not proof of safe machine behavior.

**Node-RED:** [One web HMI for seven PLCs](examples/nodered/multi-plc/README.md) (Siemens, two Omron families, Mitsubishi, Delta, CODESYS and Beckhoff). It reads only. You can also [show your own signals](examples/nodered/multi-plc/README.md#show-your-own-signals) from a CSV list, by command or with the MCP tool `nodered_build_flows`. It can show them in real units, hide values that the PLC marks as not valid, raise alarms for limits and failed sensors, and show trends of the last hour. It was checked against a CODESYS Control Win runtime, a TwinCAT usermode runtime and the included simulators, not against PLC hardware.

To try it without a PLC, install Node.js 22.9 or later and run this in `examples/nodered/multi-plc`. Then open <http://127.0.0.1:1880/dashboard/lines>.

```sh
npm ci --ignore-scripts
npm run demo
```

[![Node-RED dashboard with seven simulated PLC lines](examples/nodered/multi-plc/lines.png)](examples/nodered/multi-plc/README.md)

**Omron + Weintek:** [Preview the CP2E six-lamp replay](docs/operations/weintek-offline.md#cp2e-six-lamp-replay) from a local PLC example. Check the archived viewer trace against the ladder model without opening the editor. These indicators display simulated commands, not physical feedback.

## Quick start

From this checkout with Python 3.10+, start **one** stdio server per MCP client entry. Set the working directory to the checkout root. No package installation is needed to inspect the tool list or preview the tank project.

| Use | Command | First MCP call |
| --- | --- | --- |
| Read and check screens | `python -m hmi_agent` | `hmi_list_backends` with `{}` |
| Build a Node-RED page from a signal list | `python -m hmi_agent --nodered-output <existing folder>` | `nodered_build_flows` with `{"lists": {"delta": "signals.csv"}}` |
| Preview a Weintek trainer | `python -m hmi_agent.weintek_writer --process` | `weintek_preview_process` with `{}` |

The servers use MCP `2025-06-18` over stdio. They wait for JSON-RPC input, not a browser connection. For an installed CLI, `python -m pip install .` exposes `multi-hmi-agent`, `haiwell-export` and `weintek-writer`. On Ubuntu 22.04, install in a virtual environment: the system `pip` 22.0.2 otherwise installs an empty package named `UNKNOWN`. Optional extras: `.[render]` for PNG output and Haiwell export (Python 3.11+ and Pillow 13+) or `.[weintek]` for Windows automation. Vendor software is not included.

The reader also provides `hmi_read_project`, `hmi_check_layout` and three Weintek tools for the six-lamp reference plan, lamp observations and trace checks. These tools do not read proprietary Weintek binaries. Without `--nodered-output`, `nodered_build_flows` only checks the lists. It needs Node.js 22.9 or later and this checkout.

## Haiwell CP2E

**To try a screen without Python or MCP**, [follow the illustrated PC import guide](examples/haiwell/README.md). Save a new local `.hwdev` project first, then right-click **Display → Import** in the project tree. The **Save As** dialog does not list `.hwExport` files.

**To regenerate the 1920×1080 lamp display**, add `--pc-display` to both launches below. This profile exports `Main_display.hwExport` with six internal indicators and no task. Omit the flag for the separate 1024×480 replay.

Start `python -m hmi_agent.haiwell_writer --cp2e-source <absolute-example-directory>` with the [reviewed ping-pong example](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/cp2e-e20dr-a-six-lamps-ping-pong). Call `haiwell_preview_cp2e` with `{}`. Check the six CIO labels, internal `$Sim` bindings and task period. For one export, launch with `--allow-write --root <existing-absolute-workspace>` outside the PLC example. Preview again, then call `haiwell_export_cp2e` with `{}`. A failed export consumes the attempt.

For the replay, the writer checks seven read bindings and returns file hashes. `tags.csv` documents eight internal tags. `preview-lamp03.svg` illustrates lamp 03, not a screenshot. The separate `replay.task.js` needs a 100 ms cyclic task; it is **not scheduled** by the XML. Run `node --test tests/haiwell_replay.test.cjs` for the 51-step offline check. This does not verify the replay in the Haiwell interpreter.

## Four-window tank example

![Weintek tank trainer: recipe changes, trend and alarm acknowledgement](docs/demo/weintek-tank.gif)

*Step captures from an MCP-controlled EasyBuilder Pro offline simulation, not continuous video. No PLC or physical panel was connected.*

Ask the MCP client: **Preview the local Weintek tank trainer. Show the window routes, alarm threshold and recipe levels without opening the editor.**

The trainer links Overview, Alarms, Trend and Recipes to one local level. Applying a recipe changes the level to 20%, 50% or 80%. Above 70% the alarm stays active even after acknowledgement until the level falls. The trend samples once per second.

Native authoring is opt-in. Use an approved Windows workspace, normal privileges, a 1920×1080 desktop at 100% scale and the [attended procedure](skills/weintek-easybuilder-pro/SKILL.md). Leave the PC untouched for at least ten seconds before launch and throughout the run. A matching preview is required in the authorized session. Do not repeat a failed write automatically.

**Shutdown warning:** the simulation editor can exit with 10 and its runtime with 62097 even when the viewer exits with 0. [What was measured](outputs/weintek-exit-evidence.md). Engineering crashes are failures, not successful builds.

## Research and related examples

- [Weintek tank: recipes, trend and alarms](outputs/weintek-process-trainer.md)
- [Omron read-only bindings](examples/omron/README.md)
- [Native probe evidence and blocker](docs/operations/haiwell-native-probe.md)
- [Runner verification](docs/operations/haiwell-runner-verification.md)
- [Path A: seed and import steps](docs/operations/haiwell-path-a-import.md)
- [Multi-brand HMI agent: how it works, check rules, brand support](docs/operations/hmi-agent-multibrand.md)
- [Security review of TIA-HMI-MCP](outputs/security-review-tia-hmi-mcp.md)
- [Conveyor signal map HMI ↔ PLC](docs/conveyor-signals.md)
- [Roadmap](ROADMAP.md) and [Changelog](CHANGELOG.md)

<details>
<summary>Haiwell: diagnostic runner and export workflow</summary>

### Why the agent does not drive the Haiwell editor

`Scada.Develop.exe` requests Administrator privileges. The normal agent refused inspection at a lower integrity level. Even with equal privileges, the operator's UI Automation run on 3.50.1.19 found 44 panes, two windows and no actionable control. [Native discovery research](outputs/haiwell-native-access.md) explains why the following checks are separate from authoring.

### Check the English start page without clicking

1. Leave exactly one fresh 3.50.1.19 editor open, restored or maximized, on the empty start page. No project, modal dialog or other user input. Review the script and verify its hash against your reviewed copy. In a fresh **Windows PowerShell 5.1** opened by the operator at the editor's privilege level, run `.\tools\haiwell\Inspect-HaiwellEditor.ps1 -StartPage` from this checkout. Close that shell afterwards. This pins the single PID and start time automatically, then checks the image, session, desktop, window and title. Do not use an administrator MCP or change policy.
2. The `native` result contains only counts and known labels from standard menus and MSAA. Exit 0 means labels observed, 5 means no known labels; neither proves invocation. `errors` or `truncated` indicate partial coverage. Limits: 500 HWNDs, 500 accessibility nodes, depth 6, 15 seconds between checks; synchronous providers may hang.
3. Optionally crop **only** the menu row into a trusted local PNG (12–128 px high, at least 6:1, at most 4096 px wide and 512 KiB). In ordinary Windows PowerShell run `.\tools\haiwell\Read-HaiwellMenu.ps1 -MenuPng 'C:\work\menu.png'`. Requires Windows English OCR. It reads no screen and only returns known `ocr` labels. Exit 5 means none recognized; 6 means invalid input or unavailable/failed OCR.
4. Pass either JSON object, or both keys together, to `haiwell_assess_start_page` on the default stdio server. Do not pass the UIA report, file paths, screenshots or error objects. Agreement compares supplied labels, not session identity, click targets or write permission.

### Attended menu test (not an MCP command)

Review `tools/haiwell/Test-HaiwellProjectMenu.ps1` and the adjacent inspector in a trusted checkout. Use a fresh Windows PowerShell 5.1 at the editor's integrity level, a single blank English 3.50.1.19 start page and no open project. Run `.\tools\haiwell\Test-HaiwellProjectMenu.ps1` to preview the Project selector. For an explicitly authorized run use **one** mode: `-Mode OpenMenu` to open Project and inspect the submenu, or `-Mode OpenDialog` to continue to New project. Start each run from the blank page in a new shell.

At `2/4`, click a blank part of the Haiwell title bar once within 45 seconds, then stop using the PC until the result. The runner does not raise windows. It requires two seconds of idle time, an exact owner, sibling menus and a unique enabled MSAA target. It never confirms the dialog. Check the returned code before dismissing the menu or selecting **Cancel** yourself. On failure inspect the actual UI; do not retry a possibly completed action. A synchronous provider can hang. No coordinates, key injection, project writes or device commands are available.

### Attended offline PC project

From the same blank English start page, review `tools/haiwell/New-HaiwellOfflinePC.ps1` and its two pinned dependencies above. Use a fresh Windows PowerShell 5.1 process for each run. **All modes open the dialog.** At `2/4`, focus the editor once as above, then leave the PC alone until the JSON result. The tool accepts no file path, arbitrary command or connection settings.

- `-Mode Inspect` (default): return filtered control roles and labels. No field edits.
- `-Mode Configure`: select PC, 1920x1080, angle 0 and set `CP2E_Ping_Pong_Offline`. Require LAN access already off. Read the fields back and stop before OK.
- `-Mode Create` is experimental. Only with authorization to create this disposable project, repeat the readback before one OK attempt. Exit 7 requires operator review, **not a retry**. An earlier automatic confirmation was followed by an incorrect B7H profile. A matching dialog or temporary filename is not proof of creation.

**Verified route:** use `Configure`, visually check all five values, then confirm New project yourself. Review **Font replacement** if shown. Do not install fonts or approve global changes. Cancel **Add device** if shown. Check **Project profile** for `CP2E_Ping_Pong_Offline`, PC, 1920×1080, local only and no devices. Haiwell may write temporary state. The runner never chooses a device, connects, saves, overwrites, compiles or simulates.

This is a local operator tool outside MCP. A verified dialog profile is not a saved or reopened project.

## Path A

- `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` — 100 ms task script, conveyor state machine.
- `examples/haiwell/Haiwell_Conveyor_Test/tags.csv` — 13 internal tags.
- `tools/haiwell/hwexport.py` — read-only `.hwExport` reader: `python3 tools/haiwell/hwexport.py file.hwExport`.

The conveyor still needs a [seed export](docs/operations/haiwell-path-a-import.md). None of the 80 shipped screens show how the editor exports variable groups or tasks. The CP2E candidate does not establish those requirements.

## One-shot inspection runner

File: [`tools/haiwell/Inspect-HaiwellEditor.ps1`](tools/haiwell/Inspect-HaiwellEditor.ps1).

- Checks the PID, the process start time (to reject a reused PID), the Haiwell executable in its standard install location, equal privilege and the Default desktop.
- Reads the control tree and pattern list only; no Invoke, click, typing, opening/saving projects, compile or simulator.
- Does not self-elevate, open ports/pipes/services, change registry/UAC, install dependencies, write files or accept arbitrary commands or executable paths.
- JSON goes to stdout only. Saving the report through a pipeline is the user's explicit choice.
- Does not record ValuePattern, document content, screenshots, passwords or text input. Accessible names of windows/menus/trees can still contain project information; **review privacy before sharing a report**.
- Traversal limit 500 controls, depth 6, a 15 s check between calls. A hanging UIA provider can exceed the limit because a synchronous call cannot be interrupted by the between-call deadline. Stop the probe process yourself if it hangs; do not kill the editor or other processes.
- `INSPECTION_COMPLETE` means controls were observed, not that create/compile/simulation succeeded. `coverage.truncated=true` means the result is incomplete.

### Running it manually

Read the script before running it. Do not create a permanent administrator endpoint and do not lower the system execution policy. Use a new Windows PowerShell you open yourself as Administrator, only for this probe; the agent does not trigger UAC.

The editor from the first probe (PID `39016`) is closed. Open Haiwell SCADA yourself (UAC asks for permission because of the `requireAdministrator` manifest), then get the new PID and start ticks with the identification command below. Do not reuse the old identity.

In the Administrator shell, identify the freshly opened test editor (read-only):

```powershell
Get-Process -Name Scada.Develop | Select-Object Id, MainWindowTitle,
  @{Name='StartUtcTicks';Expression={$_.StartTime.ToUniversalTime().Ticks.ToString()}}
```

Then replace `<PID>` and `<TICKS>` with those values:

```powershell
Set-Location '<folder of this checkout>'
.\tools\haiwell\Inspect-HaiwellEditor.ps1 `
  -TargetProcessId <PID> `
  -ExpectedStartUtcTicks <TICKS> |
  Out-File -Encoding utf8 .\outputs\haiwell-editor-inspection.json
$LASTEXITCODE
```

No `-ExecutionPolicy Bypass`. If machine policy blocks the script, do not change the policy without separate permission. Pick the right test editor, never a production project instance.

When done, close the Administrator shell. Review the local JSON before sharing it. Report that the runner was run so controls, import and isolation can be evaluated before the next native write.

### Exit status

| Exit | Meaning |
| --- | --- |
| 0 | Inspection found actionable controls; check coverage |
| 2 | Runner and editor privilege differ |
| 3 | Process gone, not an allowed executable, or start time differs |
| 4 | Target desktop/window not available |
| 5 | No actionable controls observed |
| 6 | Probe failed; no raw exception is returned because it may contain private data |

</details>

## Tests

Install the graphics extra with `python -m pip install ".[render]"` for the NB trainer tests. Use DejaVu Sans regular and bold on Linux, or Arial on Windows.

The runner tests need Windows PowerShell (skipped when it is absent); no elevation is needed. The inspector and adapter tests read vendor files from the local Haiwell, Omron and Delta installations (skipped when not installed). The conveyor test needs Node 18+.

```bash
python3 -m unittest discover -s tests -v
node --test tests/*.test.cjs
```

On Windows use `python` instead of `python3`. The conveyor test runs the same task script text that will be pasted into the editor, not a copy. It proves the logic, **not** that the Haiwell interpreter accepts the script; that is proven only after compiling in the editor.

The Node-RED example has its own suite: run `npm ci --ignore-scripts` and `npm test` in `examples/nodered/multi-plc`.

`scripts/instabox-ci.sh` runs the Linux half of CI for one commit on your own [instabox](https://instabox.sh) sandbox. Windows checks still need GitHub Actions or a Windows computer.

CI runs both suites on Ubuntu and Windows with Python 3.11 and 3.13. It checks core MCP support separately on Python 3.10. Tests requiring vendor files skip when those files are absent. On WSL, use a Windows drive for PowerShell tests if your policy rejects scripts from UNC paths. Do not weaken the policy.

## Safety and publication limits

Keep project files, captures, memory dumps and raw receipts private. The conveyor E-stop is a simulated status, not a safety function. Do not distribute vendor binaries, help files or customer data. See [SECURITY.md](SECURITY.md) and the [changelog](CHANGELOG.md).

## Related

[multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) owns PLC logic and verified signal addresses. The [conveyor mapping](examples/conveyor/signals.csv) and [signal notes](docs/conveyor-signals.md) are offline examples, not permission to write to a controller.

## License

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE).
