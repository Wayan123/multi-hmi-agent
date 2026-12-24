# Impor layar ke Haiwell Cloud SCADA Develop

[English](README.md) · [Kembali ke README](../../README.id.md#haiwell-cp2e)

Mulai dengan **satu layar**: [GH_01_Overview.hwExport](greenhouse/GH_01_Overview.hwExport). Anda hanya memerlukan Haiwell Cloud SCADA Develop di Windows. Nama menu di bawah mengikuti versi Inggris 3.50.1.19. Tidak perlu Python, MCP, PLC, kabel serial, atau akun cloud.

![Pratinjau rumah kaca: empat bedeng, peringatan kelembapan pada bedeng C, dan empat grafik](greenhouse/overview.png)

*Gambar acuan desain, bukan tangkapan simulator. Angka, grafik, tabel, alarm, dan tab merupakan tampilan statis dengan data sintetis. Tab tidak berpindah layar saat diklik.*

## 1. Siapkan berkas dan proyek kosong

1. Di GitHub, pilih **Code → Download ZIP** pada cabang yang memuat contoh ini. Ekstrak ZIP ke folder lokal. Jika mengunduh satu berkas, gunakan **Download raw file**, bukan menyimpan halaman web. Buka `examples\haiwell\greenhouse` di File Explorer dan pastikan ekstensi berkasnya `.hwExport`, bukan `.html` atau `.txt`.
2. Buka **Haiwell Cloud SCADA Develop**, bukan Runtime. Pilih **Project → New project**. Jangan membuka proyek produksi.
3. Isi **Project name** dengan `Greenhouse_IoT`, pilih **Runtime platform: PC**, **Screen resolution: 1920x1080**, **Angle: 0°**. Kosongkan centang **Open LAN access**. Klik **OK**.
4. Jika **Font replacement** muncul, periksa penggantian untuk proyek ini. Batalkan **Add device**. Pada **Project profile**, pastikan PC, 1920×1080, **Only as a local project** dan daftar perangkat kosong. Jika tertulis B7H atau 1024×600, jangan lanjutkan.
5. Tekan **Ctrl+S**. Dalam **Save As**, buat berkas baru, misalnya `D:\HMI-Demo\Greenhouse_IoT.hwdev`. Jangan menimpa proyek yang sudah ada. **Di tahap ini Anda menyimpan proyek, bukan memilih layar.** Folder berisi `.hwExport` akan tampak kosong jika filternya `Project file (*.hwdev)`.

## 2. Impor dan periksa layar pertama

1. Di pohon proyek sebelah kiri, cari simpul **Display** untuk layar proyek. Klik kanan **Display → Import**. Jangan mencari perintah ini di menu **Project** atas, **System display**, atau menu impor variabel perangkat.
2. Jika editor meminta proyek disimpan, selesaikan penyimpanan `.hwdev` dahulu. Jika dialog impor tidak terbuka kembali, ulangi klik kanan **Display → Import**.
3. Pada pemilih berkas impor, telusuri `examples\haiwell\greenhouse` lalu pilih **GH_01_Overview.hwExport**. Klik **Open**. Jika muncul pilihan isi, pilih layar `GH_01_Overview` dan konfirmasi. Jangan menyetujui penggantian layar lama atau penghapusan variabel.
4. Perluas **Display**, lalu klik dua kali `GH_01_Overview`. Periksa empat bedeng A–D, nilai **26.4%** pada bedeng C, dan empat grafik di bawah. Jika kanvas masih kosong, pastikan tab yang terbuka bukan `Main_display` bawaan.
5. Klik kanan `GH_01_Overview` → **Set to start display**. Simpan, tutup proyek, lalu buka kembali berkas **`.hwdev`** dengan **Project → Open project**. Pastikan nama layar, teks, dan gambar tetap ada sebelum menambahkan layar lain.

## 3. Tambahkan layar lainnya

Ulangi langkah impor **satu berkas setiap kali**. Buka tiap layar dari pohon **Display**. Periksa bahwa layar sebelumnya tidak terganti. Setelah selesai, simpan dan buka kembali proyek. Harus ada delapan layar bernama `GH_…`, di luar layar bawaan editor.

| Berkas dalam [greenhouse](greenhouse/) | Yang diperiksa |
| --- | --- |
| `GH_01_Overview.hwExport` | Empat bedeng, status kelembapan dan ringkasan lingkungan |
| `GH_02_Irrigation.hwExport` | Kelembapan tanah, suhu tanah, debit dan volume air |
| `GH_03_Climate.hwExport` | Suhu udara, RH, VPD dan titik embun |
| `GH_04_Light_CO2.hwExport` | Intensitas cahaya, CO₂, PPFD dan DLI |
| `GH_05_Water_Quality.hwExport` | pH, EC, TDS dan suhu air |
| `GH_06_Nutrients.hwExport` | Nitrogen, fosfor, kalium dan kalsium |
| `GH_07_Power_Meter.hwExport` | Daya, tegangan, arus dan energi |
| `GH_08_Alarm_History.hwExport` | Delapan kejadian: tujuh selesai, satu masih aktif |

[Daftar sinyal](greenhouse/data/Signal_List.csv), [pembacaan setiap 15 menit](greenhouse/data/Demo_Readings.csv) dan [riwayat alarm](greenhouse/data/Demo_Alarms.csv) hanya untuk perbandingan. Jangan mengimpor CSV ini sebagai tag PLC. Batas contoh bukan rekomendasi pengendalian atau dosis.

## 4. Alternatif: enam lampu CP2E

1. Buat **proyek PC terpisah** bernama `CP2E_Ping_Pong_Offline` dengan pengaturan yang sama dan simpan sebagai `.hwdev` baru. Jika ada `Main_display` bawaan, ubah nama layar kosong itu menjadi `Blank_start` dahulu. Jangan menimpa layar berisi objek.
2. Periksa grup internal `Sim`. Jika belum tersedia, buat grup dan enam variabel **BOOL** `Lamp01` hingga `Lamp06`, nilai awal 0, tanpa retensi, sesuai [tags.csv](cp2e-pc/tags.csv). Jika editor menawarkan impor grup dari berkas yang sama, pilih satu cara saja. Jangan buat grup ganda.
3. Klik kanan **Display → Import** dan pilih [cp2e-pc/Main_display.hwExport](cp2e-pc/Main_display.hwExport). Periksa enam **Bit Lamp** dari kiri ke kanan. Masing-masing hanya membaca `$Sim.Lamp01` hingga `$Sim.Lamp06`. Hentikan jika ikatan hilang atau mengarah ke perangkat.
4. Jadikan layar ini layar awal, simpan dan buka kembali. Keenam lampu awalnya padam. `CIO 100.00`–`100.05` hanya label. Profil PC ini tidak menjalankan urutan lampu otomatis. [Versi putar ulang 1024×480](../../README.id.md#haiwell-cp2e) memakai task terpisah dan bukan bagian dari contoh PC.

## Jika impor gagal

| Gejala | Tindakan |
| --- | --- |
| Tidak ada **Import** | Pastikan proyek sudah terbuka dan tersimpan. Klik kanan simpul **Display** di pohon proyek, bukan menu **Project** atau kanvas. |
| Folder tampak kosong | Periksa judul dialog dan filter. Selesaikan **Save As** untuk `.hwdev` dahulu. Pilih `.hwExport` hanya di dialog impor layar. |
| **Import failed** atau nama bentrok | Jangan impor berulang ke proyek yang sama. Periksa apakah layar sudah muncul sebagian. Gunakan salinan bersih dengan resolusi yang cocok dan berkas asli hasil ekstraksi. Catat versi editor, nama berkas dan pesan lengkap bila masih gagal. |
| Gambar hilang, teks terpotong atau variabel terlepas | Bandingkan dengan pratinjau, periksa resolusi, font dan grup `Sim` untuk lampu. Jangan lanjutkan ke simulasi dengan hasil yang tidak cocok. |

Operator melaporkan impor manual berhasil. Itu bukan bukti seluruh berkas sudah diuji di editor. Untuk memeriksa hasil, ekspor ulang layar yang sudah dibuka kembali ke **berkas baru**. Dari akar repo, jalankan `python tools/haiwell/hwexport.py "D:\HMI-Demo\readback.hwExport"` bila Python tersedia. Bandingkan nama, ukuran, simbol dan ikatan dengan sumber. Catat hasil kompilasi dan simulasi lokal secara terpisah. Jangan hubungkan perangkat atau mengunduh ke panel.
