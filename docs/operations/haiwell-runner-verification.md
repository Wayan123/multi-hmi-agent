# Verifikasi runner inspeksi Haiwell

## Runner hash check, 2026-12-24

`Test-HaiwellProjectMenu.ps1` and `New-HaiwellOfflinePC.ps1` read script hashes through .NET instead of `Get-FileHash`. That command does not load in Windows PowerShell 5.1 started from PowerShell 7, so both runners stopped with exit 6 before checking the editor. The script bytes and the menu-runner pin changed; the selectors and actions did not. The attended runs below used the earlier bytes and have not been repeated.

## English 3.50.1.19 — attended blank PC project, 2026-12-20

`New-HaiwellOfflinePC.ps1 -Mode Inspect` opened the owned modal and reported 16 visible controls. The platform list had 43 entries. The angle combo had no accessible name, so the runner requires the observed properties group, angle caption, unique unnamed combo, zero selection and matching readback. The disabled password fields are not read.

Selecting PC alone left resolution blank. The runner now notifies the verified properties group after a changed selection and waits for the exact resolution option. See [LBN_SELCHANGE](https://learn.microsoft.com/en-us/windows/win32/controls/lbn-selchange), [CBN_SELCHANGE](https://learn.microsoft.com/en-us/windows/win32/controls/cbn-selchange) and [MSAA edit values](https://learn.microsoft.com/en-us/windows/win32/api/oleacc/nf-oleacc-iaccessible-put_accvalue).

The operator ran the configuration build with SHA-256 `2414fa4b89e649d70d3a69922f07bc455a530306d5107ccc77549649ff883ce0`. The experimental Create run reached a font prompt after one OK attempt. The subsequent profile showed Unnamed project, B7H 1024x600; the cause of that mismatch is unresolved. Do not accept pre-confirmation values as final evidence. The later diagnostic change identifies the font prompt and requires review after every OK attempt; it has not been used to create another project.

A separate `Configure` run returned `PROFILE_VERIFIED`, exit 0, `okAttempted=false`. The operator's dialog image showed the target name, PC, 1920x1080, angle 0 and LAN unchecked. After manual confirmation of New project and Font replacement, the Project profile image independently showed `CP2E_Ping_Pong_Offline`, PC 1920x1080, “Only as a local project” and an empty device area. The editor title showed a temporary file. This is not a durable save, reopen, automatic creation, PLC connection or simulation. Private screenshots and paths are excluded.

## English 3.50.1.19 — attended Project menu and dialog, 2026-12-20

The operator ran `tools/haiwell/Test-HaiwellProjectMenu.ps1 -Mode OpenDialog` in a fresh Windows PowerShell 5.1 process at editor integrity. SHA-256 of the tested script bytes: `add22dec5197a5387f34f76c0ee1c58315685800d8536427a5d27672976458f8`. The script checks the adjacent inspector's hash. This is an attended test, not an MCP action or a general-purpose elevated runner.

- The operator focused the blank editor at step 2. A previous attempt with no foreground match stopped before invocation. The medium-integrity preview refused access.
- MSAA identified one Project menu item (role 12, parent 2) with all seven expected peers. Opening it produced two visible top-level windows on the editor thread, including one `SysShadow`. An earlier single-window assumption missed the menu.
- The popup (role 11, 18 children) exposed one New project menu item (role 12) with Open project, Recent project and Quit in the filtered peer list. The final report had `projectChildren=0`; this does not demonstrate the alternate parent-item traversal.
- The operator returned `NEW_PROJECT_DIALOG_OBSERVED`, `attempts=2`, `dialog=true`, exit 0. The runner checked the new foreground window's title, thread, process, owner, enabled state and disabled main window. It stopped without entering data or pressing OK. Operator dismissal is separate. No save, import, compile, simulation, device access or unattended capability is established.

[MSAA roles](https://learn.microsoft.com/en-us/windows/win32/winauto/object-roles) and [state flags](https://learn.microsoft.com/en-us/windows/win32/winauto/object-state-constants) govern selection. [Default actions can block or return without the expected effect](https://learn.microsoft.com/en-us/windows/win32/api/oleacc/nf-oleacc-iaccessible-accdodefaultaction), so the runner checks transitions independently. [Foreground identity](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getforegroundwindow) and [last input](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getlastinputinfo) are session observations, not an exclusive desktop lock. On ambiguous results, inspect the editor rather than replaying an action.

## 3.50.1.19 start-page inspection — 2026-12-19

The operator ran the reviewed `-StartPage` probe in Windows PowerShell 5.1 on the English start page with no project open. SHA-256 of the exact script bytes: `c1ba68d19b3c70bfa8e2f792127f3e7ff5e726f2645370401f48774bd8890caf`. Review any different bytes before use. The normal medium-integrity session refused the same editor (exit 2).

The operator reported exit 0, 76 HWNDs including the root, 55 visible, two button-class windows and 157 MSAA visits. No standard Win32 menu labels matched. MSAA returned `Project`, `Edit`, `View`, `Debug`, `Tool`, `General`, `Help`. No errors, truncation or invocations were reported. Counts describe visits, not unique selectors. Windows English OCR independently recognized those seven names on an operator-supplied menu strip enlarged 4× in grayscale. A clipped row yielded no labels. The screenshot and raw UIA report stay private.

The MCP tool compares observations, not live sessions. Nothing was clicked. There is no evidence yet for submenu access, object creation, import, compilation, save/reopen or simulation. The UIA-only notes below predate this result.


## Cakupan dan otorisasi

Pengguna menyetujui `Siapkan runner, saya jalankan manual` setelah privilege mismatch dijelaskan. Implementasi pertama merupakan inspeksi read-only sekali jalan, bukan koneksi administrator persisten atau tool create proyek. Tidak ada elevasi yang dimulai agen.

File: `tools/haiwell/Inspect-HaiwellEditor.ps1`.

## Threat boundary

- Aset: desktop administrator, proyek pengguna, instalasi vendor dan data runtime.
- Input runtime dibatasi dua angka: PID dan start UTC ticks yang diharapkan. Tidak menerima command atau output/executable path dari caller.
- Memeriksa instance proses dan image instalasi sebelum membaca UI; menolak privilege berbeda.
- Tidak menggunakan InvokePattern/ValuePattern.SetValue/SendKeys, file write, registry write, layanan atau networking.
- Data UIA hanya dikembalikan ke stdout; nama menu/tree/window dapat privat. Report harus direview lokal dan diabaikan Git secara default.
- Script berada pada workspace writable. Pengguna harus membaca script dan memastikan checksum sesuai hasil review sebelum menjalankannya sebagai Administrator. Ini batas kepercayaan manual, bukan sandbox OS atau jaminan pencegahan seluruh perubahan host.

## Pengujian yang dijalankan

Command: `python3 -m unittest discover -s tests -v`.

RED awal: 2 failure karena runner belum ada. Setelah implementasi, ditemukan semantik PowerShell `-Command` memetakan nonzero child-script exit ke 1. Diagnostik memperlihatkan payload TARGET_IDENTITY_MISMATCH benar tetapi process exit 1. Harness diperbaiki dengan `exit $LASTEXITCODE`; tidak mengubah status script agar tes hijau.

GREEN: 2 tests, OK:

1. `test_refuses_other_application_without_exposing_controls`: subprocess PowerShell menunjuk ke PID dirinya sendiri; runner menolak executable bukan Haiwell, exit 3, code TARGET_IDENTITY_MISMATCH, actionsInvoked=0, tanpa controls.
2. `test_refuses_reused_process_id_before_inspection`: start ticks dibuat berbeda satu dari proses aktual; exit 3, code TARGET_INSTANCE_MISMATCH, actionsInvoked=0, tanpa controls.

Tes tidak mengandalkan PID fixture tertentu atau privilege Administrator dan tidak membuka editor.

## Smoke pada editor yang benar-benar berjalan

Identitas yang dibaca ulang sebelum smoke:

- PID 39016.
- Start UTC ticks 639287750029740406.
- Judul Haiwell Cloud Scada[3.50.1.19].

Runner dijalankan melalui `powershell.exe -NoProfile -NonInteractive -File ... -TargetProcessId 39016 -ExpectedStartUtcTicks 639287750029740406` pada sesi Medium.

Observed: exit 2, stderr kosong, stdout:

```json
{"schema_version":1,"status":"blocked","code":"PRIVILEGE_MISMATCH","actionsInvoked":0}
```

Ini membuktikan guard privilege pada editor aktual, **bukan** jalur inspeksi elevated berhasil.

## Review manual

- P/Invoke hanya query process/token/input desktop dan close/free resource yang dibuka sendiri.
- Handle native dan buffer token dilepas dalam finally.
- Tidak ada arbitrary code/command dari input PID/ticks maupun isi kontrol.
- Semua node diperiksa ProcessId; instance diperiksa lagi setelah traversal.
- Batas node/depth/timer dilaporkan sebagai coverage, bukan bukti UI lengkap.
- Raw exception tidak dimasukkan ke report, untuk membatasi kebocoran data.
- Tidak ada perubahan model/provider atau subagent; review ini self-review, bukan audit independen.

## Belum terverifikasi

- Eksekusi pengguna pada privilege setara/elevated.
- Control tree lengkap/selector actionable dan perilaku provider UIA.
- Isolasi profile/runtime dan kemungkinan shared install writes.
- Create/save/open/read-back/compile/simulation proyek native.
- Backend MCP HMI atau dukungan brand/model/versi lain.

Kesimpulan: guard refusal terbukti. Jalur sukses dan keseluruhan proyek test tetap BLOCKED menunggu eksekusi manual yang disetujui pengguna. Jangan menandai Haiwell HMI supported dari hasil tes ini.

## Checksum dan verifikasi akhir

Historical SHA-256 of the original UIA-only `tools/haiwell/Inspect-HaiwellEditor.ps1` (not the current `-StartPage` version):

```text
1b237fcdbc856418a6dfe4039a2cacaa2bfdfb7b984af3134140f7b5d9ab162b
```

The subsequent operator-run UIA probe at equal integrity returned exit 5: two windows, 44 panes, no actionable controls. Review the current file and pin its SHA-256 separately before using the [start-page inspection](../../README.md#check-the-english-start-page-without-clicking). Do not reuse the historical checksum.
