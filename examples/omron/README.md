# Binding baca-saja untuk tujuh contoh Omron

Folder ini berisi kontrak binding baca-saja dan [data latihan NB](../../docs/operations/omron-nb-offline.md). Program PLC dan manifest berada di [multi-plc-agent/examples/omron](https://github.com/Wayan123/multi-plc-agent/tree/main/examples/omron). Tidak ada koneksi perangkat atau proyek HMI native di sini.

- [`bindings.json`](bindings.json): delapan pasangan contoh/varian untuk tujuh contoh; `05-cp1h-xy-md02` wajib memiliki dua varian CP1H.
- [`bindings.schema.json`](bindings.schema.json): JSON Schema 2020-12 untuk struktur dan pasangan ID/model yang diperbolehkan. Tidak memerlukan pengambilan schema melalui jaringan saat dipakai lokal.
- [`example-refs.json`](example-refs.json): SHA-256 untuk tujuh manifest pada [revisi PLC yang diperiksa](https://github.com/Wayan123/multi-plc-agent/tree/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron).
- [Panduan operasional](../../docs/operations/omron-examples.md): resolusi sumber, kontrak sinyal, pemeriksaan integrasi, dan batas klaim.

## Contoh dan prompt kanonis

| ID | Model / CPU | Prompt |
| --- | --- | --- |
| `01-cp1h-x40dt-d` | CP1H-X40DT-D / CP1H X | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/01-cp1h-x40dt-d/prompt.md) |
| `02-cp1h-xa40dt-d` | CP1H-XA40DT-D / CP1H XA | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/02-cp1h-xa40dt-d/prompt.md) |
| `03-cp1h-xa-analog` | CP1H-XA40DT-D / CP1H XA | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/03-cp1h-xa-analog/prompt.md) |
| `04-analog-scaling` | CP1H-XA40DT-D / CP1H XA saja | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/04-analog-scaling/prompt.md) |
| `05-cp1h-xy-md02` | CP1H-X40DT-D **dan** CP1H-XA40DT-D / X dan XA | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/05-cp1h-xy-md02/prompt.md) |
| `06-cp2e-n30dt-d-xy-md02` | CP2E-N30DT-D / profil editor CP2E-N, CPU N | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/06-cp2e-n30dt-d-xy-md02/prompt.md) |
| `07-cp1h-x40dt-d-traffic-light` | CP1H-X40DT-D / CP1H X | [prompt.md](https://github.com/Wayan123/multi-plc-agent/blob/d298b432c6a91ab3682e9f94ca1781d23f32685c/examples/omron/07-cp1h-x40dt-d-traffic-light/prompt.md) |

Setiap binding mengacu ke `signal_id` di `signals.csv` contoh yang sama. `hmi_tag` adalah **identitas logis lokal yang diusulkan**, bukan klaim tag telah dibuat di Haiwell/NB-Designer. Server `hmi_agent` tidak mengimpor file ini atau membuat koneksi PLC. Semua `access` bernilai `read`, termasuk `start_pb` dan `output_command`: keduanya hanya ditampilkan, bukan tombol/setpoint yang dapat ditulis.

Pada 2026-10-31, ketujuh program (enam contoh, contoh05 dua varian) sudah ditulis melalui MCP, dibaca balik identik, dan compile CX-Programmer9.75 **0 error/0 warning** pada profil CP1H X, CP1H XA, atau CP2E N yang sesuai. Bukti dan file native ada di manifest kanonis. Hardware dan CX-Simulator **not_run**; model mnemonic offline bukan simulator Omron. Hasil tersebut tidak membuktikan koneksi ke HMI.

Contoh07 juga telah dibaca balik melalui MCP dan dikompilasi dengan 0 error/0 warning. Ini contoh pendidikan; bukan pengendali lalu lintas tersertifikasi dan belum diuji pada hardware atau CX-Simulator.
