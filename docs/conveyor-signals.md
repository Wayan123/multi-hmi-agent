# Conveyor signals: HMI tags and PLC addresses

*Bahasa Indonesia: [conveyor-signals.id.md](conveyor-signals.id.md)*

multi-plc-agent and this repository use the same conveyor test case: start/stop with an E-stop, a 3 s warning horn before the motor starts, and a stop after a batch of 10 products. [`examples/conveyor/signals.csv`](../examples/conveyor/signals.csv) lists each conveyor signal once, with the Haiwell HMI tag and the address or symbol each PLC tool used in the multi-plc-agent demos and tests. [`examples/conveyor/SOURCES.md`](../examples/conveyor/SOURCES.md) gives the file and line behind every cell.

## Columns

| Column | Meaning |
| --- | --- |
| `signal` | Neutral name, unique |
| `direction` | `in` (field input to the PLC), `out` (PLC output), `internal` (marker, timer, counter or HMI-only value) |
| `type` | `BOOL`, `INT`, `TIMER` or `COUNTER` |
| `hmi_tag` | Tag `Name` from [`tags.csv`](../examples/haiwell/Haiwell_Conveyor_Test/tags.csv), written plain. In the Haiwell task script and in screen bindings the same tag is `$Conveyor.<Name>` |
| `mitsubishi_gx2` … `haiwell_plc` | Address or symbol in that PLC tool's conveyor demo. Empty when no source states it |

`tests/test_signals.py` checks that every HMI tag exists in `tags.csv`, signal names are unique, vendor columns are known, directions are valid, cells contain no whitespace, and no tool uses one address for two physical signals.

## HMI tags are internal today

The Haiwell conveyor project ([`conveyor.task.js`](../examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js)) is a simulation. Its 13 tags are internal variables, and the HMI task script itself runs the state machine that a PLC would run. No PLC is connected.

When an HMI is linked to a PLC, each `hmi_tag` binds to the address in that vendor's column, and the PLC program owns the logic. The HMI then only writes commands and shows status. Some HMI tags have no PLC counterpart (`InputLock`, `State`, `TargetAccepted`) because they exist only for the simulation, and some PLC signals have no HMI tag (the batch lamp, the run request). The PLC demos use a fixed preset of 10, so `batch_target` has no PLC address.

Two semantic differences matter when binding:

- The HMI commands are momentary events that the task script clears every scan. On a PLC, `stop` and `estop` are normally closed inputs (the PLC sees 1 while healthy), while the HMI tag `EStopActive` is 1 when the E-stop is active.
- `PrestartElapsed` is milliseconds counted by the HMI script; the PLC timers have their own units (TON `T#3s`, Omron `TIM #30` in 0.1 s, Delta `K30`, Schneider `%TM0` preset 3 at 1 s base).

## E-stop on the HMI is status only

An E-stop shown on an HMI is a status display. It is never a safety function: an HMI or a standard PLC program must not implement emergency stop. The real E-stop belongs in certified safety hardware wired to cut the motor directly. In this test case `EStopActive` only simulates the status.
