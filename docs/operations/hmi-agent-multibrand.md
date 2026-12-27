# HMI agent multibrand — cara kerja

Pola diadaptasi dari [vaveinn/TIA-HMI-MCP](https://github.com/vaveinn/TIA-HMI-MCP) (commit `051f9f3`). Repo itu **tidak berlisensi**, jadi yang diambil hanya idenya; semua kode di `hmi_agent/` ditulis ulang dari nol. Pemeriksaan keamanannya ada di [security-review-tia-hmi-mcp.md](../../outputs/security-review-tia-hmi-mcp.md).

## Pola yang diambil

1. **Baca layar ke data netral.** Setiap brand punya adapter yang mengubah file proyek menjadi `Screen` dan `Item` (`hmi_agent/model.py`). Item punya `role` (button, field, display, lamp, text, shape, other), kotak geometri, teks, binding tag/alamat, dan warna. Nilai yang tidak diketahui tetap `None`, tidak ditebak.
2. **Checker offline.** `hmi_agent/checks.py` hanya melihat model netral, tanpa software vendor. Verdict `fail` bila ada error, dan tiap temuan membawa `fix`.
3. **Render karena editor tidak bisa di-screenshot.** `hmi_agent/render.py` menggambar wireframe PNG (Pillow) atau SVG (tanpa dependensi). Item yang error diberi garis merah.

Bedanya dengan repo asal: tidak ada tool tulis atau hapus. Repo asal mengendalikan TIA lewat Openness dan bisa `tia_delete` tanpa konfirmasi. Di sini semua tool read-only; pengguna memperbaiki layar di editor vendor, lalu menjalankan cek lagi.

## Aturan pemeriksaan

| Cek | Level | Kondisi |
| --- | --- | --- |
| `out_of_bounds` | error | Item melewati batas layar |
| `overlap` | error | Dua kontrol (bukan teks/shape) saling tumpang ≥2 px di kedua sumbu |
| `coincident` | error | Dua kontrol menempati kotak yang persis sama |
| `touch_target` | error | Tombol dengan sisi terpendek < 40 px |
| `small_field` | warning | Field nilai < 24 px tingginya |
| `no_screens` | error | Proyek tidak punya layar, jadi tidak ada yang diperiksa |
| `missing_screen` | error | Berkas layar dirujuk proyek, tetapi tidak ditemukan atau berada di luar folder proyek |
| `unbound` | warning | Field, display, atau lamp tanpa tag/alamat, termasuk yang ukurannya tidak terbaca. Juga tombol yang menulis tag: `Set Bit`, `Set Word`, `Multi-State Set` (NB-Designer) dan `BitSw`, `WordSw`, `MutiSw`, `SlideSwitch` (Haiwell). Tombol pindah layar boleh tanpa tag |
| `contrast` | warning | Kontras teks < 3:1. Latar = warna item sendiri, lalu item berisi warna di bawah titik tengahnya, lalu warna layar |
| `small_font` | warning | Font < 12 px, hanya bila ukurannya diketahui |
| `duplicate_name` | warning | Nama item ganda |

`no_screens` dan `missing_screen` ada di `errors` tingkat proyek. `missing_screen` tidak dihitung bila hanya satu layar yang diminta lewat `screen`; keterangannya tetap ada di `notes`.

Dua daftar lain tidak mengubah verdict:

- `shared_bindings`: tag yang ditulis beberapa tombol. Ini sering disengaja, misalnya START yang sama di setiap layar.
- `unclassified_items`: item dengan jenis yang belum dikenal pembaca. Batas layar, kontras, dan nama tetap dicek, tetapi ukuran sentuh, tumpang tindih, dan binding tidak. `next_action` menyebutnya bila ada.

## Dukungan per brand (software yang terpasang di mesin ini)

| Brand / software | Status | Bukti |
| --- | --- | --- |
| Haiwell SCADA 3.50.1.19 | **Dibaca**: `.hwExport` (ekspor layar) | Layar disimpan sebagai SVG. Kotak simbol = basis lokal (umumnya 100×100) dikali `matrix` miliknya dan milik grup `Grp_*`. Editor butuh admin |
| Omron NB-Designer 1.61 | **Dibaca**: `.nbp` lalu `.whe` | XML. `Part` memakai Left/Top/Width/Height, `draw` memakai titik awal/akhir, warna `0xRRGGBB`. Editor tidak meminta admin |
| Kinco DTools 4.4 / DToolsPro 1.7 | Ditolak dengan alasan | `.dpj` diawali `KINCOEN` dan terenkripsi |
| Delta DOPSoft 4.00.16 | Ditolak dengan alasan | `.dpa` biner |
| Mitsubishi GT Designer3 | Ditolak dengan alasan | `.GTX` biner |
| Omron CX-Designer, Siemens WinCC (TIA V20) | Belum diperiksa | Tidak ada contoh proyek yang ditemukan |

Keterbatasan yang diketahui:

- Ukuran font Haiwell memakai satuan lokal simbol, sehingga cek font dilewati untuk Haiwell.
- Simbol yang diputar atau di-skew dilaporkan sebagai `unmeasured_items`, tidak diperkirakan.
- Render adalah wireframe, bukan salinan piksel runtime.

## Menjalankan

Server MCP stdio, hanya memakai standard library (Pillow opsional untuk PNG):

```bash
python3 -m hmi_agent
```

Tool: `hmi_list_backends`, `hmi_read_project`, `hmi_check_layout`. Semuanya `readOnlyHint: true`. Render ditulis ke `outputs/renders/` di direktori kerja, atau ke `out_dir`.

## Verifikasi (2026-10-28)

- `python3 -m unittest discover -s tests`: 34 test OK. Test adapter membaca file vendor asli dari instalasi; test server berbicara JSON-RPC lewat stdio ke proses sungguhan.
- `node --test tests/*.test.cjs`: 9 OK (script conveyor Haiwell).
- Smoke MCP pada proyek nyata:

| Proyek | Layar | Verdict | Temuan |
| --- | --- | --- | --- |
| Omron `DemoProject_NB7W` (69 item, semua terukur) | 18 | pass | – |
| Omron (local test project) | 10 | fail | 4 touch_target, 3 small_field, 3 small_font |
| Haiwell `WIFI_SV` (24 item, 3 garis tak terukur) | 1 | fail | 3 touch_target (32×32, 68×32, 25×25 px) |

- Render Haiwell dibandingkan dengan thumbnail bawaan vendor di file yang sama. Dua bug ketemu dan diperbaiki dengan test: item di dalam grup `Grp_*` terlewat, dan latar teks transparan dianggap berwarna. Satu false positive kontras juga hilang setelah pencarian latar memakai titik tengah item.
