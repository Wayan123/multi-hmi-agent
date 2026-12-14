# Jalur A — impor XML Haiwell (Haiwell_Conveyor_Test)

Status: **menunggu seed manual**. Agen tidak menjalankan editor; semua langkah di editor dilakukan pengguna. Proyek native belum ada.

## Mengapa ada langkah seed

Format `.hwExport` sudah terpetakan dari file bawaan dan metadata assembly editor (detail di [haiwell-native-probe.md](haiwell-native-probe.md#analisis-ulang-2026-10-28)):

- Root `HwExportModel` berisi `Windows` (layar sebagai SVG, versi format 3), `Tasks`, `Events`, `VariableGroups`, `Users`, dan lainnya.
- Variabel internal disimpan sebagai `VariableGroups/ListVariableGroup/HwExportVariableGroupModel` (`VariableGroup` + `ListVariable` of `variable`, 68 field).
- Task disimpan sebagai `Tasks/ListTask/HwExportTaskModel` (`Task` + `TaskDocument.Script`).
- Simbol layar mengikat variabel lewat atribut `WrtVar`/`RdVar` berisi `$Grup.Tag`, plus `*-id` dan peta `DicVarFunllNameAndID`/`DicVarIDAndDataType`.

Yang **belum** diketahui: nilai field wajib pada variabel/task internal, cara editor mencocokkan ID saat impor, dan isi `ThumbImage`/`RuntimeDocument`. Ke-80 file bawaan tidak berisi variable group atau task sama sekali. Menebak field berisiko editor menolak file, atau lebih buruk menerima file setengah rusak. Jadi generator baru dibuat setelah ada **satu ekspor nyata dari editor Anda**.

## Yang sudah siap di repo

| File | Isi | Bukti |
| --- | --- | --- |
| `examples/haiwell/Haiwell_Conveyor_Test/tags.csv` | 13 tag internal, tipe, nilai awal, batas | Acuan input editor |
| `examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js` | Script task 100 ms, state machine sesuai spesifikasi | 9 test Node menjalankan teks script yang sama; 4 mutasi semua tertangkap |
| `tools/haiwell/hwexport.py` | Pembaca `.hwExport` read-only | 4 test pada file vendor nyata |

Script memakai subset JavaScript konservatif (`var`, `if/else`, `$Grup.Tag`, `== 1` untuk BOOL, `===` untuk angka) sesuai catatan proyek Anda. Interpreter Haiwell belum menjalankannya, jadi kompatibilitasnya baru terbukti setelah compile di editor.

## Langkah seed (Anda, di editor)

Proyek baru, jangan pakai proyek kerja.

1. Buka Haiwell SCADA (UAC akan meminta izin). **Project → New**, nama `Haiwell_Conveyor_Seed`. Pilih model/layout PC atau panel test; catat pilihannya dan resolusinya.
2. Buat **satu** grup variabel internal bernama `Conveyor`. Isi **dua** tag saja dari `tags.csv`: `StartCmd` (BOOL, init 0) dan `BatchTarget` (SHORT, init 10, min 1, max 1000).
3. Buat **satu** task siklik bernama `ConveyorScan`, periode **100 ms**, isi script satu baris: `$Conveyor.StartCmd = 0;`
4. Di layar utama, pasang tiga elemen: **Bit Switch** (tulis `$Conveyor.StartCmd`, aksi momentary/press), **Bit Lamp** (baca `$Conveyor.StartCmd`), **Numeric Input** (baca/tulis `$Conveyor.BatchTarget`).
5. **Compile**. Catat jumlah error/warning dan teks pesannya.
6. Pastikan versi editor mendukung ekspor layar, variable group dan task. Jika tersedia, simpan hasilnya sebagai `.work/Haiwell_Conveyor_Seed.hwExport`. Jika tidak tersedia, hentikan di sini.
7. Simpan proyek seed di luar repositori dan catat ekstensi file yang dibuat editor.

Seed kecil disengaja: cukup untuk melihat cara editor menulis tiap jenis elemen, tanpa memasukkan isi proyek lain.

## Langkah agen setelah seed ada

1. `python3 tools/haiwell/hwexport.py .work/Haiwell_Conveyor_Seed.hwExport` untuk memetakan field yang ditulis editor.
2. Buat generator yang menurunkan **semua** 13 tag, task lengkap dari `conveyor.task.js`, dan satu layar conveyor dengan elemen tiruan dari seed.
3. Round-trip offline: hasil generator dibaca ulang inspector dan dibandingkan dengan seed per field.
4. Menu **Project** pada versi 3.50.1.19 yang diamati tidak menampilkan Import. Jangan menganggap file bisa diimpor sampai prosedurnya terverifikasi. Jika tersedia, uji di proyek baru, kompilasi, buka ulang, dan jalankan [skenario conveyor](../../tests/conveyor.test.cjs) di simulator.

## Batas

Tidak ada PLC, serial, cloud, atau unduhan ke panel. E-stop hanya simulasi. Inspector tidak menulis file. `.hwExport` hasil ekspor Anda bisa berisi nama proyek atau path lokal; periksa sebelum dibagikan keluar.
