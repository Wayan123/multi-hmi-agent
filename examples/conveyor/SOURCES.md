# Sources of the PLC addresses in signals.csv

Every non-empty vendor cell comes from one of the files below. Paths are relative to the `LD-AI` workspace that holds multi-plc-agent (https://github.com/Wayan123/multi-plc-agent, checked at commit `eb472a5`). Files outside `multi-plc-agent/` are the local demo and scratch projects behind the recordings; they are not in the public repository. A cell is empty when no source states it. Nothing was guessed.

Cells hold what the source uses: an address (`%I0.0`, `X0`, `0.00`), or a symbol where the tool works with symbols only (Sysmac, TIA tags, CODESYS variables without an address, timer/counter instances).

| Column | Source (file:line) | Notes |
| --- | --- | --- |
| `mitsubishi_gx2` | none | The only record of the GX Works2 demo is the screen recording `demo-video/raw/en_gxworks2.mp4` / `multi-plc-agent/docs/demo/demo-gxworks2.gif`. The device addresses in it could not be read reliably, and no text source exists, so the column is empty |
| `siemens_tia` | `TIA-Portal-MCP/work/demo/Main.s7dcl:21` (`Conv_RunReq`, `Conv_Product`, `Conv_Motor`, `Conv_Reset`, `Conv_DelayDone`, `Conv_BatchDone`), `:30` (`Conv_Start`, `Conv_Stop`, `Conv_EStop`, `Conv_Horn`); `TIA-Portal-MCP/work/FB_ConvTiming.scl:15-16` (`tDelay`, `cBatch` in instance DB `DB_ConvTiming`) | PLC tag names. Their absolute addresses (`%I`/`%Q`) are set in the TIA project only and appear in no text file. The TIA demo has no batch lamp output |
| `omron_cx` | `CX-Programmer-MCP/project/Demo_Conveyor_EN.cxt:59-67` (symbols), `:142` and `:226` (`C001` contact), `:159` (`TIM 000 #30`), `:211` (`CNT 001 #10`); same IL in `demo-video/raw/en_cxprogrammer.marks.json:33-53` | CP1E-NA |
| `omron_sysmac` | `multi-plc-agent/backends/sysmac/tests/test_sysmac.py:24-33` | Program-local variables; Sysmac Studio assigns no I/O address in this demo |
| `codesys` | `_scratch/codesys/conveyor.json:3-11` (variables), `:17` (`StartDelay`), `:20` (`Batch`), `:21` (`Batch.Q`) | `RunReq` has no address in the source |
| `schneider_m221` | `multi-plc-agent/backends/schneider/tests/test_schneider.py:31-45` (rungs and `SYMBOLS`); same in `_scratch/schneider/conveyor.json:1-2` | TM221M16R |
| `delta_wplsoft` | `multi-plc-agent/backends/delta/tests/test_delta.py:20-30` (`CONVEYOR`) | DVP-SS2. Comments in the test name X0 Start PB, X1 Stop PB, X2 E-stop, Y1 Warning horn, Y0 Conveyor motor; X3, X4, Y2 follow from the rungs (count, reset, lamp) |
| `outseal` | `_scratch/outseal/Demo_Conveyor_EN.plc` (the demo project, decoded read-only with `multi-plc-agent/backends/outseal/outseal_mcp/codec.py` `read_project`: aliases S.1 Start PB, S.2 Stop PB (NC), S.3 E-Stop (NC), S.4 Product sensor, S.5 Count reset, B.1 Run request, R.1 Conveyor motor, R.2 Warning horn, R.3 Batch done lamp; T.1 timer, C.1 counter); first four rungs also in `multi-plc-agent/backends/outseal/tests/test_outseal.py:22-34` | The `.plc` file is binary, so it has no line numbers |
| `haiwell_plc` | Screen recording `demo-video/raw/en_haiwell.mp4` at about 140 s (networks 5-7: `X3` Product sensor, `Y0` Conveyor motor, `CTU C0` preset 10, `X4` Count reset, `RST C0`, `Y2` Batch done lamp) | No text source: the `.gpc` project is binary and the demo rungs are not in any file. Networks 1-4 (start, stop, E-stop, horn, run request, timer) were not legible in the frames checked, and the network 7 contact is hidden behind a dialog, so those cells are empty |

The HMI column `hmi_tag` uses the plain `Name` from `examples/haiwell/Haiwell_Conveyor_Test/tags.csv`. Inside the Haiwell task script and in screen bindings the same tag is written `$Conveyor.<Name>`.
