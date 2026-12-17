# SixLamp: EasyBuilder Pro offline trainer

Open a **working copy** of `SixLamp.cmtp` in EasyBuilder Pro 6.10.01.371s. Select **Project → Offline Simulation**. Do not use Online Simulation, Download or the standalone network viewer. The editor starts a local child named `cMT Viewer ( Simulation )`. The panel is cMT3071, 800×480, window 10. The active lamp is white; blue is inactive. Start a fresh simulation with LW200 at zero. The macro waits five one-second ticks, visits 01→06→01 five times, then clears all six local bits and stops advancing. It does not repeat automatically.

## CP2E six-lamp replay

Use the five-return `cp2e-e20dr-a-six-lamps-ping-pong` example, not the one-way program. This optional mode needs a reviewed multi-plc-agent checkout with `hmi-contract.json`. It is separate from the seven numbered examples. From the multi-hmi-agent checkout with a sibling multi-plc-agent:

```sh
export CP2E_EXAMPLE="$(cd ../multi-plc-agent/examples/omron/cp2e-e20dr-a-six-lamps-ping-pong && pwd -P)"
python -m hmi_agent.weintek_writer --cp2e-source "$CP2E_EXAMPLE"
```

Call `weintek_preview_cp2e` with `{}` over MCP. Only the local directory supplied at launch is read. No PLC code is imported or executed. Check the CP2E-E20DR-A identity, the six read-only BOOL commands and their order. The only Bit Lamps are local LB100 through LB105, labeled 01 through 06 in both states on window 10. The independent LampCycle macro drives local bits, not PLC coils. No switches or external devices are configured. A source hash mismatch is a hard stop. Review the source, native receipt, scan-model test, signal permissions and new contract digest together before changing the pin. Never regenerate a pin automatically.

To compare the original extracted SixLamp reference archive, run this separately from the stdio session:

```sh
python -m tools.weintek.verify "$SIXLAMP_ARCHIVE" --cp2e-source "$CP2E_EXAMPLE"
python -m unittest discover -s tests -p 'test_weintek_cp2e.py'
```

`SIXLAMP_ARCHIVE` must point to the private folder with the reviewed `evidence.json`, `LampCycle.txt`, `.cmtp` and `.cxob` pair. The verifier checks the receipt pin, both file hashes, macro, lamp order and timestamped viewer observations. An initial dark screen, 51 exclusive lit steps and sustained darkness are required. The viewer has a startup delay. Its timing is checked independently, not aligned scan by scan with the PLC model. The reference simulator autosaved its copy; the archived pair does not prove which bytes ran. Neither this comparison nor the generated layout is a new native run.

**Attended authoring.** Only with separate operator approval, use the same absolute Windows example path with `--allow-write --root <fresh-local-workspace> --preflight`, optionally `--simulate`. Follow the attended rules below. Run `weintek_preflight`, preview again, then `weintek_create_cp2e` once with `{}`. Check both compiler results, reopened properties and macro, source fingerprints, engineering exits and, if enabled, the new viewer trace and three simulation exits. Do not infer physical feedback or PLC connectivity.

**Native evidence (2026-12-17).** On English EasyBuilder Pro 6.10.01.371s at 1920×1080 and 96 DPI, a blank cMT3071 project compiled with zero errors and warnings for both LampCycle and the full build including fonts. The authoring editor exited with code 0. A second editor read back all six lamps, the macro, five trips and the 1000 ms period. The writer stopped at the save prompt. The readback exit code was not captured, and the project hash changed after manual closure.

A separately authorized offline simulation used a copy of the backup matching the original compiled source hash. All 51 lit steps matched the 701-scan PLC model, with 541 viewer samples and 3.037 seconds dark at the end. The viewer, runtime and simulation editor exited with codes 0, 62097 and 10 respectively. This is a simulation pass with shutdown warnings, not a clean single-run writer result.

## Tank trainer (separate `--process` mode)

The writer creates a fresh `process-*/SixLamp.cmtp`. Despite the shared filename, this is a four-window tank simulation, not the lamp project. Use Windows at 100% scaling with the English editor, no other editor or viewer, and no PC activity from ten seconds before the run until release. Use `python -m hmi_agent.weintek_writer --process` to preview without write access. For an approved run add `--root <absolute-local-workspace> --allow-write --simulate`. The exact readback save-prompt permission described below is separate. Send `{}` to `weintek_preflight`, `weintek_preview_process`, then `weintek_create_process` in the same authorized session. A failed write also consumes authorization.

- On Overview, enter a level between 0 and 100%. At 70% no alarm is expected. Above 70%, open Alarms and touch the active row to acknowledge. The event remains in the log after the level drops. Acknowledging does not lower the level.
- On Trend, compare the one-second samples with the numeric level. Historical data comes from local HMI memory, not an external historian.
- On Recipes, select 20, 50 or 80, check that the level has not changed, then press Apply. Only the selected level goes to local LW410. Home returns to Overview without resetting it. LW411 is reserved for acknowledgement.
- Use a fresh simulator state. Nonzero starting values, unexpected history or an unknown rendering can prevent the verification sequence. Do not delete existing operator data. Inspect the receipt and local frames, not just the compiled file.

## SixLamp evidence, 2026-12-14

The attended Windows session used a fresh, standard-user process. No driver was added. UI Automation was combined with scoped visual inspection for Qt ribbons and the canvas. The file picker initially ignored a programmatically assigned name. Refuse overwrite prompts and verify the actual source, not just a field value. On reopening the saved project, each of the six property dialogs showed a non-inverted Bit Lamp on Local HMI LB100–105 with blinking off. The stored LampCycle macro matched the authored text, with Periodical execution at 10 × 100 ms.

The first project compile failed building Bahnschrift. Replacing that font with Arial inside the project allowed full compilation with **Build font files** enabled. The final macro and full project each reported 0 errors and 0 warnings. The editor can auto-save and recompile on simulation. The verified bundle contains the pre-simulation full build; the auto-save backup matched the archived source. The simulator is not asserted to have executed the identical compiled bytes.

A first trace showed the blank loading surface until lamp 02. After adding the startup delay and recompiling, 419 timed observations showed an all-blue baseline, 51 active steps and a final 3.152 seconds all blue. The first active sample occurred 5.862 seconds after viewer detection. The longest sample gap was 156 ms. This is sampled display evidence, not proof of every scan, PLC communication, physical outputs or a deployed HMI.

## Check a local bundle

From the HMI-AI root run `python3 -m tools.weintek.verify <extracted-folder>`. The verifier compares the native files with the supplied evidence hashes, checks the separate macro text, and validates observed lamp metadata and the entire time series. It does not parse proprietary files, establish provenance or start Windows. Preserve the original bundle before editing. `readback.png` is a contact sheet of address fields. `simulator-steps.png` is a selection of actual display crops, not a continuous recording. No vendor executables, fonts, DLLs or manuals are included.

## MCP and skill

Run `python3 -m hmi_agent` over stdio. The protocol revision is 2025-06-18. `weintek_trainer` takes `{}`. Supply the `lamps` array from the receipt to `weintek_inspect_lamps`. For `weintek_check_trace`, pass `samples` as 55 integer masks (initial dark, 51 active steps, three observed dark samples). Use `tools.weintek.verify.sample_trace` on the raw `time_mask` observations first. Never validate a planned trace as though it came from the viewer. `skills/weintek-easybuilder-pro/SKILL.md` describes the attended procedure. The server has no desktop, authoring or PLC authority. No agent is registered globally.

Sources: [Weintek technical research](../../outputs/weintek-offline.md) and [source review](../../outputs/weintek-offline.provenance.md).

## Separate attended writer

Use a trusted Windows Python environment with pywin32 and pywinauto 0.6.9 from the HMI-AI root. The English editor must be installed at `C:\EBpro\EasyBuilder Pro.exe`, maximized on the reference 1920×1080 desktop at 100% scaling. Use normal integrity. Close all editor instances. Do not use the mouse, keyboard or PC until the operator is released. Unrecognized dialogs and layouts stop the operation; do not automate past them.

### Check the desktop before authoring

Leave the PC untouched for at least ten seconds before starting and until the agent releases it. `--preflight` exposes `weintek_preflight` with `{}`. Compare `measured` with `expected_if_different`. The installed file version is 6.10.01; the editor title must independently identify 6.10.01.371s. The profile is a prerequisite, not proof that the ribbon, visible tree or project matches. Do not change scaling or use other windows mid-run.

### Inspect and change a project copy

```powershell
$root = (Resolve-Path .work\weintek).Path
$source = (Resolve-Path (Join-Path $root 'approved\SixLamp.cmtp')).Path
python -m hmi_agent.weintek_writer --project-copy "$source" --root "$root"
```

Select your own trusted, local `.cmtp` under the workspace. This mode has no reference-template hash requirement. `weintek_inspect_copy` takes `{}` and opens a disposable copy. Check the returned IDs, addresses, geometry and pinned flags. Only window 10 (`WINDOW_010`) is inspected, not other windows, device configuration or arbitrary macros. Supported IDs are BL, SP, TX, TS, SB, NE and ND. Text bounds are estimates. Unknown IDs block editing; an unrecognized property dialog or incomplete tree stops the session. No simulation of supplied projects.

For a separately authorized edit, start with `--allow-write` as well, inspect again, then call `weintek_preview_edits` followed by `weintek_apply_edits` with identical arguments. Example for a free area and an inventory containing only one shape, SP_0:

```json
{"changes":[{"op":"create","x":480,"y":20,"width":90,"height":18},{"op":"move","id":"SP_1","x":490,"y":20},{"op":"resize","id":"SP_1","width":112,"height":20},{"op":"duplicate","id":"SP_1","x":630,"y":20},{"op":"delete","id":"SP_1"}]}
```

Create and duplicate operate on shapes. Pinned targets and resizing autosized text are rejected. Deletion must be last: the editor immediately renumbers subsequent shapes. The preview lists the ID changes in `renamed`. Review all IDs before authorizing deletion. Apply rechecks the source hash and inventory on a new copy. Keep the result only if compilation, reopened object comparison and the final fingerprints pass.

### Build the industrial panel

Use `python -m hmi_agent.weintek_writer --industrial` for planning. For an approved build append `--allow-write --root "$root"` and, if separately approved, `--simulate` and `--allow-readback-no`. Call `weintek_preview_industrial` and `weintek_create_industrial` with `{"description":"Create industrial panel"}` or `{"description":"Buat panel industri"}`. Alternatively pass `{"objects":[...]}` using the complete array returned by preview. Keep one of each kind and the native sizes. Positions and local addresses can change subject to bounds, paired bindings and collision checks.

The slider drives a bar and meter on LW310. A momentary button drives the PB lamp on LB330. The function key runs ShowSample on demand: Word Lamp LW320, X-only motion LW321–322 and one display-only ASCII word LW323. The panel also includes date/time and a picture from the installed system library. No user code, arbitrary external picture file or PLC address is accepted. See [object research](../../outputs/weintek-industrial-objects.md).

**Observed on 6.10.01.371s, 2026-12-14:** The reopened panel matched the eleven primary objects (including the PB feedback lamp), four labels and manual macro. The local viewer showed the slider, bar and meter at 0, 40 and 80. Hold lit PB until release. Run changed the word lamp, moved the circle 100 pixels to the right and displayed `OK`. The clock advanced and the installed library picture rendered. These are sampled visual checks on this profile only. The default fixture was exercised, not all valid coordinate and address variants.

A blank cMT3071 save and a populated copy both produced an Event log SD-card compiler failure. On separate diagnostic copies, visiting Event (Alarm) Log → History/Control and exiting with history and control still disabled allowed both to compile. The industrial writer checks for an empty event list and both options off before saving; it never enables logging or changes an existing project's logging settings. An unexpected configuration or compiler error stops the build. A nonzero exit in a diagnostic session does not count as a verified build.

### Generate a training panel from a description

Preview only: `python -m hmi_agent.weintek_writer --new-panel`. For a single authorized build, launch the following from HMI-AI in Windows PowerShell. Omit `--simulate` unless local offline observation is approved. Append `--allow-readback-no` only with explicit permission to decline the exact unchanged readback prompt described below. Keep all editor and viewer instances closed before launch.

```powershell
$root = (Resolve-Path .work\weintek).Path
python -m hmi_agent.weintek_writer --new-panel --allow-write --root "$root" --simulate
```

Call `weintek_preview_panel`, inspect the result, then call `weintek_create_panel` with the same input in that session. Use a client timeout of at least 180 seconds for a build with simulation.

```json
{"description":"Buat panel \"Lamp sequence\", 1x6, set off, 5 putaran, 1000 ms"}
```

Start with `Panel`, `Buat panel` or `Create panel` and a quoted title (1–22 ASCII letters, digits, spaces or hyphens, starting with a letter or digit). The comma-separated options are `1x6` or `2x3`, `set on` or `set off`, 1–5 `trips` or `putaran`, and 500–1500 `ms` in 100 ms steps. The example shows all defaults. Unknown and duplicate options fail. The interface is a constrained grammar, not a general language model.

Equivalent requests include `Buat panel "Local test" dengan susunan 2 x 3, tombol set on, 1 putaran, setiap 500 ms` and `Create panel "Local test" with layout 2 by 3, button set on, 1 trip, every 500 ms`.

The new screen contains a native title and captions, separator shape, six Bit Lamps on LB120–125, a Toggle Switch and Set Bit sharing LB130, and two unsigned Numeric objects sharing LW210 (input and display, 0–9999). These manual controls are independent of LampCycle and its LW200 counter. The periodic macro waits at least five seconds before starting. A clean full build with fonts and a matching fresh readback are required. The optional viewer runs on a separate source copy. Check both the sampled sequence and `simulation.controls`: the writer exercises Set Bit and Toggle, enters 42 and checks the input and display separately. `time_mask.json` and the captured frames stay local. Sampled pixels do not prove every scan, PLC operation or hardware deployment.

**Observed on 6.10.01.371s, 2026-12-14:** The default panel reopened with all 16 objects and the periodic macro. A 545-sample offline trace showed 51 active steps (11→16→11 five times), then 3.04 seconds dark. In a separate attended simulation, Toggle turned on, Set OFF cleared it, and entering 42 updated the display. The automated 2×3 run at 500 ms captured 111 samples, 11 active steps and 3.021 seconds dark. Set ON switched the indicator on, Toggle cleared it, and both numeric fields showed 42. The separate copy-edit fixture reopened with 17 objects, including the surviving shape at (630, 20), 112×20. The original 16-object file retained its hash.

### Shutdown evidence

The writer requires no existing cMT Viewer or com_c30 runtime. It verifies both processes against the owned editor, executable locations, parent chain, creation times, integrity and Windows session. It closes only the identified viewer and waits for both process handles before closing the disposable editor. Do not stop unrelated processes. If the writer stops on a conflict, inspect the named stage and any open windows before authorizing another attempt.

Check `engineering_exits` against the authoring and readback PIDs. Both must be zero for a successful creation. A missing result or any nonzero engineering exit is a failure. The simulation fields are independent:

| `viewer_exit` | `runtime_exit` | `editor_exit` | Interpretation after successful checks |
| --- | --- | --- | --- |
| 0 | 0 | 0 | Clean shutdown |
| 0 | 0 or 62097 | 10 | `verified_with_warning`; never report a clean shutdown |
| Other or missing | Any combination outside the rows above | | Failure |

The [controlled comparison](../../outputs/weintek-exit-evidence.md) found runtime 62097, viewer 0 and editor 10 twice, with unchanged source hashes. No authoritative interpretation of the nonzero values was found. Previous engineering failures included Windows fast-fail events. The writer does not reclassify them or repeat a failed write.

### Create from an empty window

`python -m hmi_agent.weintek_writer --new-project` exposes `weintek_preview_lamps`. For one approved creation use `python -m hmi_agent.weintek_writer --new-project --allow-write --root "$((Resolve-Path .work\weintek).Path)"` and call `weintek_create_lamps`. Both tools accept the same JSON:

```json
{"lamps":[{"label":"11","lb":120,"x":100,"y":240},{"label":"12","lb":121,"x":206,"y":240}]}
```

Specify 1–12 native Bit Lamps with unique two-digit ASCII labels and unique Local HMI LB numbers 100–505. Coordinates are top-left pixels in window 10, x 12–720 and y 24–399. Each lamp measures 68×69. Leave at least 84 pixels between origins horizontally or 96 vertically. No PLC binding or macro is created.

The writer uses New → cMT3071 landscape with Use template cleared. It checks Local HMI, saves an empty `SixLamp.cmtp` in a fresh `new-*` folder and records its hash. It creates each object through Object → Bit Lamp, sets Arial separately for both states, saves and fully compiles. A new process reads the saved object count, each lamp's properties and Profile geometry. Check `stage: verified` and `isError: false`. The filename is fixed for editor identification, not the lamp count. An interrupted project is not verified.

### Modify the existing trainer

`python -m hmi_agent.weintek_writer` is preview-only. For one authorized write, start this independent stdio server from PowerShell, using the local verified bundle under the trusted workspace:

```powershell
$root = (Resolve-Path .work\weintek).Path
$template = (Resolve-Path "$root\cMT3071-k8qmcwq2\Verified\SixLamp.cmtp").Path
python -m hmi_agent.weintek_writer --allow-write --root "$root" --template "$template"
```

The editor can ask to save even after a read-only inspection. Saving again changed the source hash in an attended test. With explicit operator approval only, append `--allow-readback-no` to decline the exact `Save changes to SixLamp?` prompt after matching readback and a fresh hash check. Otherwise the prompt is left open and the request fails. This option never dismisses a save prompt in the writing session. The only recognized update action is Close, never Download Now.

Use MCP 2025-06-18. Call `weintek_preview` and then `weintek_write` with the same approved arguments, for example `{"labels":["11","12","13","14","15","16"],"lb_start":120,"period_ms":800,"trips":3}`. Use six unique two-digit strings, LB base 100–500, interval 500–3000 ms in 100 ms steps, 1–20 round trips. LW200 remains local. Startup delay rounds up to whole ticks. Do not use the fixed one-second reference trace checker for variants.

Only the pinned reference project is accepted. A valid write request consumes the authorization even on failure. Inspect `stage`, `isError` and any open editor before deciding what to do next. Each attempt uses a new `write-*` folder. Only `verified` indicates a full font build and an independent reopen checking both label states, LB addresses, macro and interval. No simulation, device access or deployment is included.
