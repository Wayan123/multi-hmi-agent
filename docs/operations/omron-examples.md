# Contoh Omron: binding HMI tanpa salinan logika PLC

## Kepemilikan dan pilihan integrasi

Program, model CPU, alamat dan izin akses ditentukan oleh [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron). Repo HMI menyimpan [`bindings.json`](../../examples/omron/bindings.json) dan [schema lokal](../../examples/omron/bindings.schema.json). Lihat [tujuh contoh dan prompt](../../examples/omron/README.md).

Dua pilihan adalah menyalin alamat/program ke repo HMI atau mengikat identitas sinyal ke manifest kanonis. **Referensi dipilih** agar perubahan program tidak meninggalkan alamat lama yang tampak sah di HMI. Konsekuensinya, pemeriksaan integrasi memerlukan checkout sumber yang benar; ketiadaan sibling harus dilaporkan, bukan ditutupi salinan atau fallback. Tidak ada service baru atau auto-clone.

Peta conveyor `examples/conveyor/signals.csv` tetap terpisah. Kolom Omron lama bukan bukti CP1H/CP2E dan tidak diubah untuk contoh ini. Script simulasi conveyor lama juga tidak dipakai sebagai logika live-linked Omron.

## Kontrak binding

`bindings.json` memiliki `schema_version: 1` dan array `bindings`. Tiap entri berisi:

| Field | Arti |
| --- | --- |
| `example_id` | ID folder kanonis, bukan judul bebas |
| `variant` | Model persis seperti di manifest: CP1H-X40DT-D, CP1H-XA40DT-D, atau CP2E-N30DT-D sesuai contoh |
| `signals` | Daftar objek `signal_id`, `hmi_tag`, dan `access` |
| `signal_id` | Kolom `signal` pada `signals.csv` contoh yang sama; bukan alamat |
| `hmi_tag` | Identitas logis lokal untuk tampilan, unik antar-binding; bukan tag vendor yang sudah dibuat |
| `access` | Selalu `read`; izin tulis tidak dibuat meskipun sumber memungkinkan `read_write` |

Schema JSON 2020-12 menolak field asing, akses tulis, pasangan ID/model yang salah, dan cakupan varian yang tidak lengkap. Terdapat **delapan entri untuk tepat tujuh ID**: `01-cp1h-x40dt-d`, `02-cp1h-xa40dt-d`, `03-cp1h-xa-analog`, `04-analog-scaling`, `05-cp1h-xy-md02`, `06-cp2e-n30dt-d-xy-md02`, `07-cp1h-x40dt-d-traffic-light`. Tutorial 05 memerlukan satu entri CP1H-X40DT-D dan satu entri CP1H-XA40DT-D, tidak boleh salah satunya hilang atau keduanya diberi tag yang sama.

Schema tidak menggandakan inventaris sinyal. Checker sumber harus memastikan `signal_id` ada untuk contoh/varian itu, tidak berulang dalam satu entri, identitas tag tidak bentrok, dan izin baca sesuai sumber. Nilai alamat, tipe, unit, dan `hmi_access` hanya diambil dari CSV kanonis. Enam kolom pertamanya selalu `signal,address,type,unit,hmi_access,description`. Contoh 03–06 juga punya kolom skala: `factor`, atau `raw_min`, `raw_max`, `value_min`, dan `value_max`. Pada baris berskala, `unit` adalah satuan **setelah** skala, jadi jangan menampilkan nilai mentah dengan satuan itu. Kolom `valid_signal` di contoh yang sama menyebut sinyal BOOL yang harus nyala sebelum nilainya ditampilkan. Contoh 03 dan 04 juga punya kolom `alarm`: `off` menandai nilai yang mengulang nilai lain, supaya satu kanal rusak hanya memunculkan satu alarm. Tidak ada alamat/tipe/unit atau rung di file binding untuk disinkronkan secara manual.

File ini merupakan **kontrak data**, bukan importer baru. Server MCP `hmi_agent` tetap hanya membaca proyek vendor dan memeriksa layout; ia tidak otomatis membaca binding/ref Omron, membuat tag, menghubungkan PLC, atau menulis setpoint. Nama logis baru belum membuktikan ada layar/proyek native yang memakai nama itu.

## Identitas dan makna sinyal

| Contoh / varian | `signal_id` yang dirujuk |
| --- | --- |
| 01 / CP1H-X40DT-D | `start_pb`, `stop_ok`, `permissive_ok`, `run_request`, `motor`, `horn` |
| 02 / CP1H-XA40DT-D | `start_pb`, `stop_ok`, `permissive_ok`, `run_request`, `motor`, `horn` |
| 03 / CP1H-XA40DT-D | `analog_input_0`–`analog_input_3`, `analog_valid_0`–`analog_valid_3`, `analog_output_0`, `analog_output_1` |
| 04 / CP1H-XA40DT-D | `analog_input_0`, `analog_valid_0`, `scaled_input`, `scaled_valid`, `output_command`, `output_command_clamped`, `analog_output_0`, `analog_output_1`, `output_valid` |
| 05 / CP1H-X40DT-D **dan** CP1H-XA40DT-D | `temperature`, `humidity`, `data_valid`, `comm_error`, dengan namespace tag berbeda per varian |
| 06 / CP2E-N30DT-D | `temperature`, `humidity`, `data_valid`, `comm_error` |
| 07 / CP1H-X40DT-D | `north_*`, `south_*`, `east_*`, `west_*` (merah, kuning, hijau), `ped_red`, `ped_green`, `phase` |

Aturan tampilan saat kontrak ini dipakai dalam proyek HMI:

- `start_pb`, `stop_ok`, dan `permissive_ok` adalah status yang dibaca. Jangan mengubah indikator menjadi tombol perintah; arti `*_ok` tidak boleh dibalik menjadi alarm tanpa menyebut polaritasnya. Indikator stop bukan fungsi keselamatan.
- Tampilkan input analog bersama flag validitas kanal yang sesuai. Kanal 4–20 mA yang dikosongkan program bernilai mentah 0, yang diskalakan menjadi 4 mA walaupun tidak valid. Nilai yang sudah ditahan, dijaga, atau diganti saat invalid oleh program bukan pengukuran fisik baru. Jangan menampilkan nol sebagai data sehat hanya karena nilainya numerik.
- Pada scaling, gunakan `scaled_valid` untuk nilai `scaled_input` dan `output_valid` untuk status keluaran sesuai penjelasan kanonis. `analog_input_0` adalah salinan yang dijaga program, bukan pengikatan langsung ke terminal. Periksa unit/rentang dan pembulatan di sumber, bukan menebak konversi di HMI.
- `output_command`, `output_command_clamped`, dan `analog_output_*` hanya ditampilkan. Nilai keluaran adalah perintah program, bukan feedback pengukuran tegangan/arus fisik. Binding ini tidak memberi izin menulis AO.
- Pasangkan `temperature` dan `humidity` dengan `data_valid` dan `comm_error`. Saat gagal poll, timeout, atau respons tidak valid, jangan menganggap nilai tersimpan sebagai sampel baru. Jangan mengganti data invalid dengan nol atau membuat indikator koneksi sintetis.
- Signedness, skala suhu/kelembapan, satuan, dan aturan freshness harus mengikuti README/CSV/program kanonis. Tidak ada pembagi tetap atau register sensor yang dihardcode di repo HMI. HMI tidak menduplikasi state machine, CRC, retry, atau konversi PLC.

## Indeks pin dan resolusi sumber

[`example-refs.json`](../../examples/omron/example-refs.json) mengacu ke dua checkout berdampingan bernama `multi-hmi-agent` dan `multi-plc-agent`:

- `schema_version: 1`.
- `canonical_root: ../../../multi-plc-agent/examples/omron`, relatif terhadap **direktori file referensi**, bukan direktori kerja shell.
- `examples`: tepat tujuh objek `example_id`, `manifest`, `manifest_sha256`, `source_refs`.
- `manifest`: `<example_id>/manifest.json`, relatif terhadap `canonical_root`; tidak boleh keluar root.
- `manifest_sha256`: SHA-256 dari byte manifest final yang sebenarnya; bukan hash hasil serialisasi ulang JSON.
- `source_refs`: ID yang benar-benar ada di manifest; inventaris URL/lokasi manual dan file/hash tetap kanonis.

Urutan review: baca prompt/README → periksa model dan bukti → terima revisi kanonis → hasilkan pin nyata → jalankan checker sinkronisasi. Pemeriksaan baca-saja tidak memperbarui pin. Perubahan byte program, prompt, README, atau CSV harus terdeteksi walaupun penulis lupa memperbarui manifest.

Dari root checkout `multi-plc-agent`:

```bash
python3 examples/omron/check_sync.py \
  --consumer ../multi-hmi-agent/examples/omron/example-refs.json \
  --bindings ../multi-hmi-agent/examples/omron/bindings.json
```

Checker memakai direktori kanonis tempat script berada secara default; `--canonical-root` opsional untuk root eksplisit. Jangan menafsirkan `canonical_root` konsumen terhadap direktori kerja checker. Perintah di atas merupakan pemeriksaan integrasi terpisah, bukan tool MCP atau bukti bahwa pengujian sudah dijalankan. CI HMI yang hanya memiliki checkout HMI tidak otomatis memiliki repo PLC; sediakan path/revisi sumber secara eksplisit untuk pemeriksaan ini. Pemeriksaan HMI yang tidak berhubungan tidak perlu sibling PLC.

## Kasus gagal yang harus ditangani

| Kondisi | Perlakuan yang wajib |
| --- | --- |
| Sibling/root, indeks yang diminta, atau manifest tidak ada | Gagal pemeriksaan integrasi; sebut path yang kurang, jangan auto-download atau melewati |
| Hash manifest berbeda atau file sumber berubah | Gagal; review revisi dan perbarui pin hanya secara eksplisit |
| Path keluar root, ID/source ref tidak dikenal, atau model salah | Tolak; jangan mencari alamat/model pengganti |
| Tutorial 05 hanya satu varian atau pasangan varian duplikat | Tolak cakupan yang tidak lengkap |
| Sinyal hilang/duplikat atau tag dipakai dua binding | Tolak binding ambigu |
| Akses `write`/`read_write` atau field alamat tambahan | Tolak schema binding baca-saja; jangan memperluas hak dari arah input/output |
| Nilai analog/Modbus invalid atau lama | Tampilkan status invalid/tidak segar sesuai sumber, bukan nilai baru yang direkayasa |

Tabel ini adalah kriteria pemeriksaan, bukan laporan test yang sudah dijalankan. Kelulusan schema saja tidak cukup untuk menyatakan sinkron: resolusi manifest, inventaris hash file, sumber, model, dan sinyal tetap diperlukan.

## Batas bukti, keselamatan, dan publikasi

Hasil integrasi 2026-10-31: tujuh program untuk enam contoh sudah melalui MCP dengan read-back identik dan compile native **0 error/0 warning**, termasuk kedua varian CP1H pada contoh05. File/New CX-Server sempat gagal; seed teks asli dengan profil CPU yang tepat kemudian berhasil dibuka dan dikompilasi. Ini bukan perbaikan instalasi atau substitusi CP1E. Bukti per program ada pada manifest kanonis. Hardware, CX-Simulator, proyek HMI native dan rekaman tutorial tetap **belum diuji/dibuat**.

Sinkronisasi hash membuktikan konsistensi lokal, bukan validitas compiler, simulator Omron, manual vendor, komunikasi sensor, atau hardware. Tidak ada akses hardware, COM/USB/serial, download PLC, instalasi, atau service baru dalam integrasi ini. HMI/PLC standar bukan fungsi keselamatan; E-stop nyata tetap memerlukan hardware keselamatan yang sesuai.
