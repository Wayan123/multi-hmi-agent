# multi-hmi-agent

[English](README.md) · [Roadmap](ROADMAP.md) · [Kontribusi](CONTRIBUTING.id.md) · [Keamanan](SECURITY.md)

Periksa layar HMI lewat Model Context Protocol (MCP), atau gunakan program Windows terpisah untuk membuat dan menguji proyek latihan Weintek. Server bawaan tidak bisa mengendalikan editor. Kedua server tidak terhubung ke PLC atau HMI fisik.

| Editor | Fungsi offline | Batas |
| --- | --- | --- |
| Weintek EasyBuilder Pro | Membuat proyek cMT3071 dari kosong, mengubah objek tertentu pada salinan, kompilasi dengan font, baca ulang properti dan simulasi lokal | Dengan pengawasan operator, hanya versi Inggris 6.10.01.371s. [Bukti native](docs/operations/weintek-offline.md) |
| Haiwell SCADA | Membaca layar `.hwExport`, memeriksa tata letak dan membuat pratinjau | [Penulisan native ditunda](docs/operations/haiwell-native-probe.md) |
| Omron NB-Designer | Membaca layar `.nbp` / `.whe` dan memeriksa tata letak | [Paket sumber](docs/operations/omron-nb-offline.md), bukan proyek NB yang sudah dikompilasi |

Format Kinco, Delta DOPSoft dan Mitsubishi GT Designer3 belum didukung. Proyek ini belum dirilis. Simulasi yang berhasil bukan bukti bahwa mesin aman dijalankan.

**Omron + Weintek:** [Pratinjau enam lampu CP2E](docs/operations/weintek-offline.md#cp2e-six-lamp-replay) memakai contoh PLC lokal. Bandingkan arsip pengamatan simulator dengan model ladder tanpa membuka editor. Indikator ini menampilkan simulasi perintah keluaran, bukan umpan balik fisik.

## Mulai menggunakan MCP

Gunakan Python 3.10+ dari direktori utama proyek. Daftarkan **satu** perintah per server stdio di klien MCP. Daftar tool dan pratinjau tangki bisa digunakan tanpa memasang paket dari direktori sumber.

| Tujuan | Perintah | Panggilan pertama |
| --- | --- | --- |
| Membaca dan memeriksa layar | `python -m hmi_agent` | `hmi_list_backends` dengan `{}` |
| Pratinjau proyek latihan | `python -m hmi_agent.weintek_writer --process` | `weintek_preview_process` dengan `{}` |

Keduanya menggunakan MCP `2025-06-18` melalui stdio dan menunggu masukan JSON-RPC, bukan koneksi peramban. `python -m pip install .` menyediakan perintah `multi-hmi-agent` dan `weintek-writer`. Pilih `.[render]` untuk PNG (Python 3.11+ dan Pillow 13+) atau `.[weintek]` untuk dependensi otomasi Windows. Perangkat lunak vendor tidak disertakan.

Server pembaca juga menyediakan `hmi_read_project`, `hmi_check_layout` dan tiga tool Weintek untuk rencana enam lampu, pemeriksaan lampu dan jejak simulasi. Tool tersebut tidak membongkar berkas biner Weintek.

## Contoh tangki empat layar

![Simulasi Weintek: perubahan resep, tren level dan pengakuan alarm](docs/demo/weintek-tank.gif)

*Rangkaian tangkapan simulasi offline EasyBuilder Pro yang dikendalikan lewat MCP, bukan rekaman kontinu. Tidak ada PLC atau panel fisik yang terhubung.*

Contoh permintaan kepada klien MCP: **Tampilkan pratinjau tangki Weintek lokal. Sebutkan navigasi, ambang alarm dan nilai resep tanpa membuka editor.**

Overview, Alarms, Trend dan Recipes memakai satu nilai level lokal. Tombol Apply menerapkan resep 20%, 50% atau 80%. Alarm aktif di atas 70%. ACK mengakui alarm tanpa menurunkan level. Grafik merekam level setiap detik.

Penulisan membutuhkan izin eksplisit, folder kerja lokal yang disetujui, Windows dengan hak pengguna biasa, layar 1920×1080 dan skala 100%. Ikuti [prosedur operator](skills/weintek-easybuilder-pro/SKILL.md). Jangan gunakan PC sejak sepuluh detik sebelum mulai hingga proses selesai. Pratinjau harus sesuai dalam sesi yang sama. Jangan otomatis mengulang penulisan yang gagal.

**Peringatan:** editor simulasi dapat keluar dengan kode 10 dan runtime 62097 walau viewer keluar dengan kode 0. Lihat [hasil uji pembanding](outputs/weintek-exit-evidence.md). Crash editor saat penulisan atau baca ulang tetap dianggap gagal.

## Riset dan contoh terkait

- [Tangki Weintek: resep, tren dan alarm](outputs/weintek-process-trainer.md)
- [Binding baca-saja Omron](examples/omron/README.md)
- [Bukti probe native dan blocker](docs/operations/haiwell-native-probe.md)
- [Verifikasi runner](docs/operations/haiwell-runner-verification.md)
- [Jalur A: langkah seed dan impor](docs/operations/haiwell-path-a-import.md)
- [HMI agent multibrand: cara kerja, aturan cek, dukungan brand](docs/operations/hmi-agent-multibrand.md)
- [Pemeriksaan keamanan TIA-HMI-MCP](outputs/security-review-tia-hmi-mcp.md)
- [Peta sinyal conveyor HMI ↔ PLC](docs/conveyor-signals.id.md)
- [Roadmap](ROADMAP.md) dan [Changelog](CHANGELOG.md)

Software yang teramati: HaiwellScada3 paket 3.50.1.19, executable Scada.Develop.exe versi file 1.0.9694.39898. Tidak mengklaim ini versi vendor terbaru.

<details>
<summary>Haiwell: pemeriksaan editor dan ekspor</summary>

### Mengapa agen tidak mengendalikan editor Haiwell

Manifest `Scada.Develop.exe` meminta `requireAdministrator`, jadi editor selalu berjalan High integrity, sedangkan agen Medium. Windows membatasi proses Medium dari membaca/menggerakkan UI proses High; UIA hanya mengembalikan root window. Pengguna memilih **jalur A**: agen menghasilkan file, pengguna mengimpor dan menjalankannya di editor. Runner inspeksi di bawah tetap tersedia sebagai alat diagnostik opsional; bukan bagian wajib jalur A.

## Jalur A

- `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` — script task 100 ms, state machine conveyor.
- `examples/haiwell/Haiwell_Conveyor_Test/tags.csv` — 13 tag internal.
- `tools/haiwell/hwexport.py` — pembaca `.hwExport` read-only: `python3 tools/haiwell/hwexport.py file.hwExport`.

Generator `.hwExport` sengaja belum dibuat. Semua 80 file bawaan Haiwell tidak berisi variable group atau task, sehingga field wajibnya belum diketahui. Langkah seed di [haiwell-path-a-import.md](docs/operations/haiwell-path-a-import.md) memberi contoh nyata dari editor Anda.

## Runner inspeksi sekali jalan

File: [`tools/haiwell/Inspect-HaiwellEditor.ps1`](tools/haiwell/Inspect-HaiwellEditor.ps1).

- Memeriksa PID, waktu mulai proses (untuk menolak PID yang dipakai ulang), executable Haiwell di lokasi instalasi standar, privilege setara dan desktop Default.
- Hanya membaca control tree dan daftar pattern; tidak Invoke, click, type, membuka/menyimpan proyek, compile, atau menjalankan simulator.
- Tidak self-elevate, membuka port/pipe/service, mengubah registry/UAC, memasang dependensi, menulis file, atau menerima command/path executable bebas.
- JSON hanya ke stdout. Penyimpanan report melalui pipeline dilakukan secara eksplisit oleh pengguna.
- Tidak merekam ValuePattern, isi dokumen, screenshot, password, atau input text. Accessible name window/menu/tree masih dapat memuat informasi proyek; **review privasi sebelum membagikan report**.
- Batas traversal 500 kontrol, depth 6, pemeriksaan waktu antar-call 15 detik. Provider UIA yang hang dapat melampaui batas karena sebuah call sinkron tidak dapat diputus oleh deadline antar-call. Hentikan proses probe sendiri jika hang; jangan mematikan editor/proses lain.
- `INSPECTION_COMPLETE` berarti kontrol teramati, bukan create/compile/simulation berhasil. `coverage.truncated=true` berarti hasil tidak lengkap.

### Menjalankan manual

Baca script sebelum menjalankannya. Jangan membuat endpoint administrator permanen dan jangan menurunkan execution policy sistem. Gunakan Windows PowerShell baru yang Anda buka sendiri sebagai Administrator hanya untuk probe ini; agen tidak memicu UAC.

Editor dari probe pertama (PID `39016`) sudah tertutup. Buka Haiwell SCADA sendiri (UAC akan meminta izin karena manifest `requireAdministrator`), lalu ambil PID dan start ticks yang baru dengan perintah identifikasi di bawah. Jangan pakai identitas lama.

Di shell Administrator, identifikasi editor test yang baru dibuka (read-only):

```powershell
Get-Process -Name Scada.Develop | Select-Object Id, MainWindowTitle,
  @{Name='StartUtcTicks';Expression={$_.StartTime.ToUniversalTime().Ticks.ToString()}}
```

Lalu ganti `<PID>` dan `<TICKS>` dengan nilai itu:

```powershell
Set-Location '<folder checkout repo ini>'
.\tools\haiwell\Inspect-HaiwellEditor.ps1 `
  -TargetProcessId <PID> `
  -ExpectedStartUtcTicks <TICKS> |
  Out-File -Encoding utf8 .\outputs\haiwell-editor-inspection.json
$LASTEXITCODE
```

Tidak ada `-ExecutionPolicy Bypass`. Jika kebijakan mesin memblokir script, jangan mengubah policy tanpa izin terpisah. Pilih editor test yang benar, jangan instance proyek produksi.

Setelah selesai, tutup shell Administrator. Review JSON lokal sebelum dibagikan. Laporkan bahwa runner sudah dijalankan agar kontrol, impor, dan isolasi dapat dievaluasi sebelum aksi tulis native berikutnya.

### Exit status

| Exit | Makna |
| --- | --- |
| 0 | Inspeksi menemukan kontrol actionable; periksa coverage |
| 2 | Privilege runner dan editor berbeda |
| 3 | Proses hilang, bukan executable yang diizinkan, atau waktu mulai berbeda |
| 4 | Desktop/window target tidak tersedia |
| 5 | Tidak ada kontrol actionable yang teramati |
| 6 | Probe gagal; tidak mengembalikan raw exception yang mungkin berisi data privat |

</details>

## Pengujian

Pasang dukungan grafis dengan `python -m pip install ".[render]"` untuk tes trainer NB. Gunakan DejaVu Sans reguler dan tebal di Linux atau Arial di Windows.

Tes runner butuh Windows PowerShell (dilewati bila tidak ada); tidak perlu elevasi. Tes inspector membaca file vendor dari instalasi Haiwell (dilewati bila tidak terpasang). Tes conveyor butuh Node 18+.

```bash
python3 -m unittest discover -s tests -v
node --test tests/*.test.cjs
```

CI menjalankan kedua suite di Ubuntu dan Windows dengan Python 3.11 dan 3.13, serta memeriksa MCP dasar secara terpisah di Python 3.10. Tes yang memerlukan berkas vendor dilewati jika berkas tidak ada. Di WSL, jalankan tes PowerShell dari drive Windows jika kebijakan menolak skrip melalui jalur UNC. Jangan longgarkan kebijakan itu.

Di Windows gunakan `python` sebagai pengganti `python3`. Tes conveyor menjalankan teks script task yang sama yang akan ditempel ke editor, bukan salinan. Ini membuktikan logika, **bukan** bahwa interpreter Haiwell menerima script; itu baru terbukti setelah compile di editor.

## Batas keselamatan dan publikasi

Simpan proyek, tangkapan layar, dump memori dan bukti mentah secara privat. E-stop conveyor adalah simulasi status, bukan fungsi keselamatan. Jangan mendistribusikan perangkat lunak atau manual vendor maupun data pelanggan. Lihat [kebijakan keamanan](SECURITY.md) dan [catatan perubahan](CHANGELOG.md).

## Terkait

[multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) menjadi sumber logika dan alamat sinyal PLC. [Pemetaan conveyor](examples/conveyor/signals.csv) dan [catatan sinyal](docs/conveyor-signals.id.md) adalah contoh offline, bukan izin untuk menulis ke PLC.

## Lisensi

Apache-2.0, lihat [LICENSE](LICENSE) dan [NOTICE](NOTICE).
