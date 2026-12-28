# HMI Node-RED untuk tujuh PLC

[English](README.md) · **Bahasa Indonesia**

Satu dashboard menampilkan tujuh PLC dari enam merek sekaligus: Siemens, Omron, Mitsubishi, Delta, CODESYS, dan Beckhoff. Coba dulu di komputer dengan simulator PLC yang disertakan, lalu arahkan ke PLC sungguhan.

![Halaman Lines: tujuh PLC, dengan guard terbuka di jalur izin Mitsubishi](lines.png)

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

Ketujuhnya menjalankan ladder yang sama: start dengan horn 3 detik, lalu berhenti karena status Stop, E-stop, atau guard. Alamatnya berasal dari contoh di [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent) dan tercantum di [plcs.json](plcs.json).

| PLC | Protokol | Sebelum menghubungkan |
| --- | --- | --- |
| [Siemens S7-1200](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/siemens/01-digital-interlock) | S7comm | Aktifkan akses PUT/GET. Klien S7 lain juga jadi bisa menulis, jadi batasi jaringannya |
| [Omron CP1H](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron/01-cp1h-x40dt-d) | FINS/UDP | Tambahkan option board Ethernet. Program ini punya izin proses, tanpa status E-stop |
| [Mitsubishi FX3U](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/mitsubishi/01-digital-interlock) | MC protocol 1E | Tambahkan modul Ethernet, lalu buka port TCP untuk MC protocol dengan kode biner |
| [Delta DVP-SS2](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/delta/01-digital-interlock) | Modbus TCP | Pakai gateway Modbus RTU ke TCP, unit ID 1 |
| [CODESYS Control Win](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock) | OPC UA | [Terbitkan variabel](#codesys-control-win), lalu atur [login](#login-terenkripsi) |
| [Omron NX102](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/sysmac/01-digital-interlock) (Sysmac Studio) | OPC UA | [Terbitkan variabel](#omron-sysmac), lalu atur [login](#login-terenkripsi) |
| [Beckhoff TwinCAT 3](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/beckhoff/01-digital-interlock) | OPC UA | Pasang TF6100, [terbitkan variabel](#beckhoff-twincat-3), lalu atur [login](#login-terenkripsi) |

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

### Omron Sysmac

Server OPC UA tersedia di CPU NX102, NX502, NX701, dan NJ501. NX1P2 pada contoh tidak memilikinya, jadi pakai ladder-nya di salah satu CPU tersebut.

1. Jadikan delapan variabel yang tercantum di `plcs.json` sebagai variabel global, lalu atur **Network Publish** ke **Publish Only**.
2. Di **OPC UA Settings**, aktifkan servernya, lalu download proyeknya. Mulai ulang controller agar sertifikatnya dibuat. Pada CPU dengan dua port EtherNet/IP, sambungkan HMI ke port 1.

**Publish Only** tidak mencegah klien OPC UA menulis. Setiap user yang bisa login dapat menulis variabel ini, dan role Omron tidak berlaku untuk variabel global. HMI ini tidak pernah menulis, tetapi rahasiakan login-nya dan batasi siapa yang bisa menjangkau port 4840.

### Beckhoff TwinCAT 3

1. Pasang servernya dengan `tcpkg install TF6100.OpcUaServer.XAR`, lalu aktifkan lisensi **TC1200** dan **TF6100**. Untuk uji coba, lisensi percobaan 7 hari sudah cukup.
2. Siapkan server sekali saja, misalnya dengan TwinCAT OPC UA Configurator. Server meminta akun Windows yang akan menjadi administratornya. Pada usermode runtime, buat dulu akun ini di Windows.
3. Tambahkan dua baris ini sebelum masing-masing dari delapan variabel di `MAIN`. Baris kedua membuat variabel hanya bisa dibaca lewat OPC UA. Tanpa baris itu, user HMI bisa menulis variabelnya:

   ```iecst
   {attribute 'OPC.UA.DA' := '1'}
   {attribute 'OPC.UA.DA.Access' := '1'}
   StartPB : BOOL;
   ```

4. Di proyek PLC, buka tab **Settings** dan centang **TMC File** di bagian **Target Files**. Lalu aktifkan konfigurasinya. Tanpa berkas ini, server tidak menampilkan variabel apa pun.

HMI mencari namespace `urn:BeckhoffAutomation:Ua:PLC1`, nama bawaan runtime PLC pertama. Jika Anda menggantinya di TwinCAT OPC UA Configurator, ubah `nodePrefix` di `plcs.json`.

Jika port 4840 sudah dipakai program lain di komputer itu, misalnya OPC UA Local Discovery Server, ubah port pada `<Url>` di `%ProgramData%\Beckhoff\TF6100-OPC-UA\TcOpcUaServer\TcUaServerConfig.xml`, mulai ulang TwinCAT, lalu isi angka yang sama untuk `TWINCAT_PORT`.

Pada **usermode runtime**, ada dua pengaturan tambahan. Aktifkan proyek untuk platform **TwinCAT OS (x64)**. Di `TcUaDaConfig.xml`, ganti `[BootDir]` pada `<AutoCfgSymFile>` dengan path lengkap runtime, misalnya `C:\ProgramData\Beckhoff\TwinCAT\3.1\Runtimes\UmRT_Default\3.1\Boot`.

### Login terenkripsi

CODESYS, Sysmac, dan TwinCAT secara bawaan menolak klien anonim. Biarkan begitu, dan beri HMI login sendiri:

1. Pastikan PLC punya sertifikat server OPC UA, lalu catat sidik jarinya. Di CODESYS, buat sertifikat untuk **OPC UA Server** di **Security Screen**, lalu mulai ulang runtime. Sysmac Studio menampilkannya di **OPC UA Settings**. TwinCAT membuatnya sendiri di `%ProgramData%\Beckhoff\TF6100-OPC-UA\TcOpcUaServer\PKI\CA\own\certs`.
2. Tambahkan user khusus untuk HMI:
   - CODESYS: di grup **Watch**, yang bisa membaca tetapi tidak bisa menulis.
   - Sysmac: di **Security Settings** server OPC UA.
   - TwinCAT: akun Windows terpisah di grup **Users** pada server OPC UA, bukan administratornya.
3. Di `.env`, isi user, kata sandi, dan sidik jari untuk PLC ini, misalnya `CODESYS_USER`, `CODESYS_PASSWORD`, dan `CODESYS_THUMBPRINT`. Awalan lainnya adalah `SYSMAC_` dan `TWINCAT_`. HMI hanya mengirim kata sandi ke PLC dengan sertifikat ini, dan selalu terenkripsi.
4. Jalankan `npm start`. HMI menampilkan **The PLC does not trust this HMI yet**. Di perangkat lunak PLC, pindahkan sertifikat `multi-plc-hmi` dari daftar yang ditolak atau dikarantina ke daftar tepercaya. Di CODESYS, mulai ulang runtime sesudahnya. TwinCAT secara bawaan memercayai semua klien, sehingga langkah ini terlewati. Untuk mematikannya, ubah `AutomaticallyTrustAllClientCertificates` menjadi `false` di `TcUaServerConfig.xml`.

Jika sertifikat PLC diganti, HMI berhenti login dan menampilkan **The PLC certificate does not match** sampai sidik jarinya diperbarui. Jika alamat IP CPU Omron diubah, sertifikatnya juga harus dibuat ulang. Lindungi `.env` dan folder `.data`, karena isinya kata sandi dan kunci privat HMI. Siapa pun yang bisa memakai editor flow dapat membacanya.

Tanpa user, HMI tersambung secara anonim dan tanpa enkripsi. Pakai cara ini hanya untuk runtime uji yang terpisah.

## Menampilkan sinyal Anda sendiri

Halaman Lines hanya cocok untuk ladder start dan stop dari contoh. Untuk program lain, buat halaman dari daftar sinyal. Halaman ini menampilkan nilai terkini setiap sinyal dan tidak pernah menulis ke PLC.

1. Simpan daftarnya sebagai berkas CSV. Sebagian besar `signals.csv` dari [multi-plc-agent](https://github.com/Wayan123/multi-plc-agent/tree/main/examples) bisa langsung dipakai. Daftar Siemens yang hanya berisi simbol data block tidak bisa.

   ```csv
   signal,reference,data_type,role,unit,description
   Motor,Y0,BOOL,output,,Motor konveyor
   Level,D100,INT,,mm,Level tangki
   ```

2. Periksa daftarnya. Langkah ini tidak menulis apa pun. Hasilnya menunjukkan sinyal mana yang tidak bisa dibaca, beserta alasannya:

   ```sh
   node signals.mjs delta=signals.csv
   ```

3. Tulis flow ke berkas baru. Anda bisa menambahkan PLC lain, masing-masing dengan satu daftar:

   ```sh
   node signals.mjs delta=signals.csv siemens=press.csv --out live-flows-hall1.json
   ```

4. Isi `HMI_FLOWS=live-flows-hall1.json` dan alamat PLC di `.env`, jalankan `npm start`, lalu buka <http://127.0.0.1:1880/dashboard/signals>. `GET /api/signals` memberikan data yang sama beserta alarmnya dalam JSON.
5. [Cocokkan nilainya](#mencocokkan-dengan-software-plc) dengan monitor online di software PLC Anda. Alamat yang salah bisa terlihat seperti nilai yang benar.

Halaman menyimpan kode dari versi yang membuatnya. Setelah memperbarui repositori ini atau mengubah daftarnya, ulangi langkah 3 dengan nama berkas baru, lalu ganti `HMI_FLOWS`.

Agen AI bisa mengerjakan langkah 2 dan 3 dengan tool MCP `nodered_build_flows` dari [repositori ini](../../../README.id.md).

| PLC di perintah | Alamat |
| --- | --- |
| `siemens` | `I0.0`, `Q0.0`, `M0.0`, `IW96`, `MD20`, `DB1.DBX0.0`, `DB1.DBW2`. Simbol dan data block teroptimasi tidak bisa |
| `omron` | `0.00`, `W0.01`, `H`, `A`, dan `D`, dengan atau tanpa nomor bit |
| `mitsubishi` | `X`, `Y`, `M`, `D`. Timer dan counter tidak bisa |
| `delta` | `X`, `Y`, `M`, `D`, serta kontak `T` dan `C` |
| `codesys`, `sysmac`, `twincat` | Nama variabel. Terbitkan variabelnya dan atur login seperti dijelaskan di atas |

Tipe data: `BOOL`, `INT`, `UINT`, `WORD`, `DINT`, `UDINT`, `DWORD`, dan `REAL`. Satu daftar bisa berisi 500 sinyal.

Bila PLC menolak sebuah alamat, halaman menampilkan **Refused** beserta alasannya di sinyal itu. Nilai lain tetap tampil. Cari `refused` untuk menemukan sinyal seperti ini. HMI mencoba lagi alamat yang ditolak setelah 5 detik atau lebih, jadi nilainya pulih setelah Anda mengunduh program yang sudah diperbaiki. Node Mitsubishi membaca bit per kelompok 16, misalnya X0 sampai X17, jadi satu bit yang ditolak ikut menyembunyikan bit lain di kelompoknya.

HMI hanya bisa dibuka dari komputer ini. Untuk membukanya di jaringan, isi `HMI_BIND`, `HMI_USER`, dan `HMI_PASSWORD_HASH` di `.env`; tanpa login, HMI menolak dijalankan. Login dikirim lewat HTTP biasa, jadi pasang proxy HTTPS di depannya. Isi `HMI_EDITOR=0` di komputer operator.

Untuk mengubah alamat atau halaman, sunting `plcs.json`, `src/engine.js`, atau `src/ui`, lalu jalankan `npm run build`. Perubahan yang Anda deploy lewat editor flow akan tertimpa oleh build berikutnya.

### Mencocokkan dengan software PLC

Lakukan sekali untuk setiap daftar baru, selagi HMI berjalan dan monitor online di software PLC Anda terbuka:

```sh
npm run compare -- --receipt compared-hall1.json
```

Alat ini menanyakan sinyal satu per satu. Ketik nilai mentah yang tampil di software PLC, dan baru sesudahnya nilai HMI ditampilkan. Alat ini hanya membaca HMI dan tidak pernah menulis ke PLC.

- Ketik angka seperti yang tampil di software PLC: `-5`, `16#00FF`, `#00FF`, atau `&100`. Tekan Enter untuk melewati sinyal dan `q` untuk berhenti.
- Bila berbeda, alat ini menyebut penyebab umumnya kalau ditemukan: urutan kata terbalik pada nilai 32-bit, salah tanda, atau yang diketik nilai setelah skala.
- Kecocokan pada 0 atau Off dihitung terpisah, karena alamat yang salah pun sering terbaca 0. Cocokkan lagi saat proses memberinya nilai lain. Jangan memaksa nilai di mesin yang sedang berjalan untuk ini.
- Pakai `--plc omron` atau `--find Level` untuk sebagian daftar. Berkas buktinya opsional, tidak memuat alamat jaringan, dan tidak pernah menimpa berkas lain.
- Bila HMI memakai login, isi `HMI_USER` dan `CHECK_PASSWORD` di environment.

### Menampilkan nilai dalam satuan sebenarnya

Tanpa skala, halaman menampilkan nilai mentah dari PLC. Tambahkan salah satu dari ini ke daftar untuk menampilkannya dalam satuannya:

| Kolom | Dipakai untuk | Contoh |
| --- | --- | --- |
| `factor`, `offset` | Nilai dengan langkah tetap. `offset` boleh kosong | `0.1` menampilkan 235 sebagai 23.5 °C |
| `raw_min`, `raw_max`, `value_min`, `value_max` | Sinyal analog. Keempatnya wajib diisi | `0,27648,0,100` menampilkan 13824 sebagai 50.0 % |

```csv
signal,reference,data_type,unit,factor,raw_min,raw_max,value_min,value_max
Suhu ruang,D100,INT,°C,0.1,,,,
Level tangki,D102,INT,%,,0,27648,0,100
```

- Nilai mentah tetap tampil di bawah nilai berskala, jadi Anda bisa mencocokkannya dengan software PLC.
- Nilai mentah di luar `raw_min` sampai `raw_max` diberi tanda. Nilai berskalanya tetap tampil, tetapi bisa jadi tidak berarti: kabel sensor yang putus sering terlihat seperti ini. Bila jauh di luar rentang, [alarm](#alarm-untuk-sinyal) juga muncul.
- Untuk sinyal terbalik, tukar `value_min` dan `value_max`.
- Tulis angka dengan titik desimal. Skala yang tidak lengkap, koma desimal, atau satuan seperti `0.1 degC` di samping skala menghentikan pembuatan, dan pesannya menyebut nama sinyalnya.
- Di `GET /api/signals`, `value` adalah nilai berskala dan `raw` adalah nilai dari PLC.

### Menyembunyikan nilai yang tidak valid

Sebagian program menyediakan bit yang menandakan apakah sebuah nilai bisa dipercaya. Saat sensor bermasalah, nilainya sering dikosongkan menjadi 0, lalu skala 4–20 mA menampilkannya sebagai 4 mA seolah-olah hasil pengukuran. Tulis nama bit itu di `valid_signal`:

```csv
signal,reference,data_type,unit,raw_min,raw_max,value_min,value_max,valid_signal
Tekanan,D101,INT,mA,0,6000,4,20,Tekanan valid
Tekanan valid,W0.01,BOOL,,,,,,
```

- Selama bit itu mati, halaman menampilkan **Not valid** dan nilai mentahnya, bukan nilai berskala. Hal yang sama berlaku bila bit itu sendiri tidak terbaca.
- Bila bit itu mati hanya selama satu pembaruan, halaman mempertahankan nilai valid terakhir. Sebagian ladder, seperti contoh XY-MD02, mematikan bit itu di setiap permintaan ke sensor yang sehat. Karena itu, kerusakan sungguhan terlihat satu pembaruan (0,5 detik) lebih lambat. Bila bit itu setiap kali mati lebih lama dari satu pembaruan, halaman tetap bergantian menampilkan nilainya dan **Not valid**.
- Bit itu harus berupa sinyal `BOOL` di daftar yang sama, dan nyala harus berarti valid.
- Bila protokol PLC sama sekali tidak bisa membaca bit itu, nilainya tidak dimasukkan ke halaman. Pesan pembuatan menyebut kedua sinyal.
- Nilai dan bitnya bisa berasal dari permintaan yang berbeda, jadi perubahan bisa terlihat terlambat satu pembaruan (0,5 detik).

### Alarm untuk sinyal

Flow ini juga punya halaman Alarms. Alarm baru memunculkan pemberitahuan di semua halaman. Anda bisa mengakuinya, atau menundanya 10 menit. Daftarnya tetap tersimpan setelah dimulai ulang. Halaman ini tidak pernah menulis ke PLC.

| Alarm | Kapan muncul |
| --- | --- |
| No valid data from the PLC | Tidak ada pembacaan selama 3 detik |
| Far outside its range | Nilai mentah lebih dari 2% di bawah `raw_min` atau 5% di atas `raw_max`, dihitung dari seluruh rentang |
| Not valid | `valid_signal` mati atau tidak terbaca. Nilai yang memakai bit yang sama berbagi satu alarm |
| Batas tercapai | Nilai yang tampil mencapai `alarm_low` atau `alarm_high` |
| Cannot be read | PLC menolak sinyal yang punya salah satu alarm di atas |

Tulis batasnya dalam satuan yang tampil di halaman. Boleh salah satu atau keduanya:

```csv
signal,reference,data_type,unit,raw_min,raw_max,value_min,value_max,alarm_low,alarm_high,alarm
Level tangki,D102,INT,%,0,27648,0,100,10,90,
Input cadangan,D103,INT,%,0,27648,0,100,,,off
```

- Sinyal yang punya rentang atau `valid_signal` langsung punya alarm tanpa kolom tambahan. Tulis `off` di kolom `alarm` untuk nilai yang tidak dipasangi sensor, misalnya input cadangan.
- Alarm muncul setelah 2 detik dan pulih setelah nilainya baik selama 10 detik, jadi derau tidak memunculkannya berulang kali. Tanda di halaman muncul seketika.
- Untuk 4–20 mA, alarm rentang muncul di bawah 3,68 mA dan di atas 20,8 mA. Transmiter yang mengikuti NAMUR NE 43 mengukur dari 3,8 sampai 20,5 mA dan melaporkan kerusakannya di luar 3,6 sampai 21 mA. Modul yang tidak bisa melaporkan nilai sejauh itu tidak akan memunculkannya.
- Selama sensor rusak atau PLC terputus, alarm batas tetap seperti keadaan terakhirnya.
- Batas yang tidak mungkin dicapai sinyalnya menghentikan pembuatan.
- Alarm ini hanya bekerja selama HMI berjalan, dan bergantung pada pembacaannya. Jangan memakainya untuk fungsi keselamatan atau sebagai satu-satunya pelindung mesin.

### Grafik tren

Halaman Trends menampilkan 10 menit atau 1 jam terakhir untuk maksimal empat sinyal, masing-masing satu grafik. Pilih sinyalnya di sana, atau tekan **Trend** di samping nilai di halaman Signals. Semua sinyal angka punya tren tanpa kolom tambahan.

- Grafik punya satu titik setiap 5 detik, dari nilai terendah sampai tertinggi yang terbaca selama itu. Lonjakan singkat yang sempat dibaca HMI tetap terlihat.
- Celah berarti tidak ada nilai yang valid: PLC terputus atau menolak alamatnya, atau `valid_signal` mati.
- Garis putus-putus menunjukkan `alarm_low` dan `alarm_high`. Arahkan penunjuk ke grafik untuk membaca nilainya.
- Sumbu tegak mengikuti nilai dan batasnya, jadi bandingkan angkanya, bukan kemiringan dua grafik. Nilai yang jauh di luar rentang digambar di tepi.
- **Save as CSV** menyimpan grafik untuk rentang waktu yang dipilih, berisi nilai terendah dan tertinggi tiap 5 detik. Celah menjadi sel kosong. Bila Excel menampilkan semuanya dalam satu kolom, centang **Decimal comma** lalu simpan lagi: Excel mengikuti region Windows. Region Indonesia membutuhkannya.
- Riwayat disimpan di memori. Riwayat dimulai dari awal saat HMI dimulai ulang, dan bukan catatan untuk mutu atau audit.
- `GET /api/trends` memberikan daftar sinyalnya. `GET /api/trends?signal=omron:Tekanan` memberikan titik-titik satu sinyal; ulangi `signal` untuk maksimal empat. Tambahkan `&format=csv&minutes=10` untuk berkas CSV, dan `&decimal=comma` untuk koma desimal dengan pemisah titik koma.

## Yang sudah diuji

- `npm test` menjalankan Node-RED dengan flow yang diterbitkan dan membaca ketujuh PLC lewat node PLC asli. Tes ini memeriksa setiap bit status, urutan start, trip karena guard, dan pemulihan setelah jaringan putus. Tes ini lulus di Windows dengan Node.js 24.15 dan di Linux (WSL) dengan Node.js 22.22.
- Untuk daftar sinyal, `npm test` juga membaca angka positif dan negatif 16 dan 32 bit, nilai `REAL`, dan alamat oktal lewat Node-RED, dari simulator S7comm, FINS, MC protocol, Modbus TCP, dan OPC UA. Alarm diperiksa untuk derau, bit yang mati sebentar, sensor putus, koneksi terputus, dan start ulang. `compare.mjs` diperiksa dengan daftar yang alamat, tanda, dan urutan katanya sengaja salah. Tren diperiksa untuk lonjakan, celah, riwayat satu jam penuh, dan jam komputer yang dimundurkan. Skala diperiksa dengan kedua jenis kolom, terbalik, dan di luar rentang, begitu juga nilai dengan sinyal validitas yang nyala, mati, dan tidak terbaca. Simulator juga menolak alamat yang menempel pada alamat yang benar, lalu menerimanya. Belum ada daftar yang dibaca dari PLC sungguhan.
- Halaman diperiksa di Chromium pada lebar 1600 px dan 390 px.
- **CODESYS Control Win V3 x64 3.5.21.0**, 27 Desember 2026, dengan user management aktif: HMI login lewat koneksi terenkripsi sebagai user grup **Watch** dan membaca runtime asli yang menjalankan [contoh 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/codesys/01-digital-interlock). Status yang tampil dan kedelapan variabel cocok dengan runtime dalam 14 langkah, termasuk jeda start 3 detik, trip karena guard dan E-stop, serta tidak ada restart saat Start ditahan. Runtime menolak semua penulisan oleh user ini. Kata sandi yang salah, sertifikat PLC yang tidak dikenal, dan HMI yang belum dipercaya masing-masing menampilkan pesannya sendiri. HMI tersambung lagi 6 detik setelah runtime yang dimatikan dihidupkan kembali. Ulangi langkahnya dengan [check-live.mjs](check-live.mjs).
- Pada uji itu, sertifikat dibuat dan dipercaya sebagai berkas di folder runtime, dan user ditambahkan lewat skrip. Langkah Security Screen di atas mengikuti dokumentasi CODESYS dan belum dijalankan.
- **Usermode runtime TwinCAT 3.1 build 4026 dengan TF6100 5.4.32**, 27 Desember 2026: HMI login lewat koneksi terenkripsi sebagai user Windows di grup **Users** dan membaca [contoh 01](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/beckhoff/01-digital-interlock). Ke-14 langkah yang sama cocok. Penulisan ke variabel yang memakai baris hanya-baca ditolak. Pesan untuk kata sandi salah, sertifikat PLC yang tidak dikenal, dan HMI yang belum dipercaya sudah tepat. HMI tersambung lagi 8 detik setelah TwinCAT dimulai ulang. Untuk 14 langkah itu, keempat input di-build tanpa baris hanya-baca.
- Pada uji itu, server disiapkan lewat antarmuka OPC UA-nya, bukan dengan TwinCAT OPC UA Configurator.
- **Belum diuji:** hardware PLC, lima PLC lain di luar simulator, server OPC UA milik Sysmac, modul Ethernet, dan gateway. Simulator di `sim/` hanya melayani permintaan baca yang dipakai di sini.

## Batasan

- E-stop dan guard di sini hanya tampilan status. Gunakan perangkat keselamatan terpisah untuk fungsi keselamatan.
- HMI membaca setiap 0,5 detik. Kejadian yang lebih singkat bisa terlewat, dan HMI menyebutkannya bila penyebab stop tidak terlihat.
- Setelah jaringan putus, Siemens bisa perlu sekitar 15 detik untuk tersambung lagi.
- OPC UA memakai node kecil khusus baca di folder `nodes/`. Bila Anda mengimpor `flows.json` ke Node-RED lain, salin folder ini, pasang `node-opcua`, dan tambahkan `opcuaServers` dari `settings.cjs`.
- `node-red-contrib-modbus` mengunduh satu dependensi dari server pembuatnya, bukan dari npm. Hash-nya dikunci di lockfile.
- `settings.cjs` memperbaiki tiga masalah di `node-red-contrib-mcprotocol` 1.2.1: fungsi yang tidak ada di Node.js 24, pembacaan yang tidak pernah pulih bila koneksi putus di tengah permintaan, dan alamat yang ditolak tetapi terlihat seperti PLC yang tidak menjawab. Salin bagian-bagian itu bila Anda mengimpor flow Mitsubishi ke tempat lain.
- `nodes/s7-read.js` membaca variabel S7 dengan pustaka dari `node-red-contrib-s7`, karena node bawaannya membuang semua nilai bila PLC menolak satu variabel. Salin juga berkas ini dan `nodes/s7-read.html` bila Anda mengimpor flow Siemens ke tempat lain.
- `npm audit` melaporkan 39 masalah (14 tinggi) di dalam Node-RED 5.0.12, versi terbaru per 27 Desember 2026. Letaknya di node `html`, pemasang paket, perintah `node-red admin`, dan pemeriksaan versi node yang terpasang. Flow ini tidak memakai node `html`, dan `settings.cjs` mematikan pemasangan paket. Jangan jalankan `npm audit fix --force`: perintah itu memasang Node-RED 1.3.7. Perbarui saat rilis perbaikannya tersedia.
