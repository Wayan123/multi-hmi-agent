# Berkontribusi ke multi-hmi-agent

[English](CONTRIBUTING.md) · [Aturan perilaku](CODE_OF_CONDUCT.md) · [Keamanan](SECURITY.md)

Gunakan [Issues](https://github.com/Wayan123/multi-hmi-agent/issues) untuk melaporkan masalah dan mengusulkan perubahan. Diskusikan vendor baru atau perluasan izin terlebih dahulu. Pemilik repositori meninjau dan menggabungkan perubahan. Gunakan branch `fix/…`, `feat/…` atau `docs/…`.

## Pengujian lokal

Dari direktori proyek, gunakan Python 3.11+, Node.js 22 dan [prasyarat grafis](README.id.md#pengujian):

```sh
python -m unittest discover -s tests -v
node --test tests/conveyor.test.cjs
```

Tes dasar tidak memerlukan editor vendor. Laporkan tes yang dilewati karena tidak ada contoh vendor atau Windows PowerShell. Jangan jalankan otomasi desktop di CI. Untuk memasang paket lokal, gunakan `python -m pip install .` di lingkungan Python pilihan Anda. Opsi tambahan ada di [README](README.id.md).

## Bukti yang dibutuhkan

- Pembaca: sertakan masukan sintetis atau prosedur reproduksi yang sah. Uji kegagalan maupun keberhasilan. Jangan membongkar format terproteksi.
- Penulis: pisahkan pratinjau dari izin. Gunakan ruang kerja lokal baru dan editor yang dibuka sendiri oleh agen. Hentikan proses jika target tak didukung, operator menggunakan PC, dialog tak dikenal muncul atau sumber berubah. Jangan mengambil alih proyek pribadi atau mengubah perangkat.
- Cantumkan versi dan bahasa editor, model, resolusi, skala, argumen, hasil kompilasi, hasil baca ulang dan kode keluar. Bedakan simulasi dari uji fisik. Build bukan bukti keamanan mesin.
- Kirim hanya karya yang boleh didistribusikan. Jangan sertakan perangkat lunak, contoh proyek atau manual vendor, data pelanggan, log mentah, kredensial maupun jalur lokal. Periksa gambar sebelum dibagikan. Selaraskan kedua README.

## Developer Certificate of Origin

Beri sign-off pada setiap commit: `git commit -s -m "weintek: jelaskan perubahan"`. Trailer `Signed-off-by` menyatakan kepatuhan pada [DCO 1.1](https://developercertificate.org/). Kontribusi mengikuti [Apache-2.0](LICENSE). Jelaskan asal materi dan perbarui [NOTICE](NOTICE) jika perlu.
