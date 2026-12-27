# HMI Node-RED untuk lima merek PLC

[English](README.md) · **Bahasa Indonesia**

Satu dashboard menampilkan lima PLC sekaligus, masing-masing lewat protokol aslinya. Coba dulu di komputer dengan simulator PLC yang disertakan, lalu arahkan ke PLC sungguhan.

![Halaman Lines: lima PLC, dengan guard terbuka di jalur izin Mitsubishi](lines.png)

*PLC simulasi. Tidak ada mesin sungguhan yang terhubung.*

Dibuat dengan Node-RED 5.0.12 dan FlowFuse Dashboard 1.41.0. HMI ini hanya membaca dari PLC.

## Cara mencoba

Anda memerlukan Node.js 22.9 atau lebih baru. Di folder ini:

```sh
npm ci --ignore-scripts
npm run demo
```

1. Buka <http://127.0.0.1:1880/dashboard/lines>.
2. Buka **Simulator**, lalu pilih **Press Start** pada salah satu line. Horn berbunyi 3 detik, lalu motor menyala.
3. Hilangkan centang **Guard or permissive healthy**. Line berhenti, dan halaman **Lines** menunjukkan kontak yang terbuka serta langkah berikutnya.
4. Hilangkan centang **Network connected**. Setelah 3 detik, line menampilkan **No data**, bukan nilai terakhirnya.

Editor flow ada di <http://127.0.0.1:1880/editor/>. Tekan Ctrl+C untuk berhenti.

## Fungsi tiap halaman

| Halaman | Gunanya |
| --- | --- |
| Lines | Melihat status semua line, alasan tidak jalan, langkah berikutnya, penyebab stop pertama, dan riwayat 10 menit terakhir |
| Alarms | Mengakui alarm, menundanya 10 menit, dan membaca catatan kejadian. Alarm prioritas 1 tidak bisa ditunda |
| Connections | Memeriksa protokol, alamat, umur data, dan jeda antar sampel |
| Simulator | Mengubah input simulasi. Halaman ini tidak ada di flow live |

Alarm, kejadian, dan penghitung tetap tersimpan setelah dimulai ulang. Halamannya bisa dibuka di ponsel dan dipasang sebagai aplikasi lewat browser. `GET /api/lines` memberikan data yang sama dalam JSON.

## PLC

Kelimanya menjalankan ladder yang sama: start dengan horn 3 detik, lalu berhenti karena status Stop, E-stop, atau guard. Alamatnya berasal dari contoh di [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) dan tercantum di [plcs.json](plcs.json).

| PLC | Protokol | Sebelum menghubungkan |
| --- | --- | --- |
| [Siemens S7-1200](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/siemens/01-digital-interlock) | S7comm | Aktifkan akses PUT/GET. Klien S7 lain juga jadi bisa menulis, jadi batasi jaringannya |
| [Omron CP1H](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/01-cp1h-x40dt-d) | FINS/UDP | Tambahkan option board Ethernet. Program ini punya izin proses, tanpa status E-stop |
| [Mitsubishi FX3U](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/mitsubishi/01-digital-interlock) | MC protocol 1E | Tambahkan modul Ethernet, lalu buka port TCP untuk MC protocol dengan kode biner |
| [Delta DVP-SS2](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/delta/01-digital-interlock) | Modbus TCP | Pakai gateway Modbus RTU ke TCP, unit ID 1 |
| [CODESYS Control Win](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock) | OPC UA | [Terbitkan variabel dan izinkan pembacaan](#codesys-control-win) |

## Menghubungkan PLC sungguhan

1. Buat flow yang hanya berisi PLC milik Anda:

   ```sh
   node build.mjs --lines siemens,delta --live --out live-flows.json
   ```

2. Salin `.env.example` menjadi `.env`, lalu isi alamat tiap PLC. Hapus yang tidak dipakai.
3. Cocokkan setiap alamat di `plcs.json` dengan program PLC Anda. Alamat yang salah bisa terlihat seperti sinyal sehat.
4. Jalankan `npm start`.

### CODESYS Control Win

1. Tambahkan **Symbol configuration** dengan dukungan OPC UA ke proyek Anda. Beri akses baca pada delapan variabel yang tercantum di `plcs.json`, lalu build dan download. [publish_symbols.py](codesys/publish_symbols.py) melakukannya pada salinan proyek contoh dan membuat boot application secara offline.
2. Jika port 4840 sudah dipakai server OPC UA lain, atur `NetworkPort` di bagian `[CmpOPCUAServer]` pada `CODESYSControl.cfg`, lalu isi angka yang sama untuk `CODESYS_PORT` di `.env`.
3. Jika HMI menampilkan **The PLC refused the login**, runtime tidak menerima klien anonim. Ini perilaku bawaan CODESYS 3.5.21. Flow ini belum bisa login dengan nama pengguna. Pada runtime uji yang terpisah, `SECURITY.UserMgmtEnforce=NO` di bagian `[CmpUserMgr]` membuka aksesnya. Pengaturan ini juga menghapus login untuk pemrograman, jadi jangan dipakai di jaringan pabrik.

HMI hanya bisa dibuka dari komputer ini. Untuk membukanya di jaringan, isi `HMI_BIND`, `HMI_USER`, dan `HMI_PASSWORD_HASH` di `.env`; tanpa login, HMI menolak dijalankan. Login dikirim lewat HTTP biasa, jadi pasang proxy HTTPS di depannya. Isi `HMI_EDITOR=0` di komputer operator.

Untuk mengubah alamat atau halaman, sunting `plcs.json`, `src/engine.js`, atau `src/ui`, lalu jalankan `npm run build`. Perubahan yang Anda deploy lewat editor flow akan tertimpa oleh build berikutnya.

## Yang sudah diuji

- `npm test` menjalankan Node-RED dengan flow yang diterbitkan dan membaca kelima protokol lewat node PLC asli. Tes ini memeriksa setiap bit status, urutan start, trip karena guard, dan pemulihan setelah jaringan putus. Tes ini lulus di Windows dengan Node.js 24.15 dan di Linux (WSL) dengan Node.js 22.22.
- Halaman diperiksa di Chromium pada lebar 1600 px dan 390 px.
- **CODESYS Control Win V3 x64 3.5.21.0**, 27 Desember 2026: HMI membaca runtime asli yang menjalankan [contoh 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock) lewat OPC UA. Status yang tampil dan kedelapan variabel cocok dengan runtime dalam 14 langkah, termasuk jeda start 3 detik, trip karena guard dan E-stop, serta tidak ada restart saat Start ditahan. Setelah runtime dimatikan, HMI menampilkan **No data** dan tersambung lagi 6 detik setelah runtime hidup. Ulangi dengan [check-live.mjs](codesys/check-live.mjs).
- **Belum diuji:** hardware PLC, empat merek lain di luar simulator, modul Ethernet, dan gateway. Simulator di `sim/` hanya melayani permintaan baca yang dipakai di sini.

## Batasan

- E-stop dan guard di sini hanya tampilan status. Gunakan perangkat keselamatan terpisah untuk fungsi keselamatan.
- HMI membaca setiap 0,5 detik. Kejadian yang lebih singkat bisa terlewat, dan HMI menyebutkannya bila penyebab stop tidak terlihat.
- Setelah jaringan putus, Siemens bisa perlu sekitar 15 detik untuk tersambung lagi.
- `node-red-contrib-opcua` mengunci pustaka OPC UA lama yang punya celah keamanan kritis. `package.json` menggantinya dengan versi yang sudah diperbaiki. Mengimpor `flows.json` ke Node-RED lain tidak ikut menggantinya.
- `node-red-contrib-modbus` mengunduh satu dependensi dari server pembuatnya, bukan dari npm. Hash-nya dikunci di lockfile.
- `settings.cjs` memulihkan fungsi yang dibutuhkan `node-red-contrib-mcprotocol` di Node.js 24. Salin baris itu bila Anda mengimpor flow Mitsubishi ke tempat lain.
- `npm audit` masih melaporkan masalah di dalam Node-RED 5.0.12 sendiri. Perbarui saat rilis perbaikannya tersedia.
