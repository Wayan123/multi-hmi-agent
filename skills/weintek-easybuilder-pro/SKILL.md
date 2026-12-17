---
name: weintek-easybuilder-pro
description: Use for offline Weintek EasyBuilder Pro cMT3071 projects, inspection and edits, switches, lamps, numeric controls, gauges, sliders, motion, pictures, navigation, clocks, ASCII, alarms, events, sampling, trends, recipes, native builds and local simulation.
provides: weintek-offline-trainer
version: 1.7.0
---

# Weintek EasyBuilder Pro

## When to use

Target EasyBuilder Pro 6.10.01.371s on Windows, cMT3071 landscape, 800×480. This procedure uses an attended Windows UIA client for native work. The stdio MCP `python -m hmi_agent` supplies bounded read tools, not a project writer or a binary parser.

## Hard rules

- Obtain permission for the exact project and hands-off confirmation. No keyboard, mouse, editor or other PC activity until release. Stop input on intervention, changed foreground, unknown modal, changed process or stale selection. Reconfirm before resuming unless the operator explicitly authorized an idle/recheck policy. Never raise privileges, suppress UAC, install an update, open a personal project or overwrite a file.
- Bind a fresh normal-integrity process to its image, session, PID and creation time. Require matching integrity and the normal desktop. Resolve each element in the owned window; recheck focus before input. For custom canvas/ribbon controls use a fresh scoped visual and verify hit ownership. Never reuse screen coordinates across runs. No arbitrary desktop commands through MCP.
- No physical PLC, network search, online simulation, upload, download, remote access or standalone viewer. Only the local simulation child launched by the editor is in scope. Keep window captures private and exclude paths, recent files and credentials.

## CP2E-E20DR-A six-lamp replay

Start the writer with `--cp2e-source <absolute-local-ping-pong-example>`. Call `weintek_preview_cp2e` with `{}`. Require the reviewed PLC source, CXP, receipt and read-only signal map. Show the operator the six logical commands, local LB100–105, five trips and 1000 ms period. These are output commands, not measured lamp states. Never supply PLC endpoints, overrides or a writable mapping. For archive-only work, follow the CP2E section of `docs/operations/weintek-offline.md` and stop before Windows authoring.

Require explicit release of the PC for a new project, separate simulation permission and the same shutdown checks as the tank trainer. With `--allow-write --root <workspace>` and only if approved `--simulate`, preflight, preview again and call `weintek_create_cp2e` once with `{}`. Stop on any mismatch. Check the independent reopened lamp and macro values and, when requested, all 51 observed states against the model. Never substitute archived evidence for this run. If a save prompt requires manual closure, report the interrupted writer separately from any subsequent authorized simulation. Recheck the compiled source hash before simulating a copy.

## Four-window process trainer

Use the isolated writer with `--process`. It accepts only `{}`. Call `weintek_preflight`, then `weintek_preview_process`. Verify local LW410, acknowledgement LW411, TankLevels 20/50/80 and HMI history with the operator. Only with approval of a fresh project, pass `--allow-write --root <trusted-folder>` at launch. Include `--simulate` for the local child test. Preview again in that session, then call `weintek_create_process` once. No template, external device, arbitrary macro, target or recipe import is accepted.

Require the reopened settings and four windows to match. With simulation enabled check `simulation.verified`, all three exit codes and `simulation.controls`. Confirm six routes, selection before Apply, unchanged levels on Home, timed plateaus, normal at 70, active at 80, acknowledgement while high and recovery at 20. A highlighted row alone is not acknowledgement. Preserve evidence and report a simulation host warning separately from compilation. Do not clear retained history to make a test pass.

## Create a complete trainer

Use `--new-panel` instead of `--new-project` for a complete training screen. Preview with `weintek_preview_panel` using `{"description":"Buat panel \"Lamp sequence\", 1x6, set off, 5 putaran, 1000 ms"}`. Confirm the resolved layout, Local HMI addresses and actions before `weintek_create_panel` in the same authorized process. Never translate an unknown clause into a guess. The switches act on LB130, not on the six automatic lamps. Numeric input/display share LW210; the sequence uses LW200. Reject swapped input/display roles, missing title or shape, or any unmatched readback.

Run `weintek_preflight` (`--preflight`) before authoring. Require 1920×1080, 96 DPI and the expected file version; check the editor title separately. Leave the PC untouched for at least ten seconds before starting. Stop on human input, a focus change, an unexpected dialog or an unknown target. Do not force focus or replay a spent write.

- `--project-copy` with `--root`: select a trusted local cMT3071 `.cmtp`. Call `weintek_inspect_copy` on a new copy. Check window 10 IDs, pinned flags, incomplete coverage and estimated text extents. Reject unresolved objects. Use `weintek_preview_edits` and `weintek_apply_edits` for approved changes. Create or duplicate shapes, move or resize supported targets, and delete only an explicitly approved ID as the last operation. Review `renamed` before applying. Reinspect before further edits. Check the original hash, full build and reopened inventory. Never simulate supplied projects.
- `--industrial`: call `weintek_preview_industrial` with `{"description":"Create industrial panel"}` or a complete typed list. Review local bindings, geometry and ShowSample before `weintek_create_industrial`. The function key is a manual local macro trigger, not a general command interface.
- `--new-panel`: preview either language and review title, layout, Set mode, trips and timing. The lamp trace alone does not test user inputs.

Only enable `--simulate` for authorized local observation. Close existing viewers first. Check `simulation.controls` and the local captures as well as the time series where applicable. Check editor and viewer exits separately. Never use an online command to replace a failed offline run. Read `docs/operations/weintek-offline.md` for bounds and launch options.

Before an authorized simulation, require no existing cMT Viewer or com_c30 runtime. Do not stop an unrelated process. Afterward inspect `engineering_exits` by PID and `simulation.viewer_exit`, `simulation.runtime_exit` and `simulation.editor_exit` separately. The pinned profile produced 0, 62097 and 10 respectively. Report `verified_with_warning` even if the behavior was verified; the nonzero codes remain unexplained. Missing exits, unexpected combinations and nonzero authoring or readback exits fail. Never retry a failed write automatically.

## Create Bit Lamps without a template

Use `python -m hmi_agent.weintek_writer --new-project` and `weintek_preview_lamps` to validate the layout. Follow the same hands-off and single-use authorization rules below. Launch with `--new-project --allow-write --root <approved-workspace>` and call `weintek_create_lamps` with the approved layout. Do not pass `--template`. Require `template_used: false`, zero initial lamps, full compilation with fonts, matching count and reopened Profile coordinates, both labels and LB addresses. This mode creates indicators only; no sequence or macro runs. See the runbook for input bounds.

## Write a copy through MCP

Use the separate `hmi_agent.weintek_writer` process described in `docs/operations/weintek-offline.md`. Prefer `weintek_preview` first. Obtain approval for the exact values, template, root and hands-off interval. Close all EasyBuilder Pro instances before the operator starts a one-use writer. Wait ten idle seconds. Call `weintek_write` once with the approved arguments. Never expose this launch configuration to an unattended client. A failure consumes the attempt; inspect the stage and any owned dialog before closing or restarting. Never discard unsaved work. Require `stage: verified`, both compiler results and exact reopened readback. Release the PC explicitly. Runtime and hardware remain untested by this tool.

Only with explicit operator approval may `--allow-readback-no` decline the exact SixLamp save prompt on a fully matched, unchanged readback. Never decline an authoring prompt or discard operator edits. The writer may close a recognized Software Update notice, never install it.

## Build the reference trainer manually

1. Call `weintek_trainer` with `{}`. Create a unique empty directory under `.work/weintek`. In the startup dialog choose **New**, cMT3071, Landscape, confirm 800×480. Defer only a recognized Software Update prompt. In System Parameter Settings confirm **Local HMI** alone. Save a unique `.cmtp`. Verify the actual path and editor title: a UIA text value can change without the file picker accepting the new name. Refuse any overwrite prompt.
2. On window 10 choose **Object → Bit Lamp**. Check radio 1037, not Toggle Switch 1038. Set comment 1174 to Lamp 01 through Lamp 06, device 1646 to Local HMI and address 2510 to 100 through 105 with LB selected. Invert 1856 off, blinking None. Use native two-state lamp art, label 1283 as 01–06, duplicate each label to both states. Place 68×69 objects at project x = 100 + 106 × index (zero-based), y = 240. Verify the resulting canvas, not just the click. Use Arial for the project and objects; if a font fails, review Project → Language & Font → Font Management. Never disable font building to hide an error.
3. **Project → Macro → New**. Set LampCycle, Periodical execution (2728), interval (2727) 10 × 100 ms; leave startup and additional triggers off. Put the returned macro source in the owned Work Space editor (1019), verify its text, then Save & Compile. Require a compiled entry marked P, not a development entry. Start with fresh local LW200 = 0. The first five ticks allow the panel to render before the first light.
4. Save, then **Project → Compile → Compile**, not Quick Compile. Keep Build font files checked. Inspect the Qt **Output** child through UIA; the parent screenshot can appear blank. Require `succeeded`, actual counts and a fresh `.cxob`. Archive the pair separately before simulation, which can auto-save/rebuild it.
5. Close and reopen the exact source. Inspect all six properties and compare the saved macro text and interval. Call `weintek_inspect_lamps` with `lamps` containing six left-to-right objects with `device`, `type`, `address` from readback, not the reference definition.
6. Select **Project → Offline Simulation**. Verify the new cMTViewer child has the title `cMT Viewer ( Simulation )`. Observe rendered lamps only. Treat missing or partially rendered frames as unknown, never dark. Check the white active lens against the blue inactive lenses. Record initial dark, then 51 one-second states and three terminal dark observations. Call `weintek_check_trace` with `samples` (lamp 01 = bit 0). Never substitute a model trace. Close only owned windows after saving evidence; explicitly release the PC.

## Verification

From the HMI-AI root run `python3 -m tools.weintek.verify <extracted-folder>` against the archived pair and receipt. Do not edit the archived copy during the test.

Report source readback, macro diagnostics, project diagnostics, runtime evidence and physical testing separately. Missing counts are unknown. The three MCP tools validate supplied data, not its provenance. For another model, DPI or locale, rediscover controls and validate timing and geometry again. See `docs/operations/weintek-offline.md` and the vendor references in `outputs/weintek-offline.md`.
