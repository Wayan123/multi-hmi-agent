# Haiwell native probe — privilege boundary

## Outcome

**BLOCKED sebelum native write.** Editor berhasil diluncurkan untuk inspeksi read-only, tetapi privilege runner dan editor berbeda. Tidak membuat proyek test, memicu New Project, mengubah tag, compile, atau menjalankan simulator. Tidak membuat backend MCP yang mengklaim kemampuan native.

## Observed environment

- Desktop input: API OpenInputDesktop + GetUserObjectInformation melaporkan `Default`; desktop tersedia saat probe.
- Sebelum launch tidak ada proses `Scada.Develop` yang ditemukan.
- Editor diluncurkan dari instalasi yang sudah ada, tanpa argumen `-Verb RunAs` dari agen.
- PID milik probe: `39016` (ephemeral; jangan dipakai ulang tanpa memeriksa identitas/start time).
- QueryFullProcessImageName mengonfirmasi executable `C:\Program Files (x86)\Haiwell\HaiwellScada3\Scada.Develop.exe`.
- Window title teramati: `Haiwell Cloud Scada[3.50.1.19]`.
- Window class: `WindowsForms10.Window.8.app.0.d3a00f_r7_ad1`.
- UIA AutomationId window kosong.
- WaitForInputIdle awal true; observasi awal masih splash FrmStartWindow. Observasi berikutnya menemukan judul editor sebenarnya.

## Privilege evidence

Probe read-only memakai OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION), QueryFullProcessImageName, OpenProcessToken(TOKEN_QUERY), dan GetTokenInformation(TokenIntegrityLevel). Exit code probe 0.

| Process | Integrity RID | Meaning |
| --- | --- | --- |
| Python runner probe | 8192 (0x2000) | Medium integrity |
| Scada.Develop PID 39016 | 12288 (0x3000) | High integrity |

Get-Process.Path sebelumnya null, bukan bukti executable berubah. Guard identitas menghentikan inspeksi pertama karena field itu tidak tersedia. Root cause dipersempit dengan native limited-information query; identitas binary kemudian cocok. Tidak menghapus guard dan tidak menganggap null sebagai izin lanjut.

Penyebab kenaikan privilege: manifest aplikasi yang tertanam di `Scada.Develop.exe` meminta `<requestedExecutionLevel level="requireAdministrator" uiAccess="false" />` (offset byte 9034502). Tiga baris `asInvoker`/`requireAdministrator`/`highestAvailable` sebelumnya berada di dalam komentar template Visual Studio dan tidak berlaku. Akun runner non-admin role dengan UAC aktif (EnableLUA=1). Jadi editor Haiwell **didesain selalu berjalan sebagai Administrator**; tidak ada jalur medium yang didukung vendor. Tidak mengubah UAC, compatibility flags, manifest, atau registry.

## UIA evidence

Inspeksi read-only terikat ProcessId=39016, exit code 0, actionsInvoked=0. Hanya root window yang berhasil diterima; tidak ada menu/button/tree/tab/combo yang dikembalikan oleh inspeksi descendants terfilter. Ini belum membuktikan kontrol tidak mendukung UIA; privilege mismatch membatasi kesimpulan.

Tidak ada selector actionable yang dapat dinyatakan terverifikasi. Tidak ada screenshot, klik, keyboard, pemanggilan InvokePattern, atau input ke proyek pengguna.

## Isolation and capability gates

| Gate | Result |
| --- | --- |
| Executable/version identity | Observed |
| Desktop input Default | Observed pada waktu probe |
| Owned fresh editor process | Observed |
| Equal privilege runner/editor | FAIL: Medium vs High |
| Actionable UIA controls | Not established |
| New fixture/project path | Not created |
| Isolated profile/runtime/output | Not established |
| Project extension/model/layout | Not established |
| Tag/screen/script import | Not established |
| Vendor compile/read-back | Not run |
| Runtime simulation | Not run |

## Required prerequisite

Butuh runner Windows interaktif yang **secara eksplisit disediakan dan diizinkan pengguna** dengan privilege setara editor, atau sesi editor yang benar-benar berjalan medium melalui cara vendor yang didukung. Persetujuan desain sebelumnya menetapkan tidak elevasi; izin itu tidak diperluas diam-diam.

Runner elevated memiliki kewenangan administratif host; tidak boleh dibuat menjadi arbitrary command endpoint atau digunakan untuk aplikasi/perangkat lain. Jika pengguna memilih jalur runner setara, perlu review batas operasi, autentikasi lokal dan proses/fixture root sebelum koneksi. Agen tidak mencoba bypass privilege atau mengubah sistem.

Editor PID 39016 ditinggalkan terbuka pada titik inspeksi. Agen belum mengirim close/kill melintasi privilege boundary. Tidak ada file native test yang perlu disimpan dan tidak ada simulator milik sesi yang berjalan.

## Reachable deliverables

Riset, provenance, spesifikasi, rencana implementasi, dan bukti blocker tersedia. Task logika fixture, native project, dan MCP packaging tetap menunggu gate ini; tidak membuat stub untuk menutupi ketidaklengkapan.

## Pemeriksaan alternatif non-elevated

Pemeriksaan read-only pada key AppCompatFlags/Layers HKCU dan HKLM untuk path executable yang telah dikanonisasi tidak menemukan flag khusus target. Environment __COMPAT_LAYER juga kosong; probe final exit 0 tanpa stderr. Tidak ada flag yang dihapus atau diubah. Ini tidak menjelaskan seluruh mekanisme peluncuran dan tidak memberi jalur vendor medium yang sudah terbukti.

## Tindak lanjut yang disetujui pengguna

Pengguna menyetujui persiapan runner yang akan dijalankan manual. `tools/haiwell/Inspect-HaiwellEditor.ps1` kini tersedia sebagai probe sekali jalan read-only, tanpa bridge atau self-elevation. Instruksi ada di README.md; hasil unit test, smoke refusal dan checksum ada di haiwell-runner-verification.md.

Persetujuan ini tidak berarti runner sudah dijalankan elevated. Proyek native masih menunggu report manual, pemeriksaan kontrol dan pembuktian isolasi. Jangan menjalankan native write hanya karena runner telah tersedia.

## Analisis ulang 2026-10-28

- Tidak ada proses Scada.Develop/Runtime/CloudRuntime/HMI yang berjalan. PID 39016 sudah tidak ada; runner melapor `TARGET_NOT_RUNNING`, exit 3, actionsInvoked=0. Penutupnya tidak diamati oleh agen.
- `outputs/haiwell-editor-inspection.json` tidak ada; runner manual belum dijalankan atau report-nya tidak disimpan di lokasi itu.
- Belum ada folder `examples/`; proyek native belum pernah dibuat.
- Format: `SystemWindow/*.hwExport` adalah XML teks (`HwExportModel`, `Windows/Versions=3`, `WindowAndDocumentModel`, ukuran window, `UsingVariables`). Ini format ekspor layar yang dapat dibaca; impor ke editor dan round-trip belum diuji.
- `Resources/app/project/project.hsr` (paket runtime hasil compile, 17,2 MB) bukan ZIP dan tidak berupa teks; header byte acak menunjukkan terkompresi/terenkripsi. Tidak dicoba didekode.
