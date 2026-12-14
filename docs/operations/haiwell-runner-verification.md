# Verifikasi runner inspeksi Haiwell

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

SHA-256 `tools/haiwell/Inspect-HaiwellEditor.ps1`:

```text
1b237fcdbc856418a6dfe4039a2cacaa2bfdfb7b984af3134140f7b5d9ab162b
```

Run terakhir `python3 -m unittest discover -s tests -v`: 2 tests, OK. Checksum dihitung dari file yang sama sesudah run. Sebelum menjalankan manual, cocokkan dengan `Get-FileHash -Algorithm SHA256 .\tools\haiwell\Inspect-HaiwellEditor.ps1`. Perbedaan hash memerlukan review ulang file; jangan mengabaikannya.
