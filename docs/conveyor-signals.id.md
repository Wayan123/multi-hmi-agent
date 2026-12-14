# Sinyal conveyor: tag HMI dan alamat PLC

*English (default): [conveyor-signals.md](conveyor-signals.md)*

multi-plc-agent dan repo ini memakai test case conveyor yang sama: start/stop dengan E-stop, horn peringatan 3 detik sebelum motor jalan, dan berhenti setelah satu batch 10 produk. [`examples/conveyor/signals.csv`](../examples/conveyor/signals.csv) mencantumkan setiap sinyal conveyor satu kali, beserta tag HMI Haiwell dan alamat atau simbol yang dipakai tiap software PLC di demo dan test multi-plc-agent. [`examples/conveyor/SOURCES.md`](../examples/conveyor/SOURCES.md) menyebut file dan baris sumber setiap sel.

## Kolom

| Kolom | Arti |
| --- | --- |
| `signal` | Nama netral, unik |
| `direction` | `in` (input lapangan ke PLC), `out` (output PLC), `internal` (marker, timer, counter, atau nilai khusus HMI) |
| `type` | `BOOL`, `INT`, `TIMER`, atau `COUNTER` |
| `hmi_tag` | `Name` tag dari [`tags.csv`](../examples/haiwell/Haiwell_Conveyor_Test/tags.csv), ditulis polos. Di script task dan binding layar Haiwell tag yang sama ditulis `$Conveyor.<Name>` |
| `mitsubishi_gx2` … `haiwell_plc` | Alamat atau simbol di demo conveyor software PLC itu. Kosong bila tidak ada sumber yang menyebutkannya |

`tests/test_signals.py` memeriksa bahwa setiap tag HMI ada di `tags.csv`, nama sinyal unik, kolom vendor dikenal, arah valid, sel tidak berisi spasi, dan tidak ada software yang memakai satu alamat untuk dua sinyal fisik.

## Tag HMI saat ini internal

Proyek conveyor Haiwell ([`conveyor.task.js`](../examples/haiwell/Haiwell_Conveyor_Test/conveyor.task.js)) adalah simulasi. Ke-13 tagnya variabel internal, dan script task HMI sendiri yang menjalankan state machine yang biasanya dijalankan PLC. Tidak ada PLC yang terhubung.

Saat HMI dihubungkan ke PLC, setiap `hmi_tag` diikat ke alamat di kolom vendor tersebut, dan logika pindah ke program PLC. HMI lalu hanya menulis perintah dan menampilkan status. Beberapa tag HMI tidak punya pasangan di PLC (`InputLock`, `State`, `TargetAccepted`) karena hanya ada untuk simulasi, dan beberapa sinyal PLC tidak punya tag HMI (lampu batch, run request). Demo PLC memakai preset tetap 10, jadi `batch_target` tidak punya alamat PLC.

Dua perbedaan makna penting saat mengikat:

- Perintah HMI berupa event sesaat yang dihapus script task setiap scan. Di PLC, `stop` dan `estop` adalah input normally closed (PLC membaca 1 saat sehat), sedangkan tag HMI `EStopActive` bernilai 1 saat E-stop aktif.
- `PrestartElapsed` adalah milidetik yang dihitung script HMI; timer PLC punya satuan sendiri (TON `T#3s`, Omron `TIM #30` dalam 0,1 s, Delta `K30`, Schneider `%TM0` preset 3 basis 1 s).

## E-stop di HMI hanya status

E-stop yang tampil di HMI hanya tampilan status. Itu tidak pernah fungsi keselamatan: HMI atau program PLC standar tidak boleh menjalankan emergency stop. E-stop yang sebenarnya ada di hardware keselamatan bersertifikat yang memutus motor langsung. Di test case ini `EStopActive` hanya mensimulasikan status.
