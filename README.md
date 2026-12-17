# multi-hmi-agent

[Bahasa Indonesia](README.id.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Inspect HMI screens through the Model Context Protocol (MCP), or use a separate Windows writer to build and test a Weintek training project. The default server cannot control an editor. Neither server connects to a physical PLC or HMI.

| Editor | What works offline | Limits |
| --- | --- | --- |
| Weintek EasyBuilder Pro | Create a cMT3071 project from blank, edit selected objects on a copy, compile with fonts, reopen and verify saved properties, run local simulation | Attended, English 6.10.01.371s only. [Native evidence](docs/operations/weintek-offline.md) |
| Haiwell SCADA | Read `.hwExport` screens, check layouts and render wireframes | [Native authoring on hold](docs/operations/haiwell-native-probe.md) |
| Omron NB-Designer | Inspect `.nbp` / `.whe` screens and check layouts | [Source kit](docs/operations/omron-nb-offline.md), not a compiled NB project |

Kinco, Delta DOPSoft and Mitsubishi GT Designer3 formats are not supported. This is pre-release software. A working simulation is not proof of safe machine behavior.

**Omron + Weintek:** [Preview the CP2E six-lamp replay](docs/operations/weintek-offline.md#cp2e-six-lamp-replay) from a local PLC example. Check the archived viewer trace against the ladder model without opening the editor. These indicators display simulated commands, not physical feedback.

## Quick start

From this checkout with Python 3.10+, start **one** stdio server per MCP client entry. Set the working directory to the checkout root. No package installation is needed to inspect the tool list or preview the tank project.

| Use | Command | First MCP call |
| --- | --- | --- |
| Read and check screens | `python -m hmi_agent` | `hmi_list_backends` with `{}` |
| Preview a Weintek trainer | `python -m hmi_agent.weintek_writer --process` | `weintek_preview_process` with `{}` |

Both use MCP `2025-06-18` over stdio. They wait for JSON-RPC input, not a browser connection. For an installed CLI, `python -m pip install .` exposes `multi-hmi-agent` and `weintek-writer`. Optional extras: `.[render]` for PNG output (Python 3.11+ and Pillow 13+) or `.[weintek]` for the Windows automation dependencies. Vendor software is not included.

The reader also provides `hmi_read_project`, `hmi_check_layout` and three Weintek tools for the six-lamp reference plan, lamp observations and trace checks. These tools do not read proprietary Weintek binaries.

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

The manifest of `Scada.Develop.exe` requests `requireAdministrator`, so the editor always runs at High integrity while the agent runs at Medium. Windows prevents a Medium process from reading or driving the UI of a High process; UI Automation returns only the root window. The user chose **path A**: the agent produces files, and the user imports and runs them in the editor. The inspection runner below stays available as an optional diagnostic; it is not a required part of path A.

## Path A

- `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` — 100 ms task script, conveyor state machine.
- `examples/haiwell/Haiwell_Conveyor_Test/tags.csv` — 13 internal tags.
- `tools/haiwell/hwexport.py` — read-only `.hwExport` reader: `python3 tools/haiwell/hwexport.py file.hwExport`.

A `.hwExport` generator is deliberately not built yet. None of the 80 files shipped with Haiwell contain a variable group or a task, so their required fields are unknown. The seed steps in [haiwell-path-a-import.md](docs/operations/haiwell-path-a-import.md) give a real example from your editor.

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

CI runs both suites on Ubuntu and Windows with Python 3.11 and 3.13. It checks core MCP support separately on Python 3.10. Tests requiring vendor files skip when those files are absent. On WSL, use a Windows drive for PowerShell tests if your policy rejects scripts from UNC paths. Do not weaken the policy.

## Safety and publication limits

Keep project files, captures, memory dumps and raw receipts private. The conveyor E-stop is a simulated status, not a safety function. Do not distribute vendor binaries, help files or customer data. See [SECURITY.md](SECURITY.md) and the [changelog](CHANGELOG.md).

## Related

[multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) owns PLC logic and verified signal addresses. The [conveyor mapping](examples/conveyor/signals.csv) and [signal notes](docs/conveyor-signals.md) are offline examples, not permission to write to a controller.

## License

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE).
