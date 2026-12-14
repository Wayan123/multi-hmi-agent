# NB7W offline trainer: source kit

**Not an NB project.** This kit contains original importable graphics and C macro source for a synthetic CP2E-E20DR-A display. The project, compiler and simulator have not been accepted. No device, serial link or PLC program change is needed. Never load this replay into a live HMI.

## Windows boundary, 2026-12-13

The installed NB-Designer_v1.610 package reports 1.61.0807. Windows UI Automation was available to a non-elevated process on the default desktop. There was no running NB editor or simulator. Starting a fresh `NB-Designer.exe` returned **WinError 740** before any window could be inspected. No process remained. The earlier inference that NB needs no administrator does not apply on this machine. The installed Omron [V106 manual](https://files.omron.eu/downloads/latest/manual/en/v106_nb-designer_software_operation_manual_en.pdf), V106-E1-25 §2-3, calls for administrator rights outside XP and warns that the last project may reopen. Do not change UAC, run the agent elevated or attach to a personal project. Use a separately approved, isolated test session for native work. Do not use the keyboard or mouse during agent GUI control. Stop on operator input, a second session, or unknown dialogs.

No `.nbp` or `.whe` was authored in this run. Compiler errors and warnings are unknown. Save/reopen, property inspection, native timing, restart, and Offline test are unverified. No write command was added to the read-only MCP. A bitmap, C compiler or synthetic XML test is not an NB-Designer acceptance test.

## Diagnosing the native window without sending input

From the HMI-AI checkout, run in **ordinary Windows PowerShell**. The first call only checks installation, session and process metadata. A PID is not by itself authorization to inspect a project. The second call is for an operator-confirmed, blank NB-Designer test session only.

```powershell
$probe = '.\tools\omron\Inspect-OmronNB.ps1'
$r = & $probe | ConvertFrom-Json
$r
if ($r.code -eq 'INSTANCE_IDENTIFIED') {
    & $probe -TargetProcessId $r.processId -ExpectedStartUtcTicks $r.startUtcTicks
}
```

The output deliberately excludes raw window titles, arbitrary UI text, file paths and screenshots. The script does not open NB-Designer or invoke controls. Never weaken execution policy, change UAC, or run a privileged agent to make this test pass.

- `TARGET_NOT_RUNNING` (3) means the process is not visible in that inventory. Compare `runnerSession`, `editorCount` and `installedAtExpectedPath` from the actual Windows desktop. A terminal window mentioning NB-Designer does not qualify. Multiple editors, wrong images and reused PIDs are rejected.
- `PRIVILEGE_MISMATCH` or `STANDARD_INTEGRITY_REQUIRED` (2) stops before UIA. Both processes must run at medium integrity. A separate session, non-default desktop or ambiguous window set also blocks inspection (4).
- The operator-opened NB-Designer 1.61.0807 process was in the same session with one visible window, but its integrity RID was 12288 (High) versus 8192 (Medium) for the runner. PowerShell's `Process.Path` was empty. The Windows limited-information image query matched the installed executable. If that query fails, the probe reports `TARGET_IDENTITY_UNAVAILABLE` (6), not an image mismatch. Neither outcome authorizes interaction.
- `CONTROL_INVENTORY_ONLY` (0) lists counts of enabled visible English controls supporting Invoke or ExpandCollapse, not validated selectors or successful actions. No recognized controls or an incomplete traversal (5) requires a new review, not a coordinate fallback. Unavailable metadata or provider failures (6) are inconclusive.

The approved next probe requires an isolated project-free instance. Verify one unique editor menu and its accessible action at a time, confirm the new project dialog and exact PT model, then observe the lamp property form. Do not automate save, compile or Offline test based only on these names. No UIA selector has been established yet. See [Microsoft UI Automation security](https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-security-overview). [Omron V464 §4-1](https://files.omron.eu/downloads/latest/manual/en/v464_how_to_re-use_project_pages_and_macros_practice_guide_en.pdf?v=1) documents copying screens and macros **between projects in the editor** for its listed models, not a headless compiler or a way to create the first NB7W-TW00B-V1 project. V106 §4-1 does not list project authoring or compilation among NBManager operations.

## Prepare

From the checkout, use Python 3.11+, the `render` extra and regular/bold DejaVu Sans (Arial on Windows):

```sh
python3 -m tools.omron.nb_trainer prepare .work/NB_Trial01
```

Create the parent `.work` first if needed. Use a new output directory. No existing directory will be overwritten. This generates `probe.c`, `replay.c`, `layout.json`, `replay.json`, a static background and state graphics. `preview.png` is a composite for review, not a background to import. `layout.json` is a placement list for the editor, not a vendor import format.

The data under `examples/omron/nb-trainer/replay.json` records a pinned PLC source SHA-256. It contains display masks derived from the multi-plc-agent teaching scan model, not a copy of the PLC program. For a reviewed refresh, verify `program.json` against the example's `verification.json`, feed all section rungs to `examples/omron/offline.py` Machine for 701 successive 100 ms scans without inputs, and record changes in word 100 including the initial zero. Append two further observed dark samples. Intervals are intentionally normalized to one second for display; they do not represent measured relay timings.

## Native procedure still to validate

1. On an isolated test desktop, use a new device-free **NB7W-TW00B-V1**, 800 × 480, with a base window named `SIMULATION`. Do not reuse a production project. Confirm local LB100–108 and LW200 are free. The probe uses the same local scratch range as the full replay. Omit all PLC devices, transfers, pass-through and online testing.
2. Use `background.png` at (0,0), behind objects, without scaling. The dark field isolates the active lamp, aligned with the physical left-to-right order. Large numerals and text ON/OFF distinguish states without relying on color. The amber SIMULATION field distinguishes local data from equipment status. The lower row separates validity from completion. The background by itself contains no state data.
3. Start with `Lamp01` only. Import the `lamp_off.png` and `lamp_on.png` images as states 0 and 1 of a **Bit Lamp**, not a Bit Switch. Set the local read address LB100 with no inversion or blink. Use the exact name and geometry in `layout.json`. Use Omron's macro editor to create a macro and replace its `MacroEntry` definition with `probe.c`, keeping the editor-generated headers. Do not use a variable-table import for C source. Use only one timer: Always, Immediate, Execution Cycle **10** (units of 100 ms), Repeat Count **0**, Timer Function **Execute Macro**. Initialize local LW200 to zero. Save, compile, record actual diagnostics, close and reopen, inspect PT identity and the local address in the editor. Use **Tools → Offline test** only. Expect OFF, ON, OFF and then sustained OFF.
4. Only after the probe passes, create the full version in a fresh project or a separate Save As. Use `replay.c` instead of the probe, never both timers. Add the remaining indicators in `layout.json`. Status graphics are `status_off.png` and `status_on.png`, except Conflict uses `conflict_on.png` for state 1. LB106 marks completion, LB107 marks a locally valid frame, LB108 flags two or more previously active lamps. A dash for Valid means do not interpret the display as a valid all-off reading. Set LW200 to zero locally to restart on the next timer call. It is not a PLC command. Any local reset control must be reviewed separately.
5. Check an initial dark frame, exactly 51 active intervals, all five returns, at least three dark samples at the end, and restart during and after the run. The macro checks the preceding local bit pattern on each timer call. A mismatch invalidates the replay until reset; a stopped timer cannot diagnose itself. Missing observations must be recorded as `null`, not OFF. Do not infer live communication quality from Valid. Keep build logs, project hashes, runtime captures and property checks separate and private.

References: installed V106-E1-25 pp. 3-60 (local memory and bitmap types), 3-85 (Bit Lamp), 3-213–214 (timer), 3-273, 3-277 and 3-288 (macro triggers, direct LB/LW access and 16-bit LB buffer), 3-362 (Offline test).

## Independent checks

```sh
python3 -m tools.omron.nb_trainer verify-project path/to/Probe.nbp --probe
python3 -m tools.omron.nb_trainer verify-project path/to/Trainer.nbp
python3 -m tools.omron.nb_trainer verify-trace observed.json
```

The first two commands check saved indicators through the NB reader and layout checker, not the generated JSON. Use only trusted local projects. These checks do not certify device identity, absence of writes, visual states, inversion, timer bindings, or build success. Review those separately. `observed.json` must be an array of masks sampled once per nominal tick, with lamp 01 in bit 0 and lamp 06 in bit 5. A missing or stale observation is `null`. The expected reference is **not** an observed run. `verify-trace` validates order and count, not wall-clock time.
