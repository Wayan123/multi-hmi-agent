# Import a display into Haiwell Cloud SCADA Develop

[Bahasa Indonesia](README.id.md) · [Back to the README](../../README.md#haiwell-cp2e)

Start with **one display**: [GH_01_Overview.hwExport](greenhouse/GH_01_Overview.hwExport). You only need Haiwell Cloud SCADA Develop on Windows. Menu names below follow the English 3.50.1.19 editor. No Python, MCP, PLC, serial cable or cloud account is required.

![Greenhouse design preview with four beds, a bed C moisture warning and four trend charts](greenhouse/overview.png)

*Design reference, not a simulator capture. The readings, charts, tables, alarms and tabs are static artwork based on synthetic data. Clicking a tab does not switch screens.*

## 1. Prepare the files and a blank project

1. On GitHub, select **Code → Download ZIP** on the branch containing these examples. Extract it locally. For a single file, use **Download raw file**, not Save Page As. Open `examples\haiwell\greenhouse` in File Explorer and check the extension is `.hwExport`, not `.html` or `.txt`.
2. Open **Haiwell Cloud SCADA Develop**, not Runtime. Select **Project → New project**. Do not use a production project.
3. Set **Project name** to `Greenhouse_IoT`, **Runtime platform** to **PC**, **Screen resolution** to **1920x1080** and **Angle** to **0°**. Leave **Open LAN access** unchecked. Click **OK**.
4. Review **Font replacement** for this project if prompted. Cancel **Add device**. In **Project profile**, verify PC, 1920×1080, **Only as a local project** and no devices. Stop if the profile shows B7H or 1024×600.
5. Press **Ctrl+S**. In **Save As**, choose a new file such as `D:\HMI-Demo\Greenhouse_IoT.hwdev`. Do not overwrite an existing project. **This step saves the project, not the display.** A folder containing only `.hwExport` files looks empty under the `Project file (*.hwdev)` filter.

## 2. Import and check the first display

1. In the project tree on the left, locate the **Display** node for project screens. Right-click **Display → Import**. Do not use the top **Project** menu, **System display** or a device variable importer.
2. If prompted to save the project, finish saving the `.hwdev` first. If the import dialog does not return, right-click **Display → Import** again.
3. In the import file picker, browse to `examples\haiwell\greenhouse`, select **GH_01_Overview.hwExport** and click **Open**. If offered a list of items, select `GH_01_Overview` and confirm. Do not approve replacing existing displays or clearing variables.
4. Expand **Display** and double-click `GH_01_Overview`. Look for four beds A–D, **26.4%** for bed C and four charts along the bottom. If the canvas is blank, check that the default `Main_display` tab is not still selected.
5. Right-click `GH_01_Overview` → **Set to start display**. Save, close the project and reopen the **`.hwdev`** with **Project → Open project**. Verify the name, text and pictures survived before adding more displays.

## 3. Add the remaining displays

Repeat the import **one file at a time**. Open each screen from the **Display** tree and check the previous screen was not replaced. Save and reopen the project. You should now have eight `GH_…` displays in addition to any default screens.

| File in [greenhouse](greenhouse/) | What to check |
| --- | --- |
| `GH_01_Overview.hwExport` | Four beds, moisture status and environmental summary |
| `GH_02_Irrigation.hwExport` | Soil moisture, soil temperature, flow and water volume |
| `GH_03_Climate.hwExport` | Air temperature, RH, VPD and dew point |
| `GH_04_Light_CO2.hwExport` | Illuminance, CO₂, PPFD and DLI |
| `GH_05_Water_Quality.hwExport` | pH, EC, TDS and water temperature |
| `GH_06_Nutrients.hwExport` | Nitrogen, phosphorus, potassium and calcium |
| `GH_07_Power_Meter.hwExport` | Power, voltage, current and energy |
| `GH_08_Alarm_History.hwExport` | Eight events: seven cleared and one open |

The [signal list](greenhouse/data/Signal_List.csv), [15-minute readings](greenhouse/data/Demo_Readings.csv) and [alarm history](greenhouse/data/Demo_Alarms.csv) are for comparison only. Do not import them as PLC tags. Sample limits are not control or dosing recommendations.

## 4. Alternative: six CP2E lamps

1. Create a **separate PC project** named `CP2E_Ping_Pong_Offline` with the same settings. Save it as a new `.hwdev`. If the editor created a blank `Main_display`, rename that empty screen to `Blank_start` first. Do not overwrite populated screens.
2. Check the internal `Sim` group. If missing, create it with six non-retained **BOOL** variables `Lamp01` through `Lamp06`, initially 0, as listed in [tags.csv](cp2e-pc/tags.csv). If the editor offers to import the group from the same file, use one method only. Do not duplicate the group.
3. Right-click **Display → Import** and choose [cp2e-pc/Main_display.hwExport](cp2e-pc/Main_display.hwExport). Inspect the six **Bit Lamp** objects from left to right. Each should read only its corresponding variable, `$Sim.Lamp01` through `$Sim.Lamp06`. Stop if a binding is missing or points to a device.
4. Set it as the start display, save and reopen. All lamps start dark. `CIO 100.00`–`100.05` are labels only. This PC display does not animate the sequence. The [1024×480 replay](../../README.md#haiwell-cp2e) uses a separate task and is not part of this PC example.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| No **Import** command | Open and save the project. Right-click the **Display** tree node, not the **Project** menu or canvas. |
| Empty folder | Check the dialog title and filter. Finish **Save As** for the `.hwdev` first. Select `.hwExport` only in the display import dialog. |
| **Import failed** or duplicate name | Do not keep importing into the same project. Check for a partially added display. Use a clean copy at the correct resolution and the original extracted file. Record the editor build, filename and full message if it still fails. |
| Missing pictures, clipped text or lost bindings | Compare the preview, resolution and font choices. For lamps, inspect `Sim`. Do not simulate a mismatched project. |

The operator reported successful manual import, not editor validation of every file. To check persistence, export the reopened display to a **new file**. With Python available, run `python tools/haiwell/hwexport.py "D:\HMI-Demo\readback.hwExport"` from the repository root. Compare the name, dimensions, symbols and bindings to the source. Record compile diagnostics and local simulation separately. Do not connect a device or download to a panel.
