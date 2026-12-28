# multi-hmi-agent

[English](README.md) · [Roadmap](ROADMAP.md) · [Kontribusi](CONTRIBUTING.id.md) · [Keamanan](SECURITY.md)

Tampilkan nilai PLC di halaman web yang hanya membaca, periksa layar HMI lewat Model Context Protocol (MCP), buat kandidat ekspor offline Haiwell atau bangun proyek latihan Weintek di Windows. Server MCP bawaan tidak bisa mengendalikan editor. Tidak ada server MCP yang terhubung ke PLC atau HMI fisik.

| Editor | Fungsi offline | Batas |
| --- | --- | --- |
| Weintek EasyBuilder Pro | Membuat proyek cMT3071 dari kosong, mengubah objek tertentu pada salinan, kompilasi dengan font, baca ulang properti dan simulasi lokal | Dengan pengawasan operator, hanya versi Inggris 6.10.01.371s. [Bukti native](docs/operations/weintek-offline.md) |
| Haiwell SCADA | [Impor delapan layar rumah kaca atau enam lampu CP2E](examples/haiwell/README.id.md), periksa tata letak dan [buat ekspor CP2E](#haiwell-cp2e) | Operator melaporkan impor manual berhasil. Belum ada impor otomatis, simulasi terverifikasi atau data langsung. |
| Omron NB-Designer | Membaca layar `.nbp` / `.whe` dan memeriksa tata letak | [Paket sumber](docs/operations/omron-nb-offline.md), bukan proyek NB yang sudah dikompilasi |

Format Kinco, Delta DOPSoft dan Mitsubishi GT Designer3 belum didukung. Ini rilis awal (0.x), jadi tool dan opsinya masih bisa berubah. Simulasi yang berhasil bukan bukti bahwa mesin aman dijalankan.

**Node-RED:** [Satu HMI web untuk tujuh PLC](examples/nodered/multi-plc/README.id.md) (Siemens, dua keluarga Omron, Mitsubishi, Delta, CODESYS, dan Beckhoff). HMI ini hanya membaca. Anda juga bisa [menampilkan sinyal Anda sendiri](examples/nodered/multi-plc/README.id.md#menampilkan-sinyal-anda-sendiri) dari daftar CSV, lewat perintah atau tool MCP `nodered_build_flows`. Nilainya bisa ditampilkan dalam satuan sebenarnya, nilai yang ditandai tidak valid oleh PLC bisa disembunyikan, alarm bisa muncul untuk batas nilai dan sensor yang rusak, dan grafik tren menampilkan satu jam terakhir. Sudah diperiksa dengan runtime CODESYS Control Win, usermode runtime TwinCAT, dan simulator yang disertakan, belum dengan hardware PLC.

Untuk mencobanya tanpa PLC, pasang Node.js 22.9 atau lebih baru dan jalankan ini di `examples/nodered/multi-plc`. Lalu buka <http://127.0.0.1:1880/dashboard/lines>.

```sh
npm ci --ignore-scripts
npm run demo
```

[![Dashboard Node-RED dengan tujuh line PLC simulasi](examples/nodered/multi-plc/lines.png)](examples/nodered/multi-plc/README.id.md)

**Omron + Weintek:** [Pratinjau enam lampu CP2E](docs/operations/weintek-offline.md#cp2e-six-lamp-replay) memakai contoh PLC lokal. Bandingkan arsip pengamatan simulator dengan model ladder tanpa membuka editor. Indikator ini menampilkan simulasi perintah keluaran, bukan umpan balik fisik.

## Mulai menggunakan MCP

Gunakan Python 3.10+ dari direktori utama proyek. Daftarkan **satu** perintah per server stdio di klien MCP. Daftar tool dan pratinjau tangki bisa digunakan tanpa memasang paket dari direktori sumber.

| Tujuan | Perintah | Panggilan pertama |
| --- | --- | --- |
| Membaca dan memeriksa layar | `python -m hmi_agent` | `hmi_list_backends` dengan `{}` |
| Membuat halaman Node-RED dari daftar sinyal | `python -m hmi_agent --nodered-output <folder yang sudah ada>` | `nodered_build_flows` dengan `{"lists": {"delta": "signals.csv"}}` |
| Pratinjau proyek latihan | `python -m hmi_agent.weintek_writer --process` | `weintek_preview_process` dengan `{}` |

Server menggunakan MCP `2025-06-18` melalui stdio dan menunggu masukan JSON-RPC, bukan koneksi peramban. `python -m pip install .` menyediakan perintah `multi-hmi-agent`, `haiwell-export` dan `weintek-writer`. Di Ubuntu 22.04, pasang di lingkungan virtual: `pip` 22.0.2 bawaan sistem malah memasang paket kosong bernama `UNKNOWN`. Pilih `.[render]` untuk PNG dan ekspor Haiwell (Python 3.11+ dan Pillow 13+) atau `.[weintek]` untuk otomasi Windows. Perangkat lunak vendor tidak disertakan.

Server pembaca juga menyediakan `hmi_read_project`, `hmi_check_layout` dan tiga tool Weintek untuk rencana enam lampu, pemeriksaan lampu dan jejak simulasi. Tool tersebut tidak membongkar berkas biner Weintek. Tanpa `--nodered-output`, `nodered_build_flows` hanya memeriksa daftar. Tool ini membutuhkan Node.js 22.9 atau lebih baru dan salinan repositori ini.

## Haiwell CP2E

**Untuk mencoba layar tanpa Python atau MCP**, ikuti [panduan impor bergambar untuk PC](examples/haiwell/README.id.md). Simpan proyek lokal `.hwdev` baru dahulu, lalu klik kanan **Display → Import** di pohon proyek. Dialog **Save As** tidak menampilkan berkas `.hwExport`.

**Untuk membuat ulang layar lampu 1920×1080**, tambahkan `--pc-display` pada kedua peluncuran di bawah. Profil ini menghasilkan `Main_display.hwExport` dengan enam indikator internal tanpa task. Hilangkan opsi itu untuk versi putar ulang 1024×480.

Jalankan `python -m hmi_agent.haiwell_writer --cp2e-source <direktori-absolut-contoh>` dengan [contoh bolak-balik](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/cp2e-e20dr-a-six-lamps-ping-pong). Panggil `haiwell_preview_cp2e` dengan `{}`. Periksa enam label CIO, pengikatan internal `$Sim` dan periode task. Untuk satu ekspor, jalankan dengan `--allow-write --root <direktori-absolut-yang-sudah-ada>` di luar contoh PLC. Ulangi pratinjau, lalu panggil `haiwell_export_cp2e` dengan `{}`. Jika ekspor gagal, izin tersebut tetap terpakai.

Untuk versi putar ulang, server memeriksa tujuh indikator baca-saja dan mengembalikan hash berkas. `tags.csv` mencatat delapan tag internal. `preview-lamp03.svg` adalah ilustrasi lampu 03, bukan tangkapan layar. Skrip `replay.task.js` memerlukan task siklik 100 ms dan **belum dijadwalkan** oleh XML. Uji 51 langkah secara offline dengan `node --test tests/haiwell_replay.test.cjs`. Uji tersebut tidak memverifikasi eksekusi skrip di Haiwell.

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

`Scada.Develop.exe` memerlukan hak Administrator. Agen biasa menolak pemeriksaan karena hak akses berbeda. Saat operator menjalankan UI Automation dengan hak setara pada 3.50.1.19, hasilnya 44 panel, dua jendela, dan nol kontrol yang bisa dioperasikan. [Riset akses native](outputs/haiwell-native-access.md) membedakan pemeriksaan ini dari penulisan proyek.

### Memeriksa halaman awal berbahasa Inggris tanpa klik

1. Buka satu editor uji 3.50.1.19 pada halaman awal tanpa proyek atau dialog. Jangan minimalkan atau gunakan editor selama pemeriksaan. Tinjau skrip dan cocokkan hash dengan salinan yang ditinjau. Di **Windows PowerShell 5.1** baru yang dibuka operator dengan hak setara editor, jalankan `.\tools\haiwell\Inspect-HaiwellEditor.ps1 -StartPage` dari folder repo, lalu tutup PowerShell. Skrip mengunci PID dan waktu mulai secara otomatis, lalu memeriksa executable, sesi, desktop, jendela dan judul. Jangan jalankan MCP sebagai Administrator atau mengubah kebijakan Windows.
2. Hasil `native` hanya berisi jumlah dan label yang dikenal dari menu standar serta MSAA. Exit 0 berarti label teramati, 5 berarti tidak ditemukan. Keduanya bukan bukti tombol bisa ditekan. `errors` atau `truncated` menandakan hasil parsial. Batas: 500 HWND, 500 simpul aksesibilitas, kedalaman 6, pemeriksaan waktu antar-panggilan 15 detik. Panggilan sinkron bisa macet.
3. Opsional: potong **hanya** baris menu menjadi PNG lokal tepercaya (tinggi 12–128 px, rasio minimal 6:1, lebar maksimal 4096 px dan ukuran maksimal 512 KiB). Di Windows PowerShell biasa jalankan `.\tools\haiwell\Read-HaiwellMenu.ps1 -MenuPng 'C:\work\menu.png'`. Perlu OCR bahasa Inggris Windows. Skrip tidak merekam layar dan hanya menghasilkan label `ocr` yang dikenal. Exit 5 berarti tidak ada label, 6 berarti masukan tidak valid atau OCR tidak tersedia/gagal.
4. Kirim salah satu objek JSON atau gabungkan kedua kuncinya ke `haiwell_assess_start_page` di server stdio bawaan. Jangan kirim laporan UIA, lokasi file, gambar atau objek error. Kecocokan label tidak membuktikan kesamaan sesi, target klik atau izin tulis.

### Uji menu dengan pendampingan operator (bukan perintah MCP)

Tinjau `tools/haiwell/Test-HaiwellProjectMenu.ps1` beserta skrip inspeksi di folder yang sama pada salinan tepercaya. Gunakan Windows PowerShell 5.1 baru dengan hak setara editor. Buka satu halaman awal kosong 3.50.1.19 berbahasa Inggris tanpa proyek. Jalankan `.\tools\haiwell\Test-HaiwellProjectMenu.ps1` untuk memeriksa selector Project saja. Untuk uji dengan izin eksplisit pilih **satu** mode: `-Mode OpenMenu` membuka Project dan memeriksa submenu, sedangkan `-Mode OpenDialog` melanjutkan ke New project. Mulai setiap pengujian dari halaman kosong dan shell baru.

Saat muncul `2/4`, klik sekali bagian kosong bilah judul Haiwell dalam 45 detik lalu jangan gunakan PC sampai hasil keluar. Skrip tidak mengambil alih fokus. Skrip memerlukan dua detik tanpa input, pemilik jendela yang sesuai, menu pendamping, dan satu target MSAA aktif. Skrip tidak menekan OK. Periksa kode hasil sebelum menutup menu atau menekan **Cancel** sendiri. Jika gagal, periksa tampilan sebelum mengambil tindakan; jangan mengulangi aksi yang mungkin sudah terjadi. Panggilan sinkron bisa macet. Tidak ada klik koordinat, injeksi tombol, penulisan proyek, atau perintah perangkat.

### Proyek PC offline dengan pendampingan operator

Dari halaman awal kosong berbahasa Inggris, tinjau `tools/haiwell/New-HaiwellOfflinePC.ps1` dan dua skrip pendukung yang diperiksa hashnya. Gunakan proses Windows PowerShell 5.1 baru setiap kali. **Semua mode membuka dialog.** Pada `2/4`, aktifkan editor sekali seperti di atas, lalu jangan gunakan PC hingga hasil JSON keluar. Runner tidak menerima lokasi file, perintah bebas atau konfigurasi koneksi.

- `-Mode Inspect` (bawaan): laporkan jenis kontrol dan label yang dikenal tanpa mengedit kolom.
- `-Mode Configure`: pilih PC, 1920x1080, sudut 0 dan nama `CP2E_Ping_Pong_Offline`. Akses LAN harus sudah mati. Baca ulang kolom lalu berhenti sebelum OK.
- `-Mode Create` masih eksperimental. Hanya dengan izin membuat proyek uji, baca ulang profil sebelum satu percobaan OK. Exit 7 meminta pemeriksaan operator, **bukan pengulangan**. Setelah percobaan konfirmasi otomatis, profil sempat menunjukkan B7H. Kolom dialog yang sesuai atau nama file sementara bukan bukti proyek sudah benar.

**Jalur terverifikasi:** gunakan `Configure`, periksa kelima nilai di layar, lalu konfirmasikan New project sendiri. Tinjau **Font replacement** bila muncul. Jangan memasang font atau menyetujui perubahan global. Pilih Cancel jika muncul **Add device**. Periksa **Project profile**: `CP2E_Ping_Pong_Offline`, PC, 1920×1080, lokal saja, tanpa perangkat. Haiwell dapat menulis data sementara. Runner tidak memilih perangkat, menghubungkan, menyimpan, menimpa, mengompilasi, atau menyimulasikan proyek.

Alat operator lokal ini terpisah dari MCP. Verifikasi kolom dialog bukan bukti proyek sudah tersimpan dan dibuka ulang.

## Jalur A

- `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` — script task 100 ms, state machine conveyor.
- `examples/haiwell/Haiwell_Conveyor_Test/tags.csv` — 13 tag internal.
- `tools/haiwell/hwexport.py` — pembaca `.hwExport` read-only: `python3 tools/haiwell/hwexport.py file.hwExport`.

Conveyor masih membutuhkan [ekspor seed](docs/operations/haiwell-path-a-import.md). Tidak satu pun dari 80 layar bawaan memperlihatkan cara editor mengekspor grup variabel atau task. Kandidat CP2E belum membuktikan format tersebut.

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

`scripts/instabox-ci.sh` menjalankan bagian Linux dari CI untuk satu komit di sandbox [instabox](https://instabox.sh) milik Anda. Pemeriksaan Windows tetap memerlukan GitHub Actions atau komputer Windows.

CI menjalankan kedua suite di Ubuntu dan Windows dengan Python 3.11 dan 3.13, serta memeriksa MCP dasar secara terpisah di Python 3.10. Tes yang memerlukan berkas vendor dilewati jika berkas tidak ada. Di WSL, jalankan tes PowerShell dari drive Windows jika kebijakan menolak skrip melalui jalur UNC. Jangan longgarkan kebijakan itu.

Di Windows gunakan `python` sebagai pengganti `python3`. Tes conveyor menjalankan teks script task yang sama yang akan ditempel ke editor, bukan salinan. Ini membuktikan logika, **bukan** bahwa interpreter Haiwell menerima script; itu baru terbukti setelah compile di editor.

## Batas keselamatan dan publikasi

Simpan proyek, tangkapan layar, dump memori dan bukti mentah secara privat. E-stop conveyor adalah simulasi status, bukan fungsi keselamatan. Jangan mendistribusikan perangkat lunak atau manual vendor maupun data pelanggan. Lihat [kebijakan keamanan](SECURITY.md) dan [catatan perubahan](CHANGELOG.md).

## Terkait

[multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) menjadi sumber logika dan alamat sinyal PLC. [Pemetaan conveyor](examples/conveyor/signals.csv) dan [catatan sinyal](docs/conveyor-signals.id.md) adalah contoh offline, bukan izin untuk menulis ke PLC.

## Lisensi

Apache-2.0, lihat [LICENSE](LICENSE) dan [NOTICE](NOTICE).
