# Pemeriksaan keamanan: vaveinn/TIA-HMI-MCP

Tanggal: 2026-10-28. Commit yang diperiksa: `051f9f31be076afdbb30f9af7de56fc683bb3f31` (satu-satunya commit, 2026-09-29, unsigned). Clone sementara memakai `core.hooksPath=/dev/null`. Tidak ada kode repo yang dijalankan, diinstal, atau didaftarkan sebagai MCP.

## Kesimpulan

**Tidak ditemukan perilaku berbahaya.** Tidak ada akses jaringan, pencurian data, persistence, kode tersamar, atau instruksi tersembunyi untuk agen. **Namun repo ini belum layak dipasang tanpa syarat:** tidak ada lisensi, dependensi tidak dipin, dan beberapa tool MCP-nya cukup kuat untuk merusak proyek TIA bila dipanggil keliru. Kegunaannya juga terbatas untuk proyek ini: hanya Siemens TIA Portal **V21** dengan panel **WinCC Unified**; Haiwell tidak dicakup sama sekali.

SkillSpector v2.12.0 (`--no-llm`): skor **27/100, MEDIUM, CAUTION**. Masih di bawah ambang blokir (HIGH/CRITICAL atau skor >50). Cakupan scan 87% (20 dari 23 file diperiksa penuh; 3 terpotong batas output/parser). Semua 15 temuan saya telusuri manual di bawah.

## Temuan SkillSpector

| ID | Jumlah | Lokasi | Penilaian |
| --- | --- | --- | --- |
| AST4 MEDIUM | 2 | `tests/test_mcp_protocol.py:29`, `tools/raw_call.py:38` | `subprocess.Popen([sys.executable, server.py])` dengan argumen list tetap, tanpa shell, untuk mengetes server lewat stdio. Wajar. **Peringatan:** `test_mcp_protocol.py` menutup proyek TIA yang terbuka tanpa menyimpan (README mengakuinya). |
| SC1/SC4 LOW | 8 | `requirements.txt`, `pyproject.toml` | Dependensi hanya batas bawah (`pythonnet>=3.2`, `mcp>=2.2`, `pillow>=10`). Ketiganya paket asli (pythonnet: .NET Foundation; mcp: SDK resmi MCP 2.3.0; Pillow). Tidak ada typosquat atau install hook, tetapi versi bisa berubah tiap kali instal. |
| AST7 LOW | 5 | `tia_openness.py:308,816,873,960,1098` | `getattr` dinamis untuk membaca properti objek Openness; nama datang dari tool atau metadata TIA. Tidak mengeksekusi kode. Baris 959 `importlib.import_module(clr_type.Namespace)` hanya memuat namespace CLR dari tipe Siemens yang sudah dimuat. |

## Pemeriksaan manual

- **Jaringan:** tidak ada `requests`, `urllib`, `socket`, `httpx`, atau URL di kode.
- **Rahasia/env:** hanya membaca `TIA_OPENNESS_API_DIR`, `TIA_OPENNESS_EXTRA_DIRS`, `TIA_PROJECT_PATH`, dan `ProgramFiles`. Registry dibaca (HKLM Uninstall) untuk menemukan instalasi TIA; tidak ada penulisan registry.
- **Teks tersembunyi:** nol karakter zero-width/bidi, nol blob mirip base64, nol frasa prompt injection. Instruksi server (`server.py:22-55`) hanya alur kerja TIA biasa dan menyuruh agen bertanya ke pengguna sebelum membuat panel.
- **Penulisan file:** PNG di folder temp (`tia_layout_<nama>.png`, nama disanitasi) dan ekspor XLSX tag ke folder yang dipilih pemanggil. Tidak ada penghapusan file.
- **Pemuatan DLL:** menambahkan folder TIA ke `PATH` dan memuat assembly Siemens dari folder hasil registry atau dari `TIA_OPENNESS_EXTRA_DIRS`. Siapa pun yang bisa mengubah variabel itu bisa membuat server memuat DLL lain. Risiko rendah bila environment milik sendiri.
- **Kontrol yang baik:** tidak memanggil `SetAttribute` yang bisa membuat TIA crash, tidak menutup proyek yang dibuka pengguna, tidak menyimpan otomatis, semua panggilan Openness dijalankan di satu thread.

## Risiko operasional (yang paling relevan)

1. **`tia_delete(path)`** menghapus objek HMI apa pun (layar, tag, tabel, koneksi) tanpa konfirmasi atau dry-run. Kebalikan dari server TIA yang sudah Anda pakai, yang memakai `dryRun=true` sebagai default.
2. **`tia_set_attributes`** bisa menulis properti apa pun pada objek apa pun yang bisa dijangkau path.
3. **`tia_disconnect(save=True)`** dan `tia_save_project` mempersistenkan perubahan agen.
4. **`tia_export_tags(directory)`** menerima direktori bebas dan membuatnya bila belum ada.
5. Tidak ada tool download/online ke PLC atau panel. Ini membatasi dampaknya ke file proyek.

## Lisensi dan asal-usul

- **Tidak ada file LICENSE**; GitHub API `license: null`. Secara hukum, kode tanpa lisensi tidak memberi izin pakai ulang, modifikasi, atau distribusi. Jangan salin kodenya ke repo `multi-hmi-agent` tanpa izin tertulis pemilik.
- Satu commit, akun pribadi (`vaveinn`), 2 star, 2 fork, tanpa tag atau release. Commit tidak ditandatangani.
- README menyebut verifikasi pada V21 + MTP700 Unified Basic. Belum diverifikasi di mesin ini, yang terpasang TIA **V20** (dari bootstrap MCP TIA sebelumnya).

## Rekomendasi

- **Aman untuk dipelajari** sebagai referensi pola, terutama `docs/API-NOTES.md` (jebakan Openness untuk WinCC Unified) dan layout checker offline (`layout.py`).
- **Jangan dipasang** sebagai MCP di mesin ini sekarang: butuh TIA V21 (yang terpasang V20) dan panel Unified. Server TIA MCP yang sudah terpasang mencatat bahwa pada V20 koneksi HMI-PLC terintegrasi tidak tersedia.
- Kalau nanti tetap dipasang: pin versi (`pythonnet==3.2.1`, `mcp==2.3.0`, Pillow versi tertentu), jalankan di proyek salinan, matikan atau minta konfirmasi untuk `tia_delete`, jangan jalankan `tests/test_mcp_protocol.py` saat ada pekerjaan yang belum disimpan, dan minta lisensi ke pemilik.
- Untuk repo multibrand: ide yang layak ditiru (dengan implementasi sendiri) adalah **cek layout offline + render PNG**, karena editor HMI umumnya tidak bisa diambil screenshot-nya lewat API.

## Artefak

Laporan JSON SkillSpector dan clone sementara ada di `/tmp/tia-hmi-mcp-review.*` dan dihapus setelah pemeriksaan.
