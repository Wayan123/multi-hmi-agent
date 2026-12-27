# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/). Nothing has been released yet; everything below is unreleased. Entries for the research and Haiwell work keep their original Indonesian wording.

## [Unreleased]

### Added
- Add a [Node-RED web HMI](examples/nodered/multi-plc/README.md) that reads seven PLCs from six brands at once over S7comm, FINS, MC protocol, Modbus TCP and OPC UA. It shows why a line is stopped, manages alarms and marks lost data. Protocol simulators are included. It was checked against a CODESYS Control Win and a TwinCAT usermode runtime; no PLC hardware has been tested.
- Build a read-only Node-RED page from your own signal list, with `node signals.mjs` or the MCP tool `nodered_build_flows`. It reports every signal the PLC protocol cannot read. The MCP server writes the flows only when started with `--nodered-output`.
- Name each address that the PLC refuses in the Node-RED HMI, with the reason. On the signal page, one wrong address no longer hides the other values of that PLC. This includes S7comm and MC protocol, whose nodes drop the whole read or the reason.
- Read Omron Sysmac and Beckhoff TwinCAT 3 over OPC UA in the Node-RED HMI, each with its own encrypted login. TwinCAT was checked with TF6100 on a usermode runtime, Sysmac only with a simulator.
- Fix the Node-RED HMI showing no data for a Mitsubishi PLC until restart when the connection dropped during a request.
- Log in to CODESYS over encrypted OPC UA in the Node-RED HMI, so the user management of the PLC can stay on. The password is sent only to a PLC whose certificate matches the configured thumbprint.
- Run the Linux checks of a commit on your own instabox sandbox with `scripts/instabox-ci.sh`.
- Add eight greenhouse displays with synthetic readings and a six-lamp CP2E display for manual PC import. Follow the [English](examples/haiwell/README.md) or [Indonesian](examples/haiwell/README.id.md) walkthrough for save, import and reopen checks.
- Inspect, configure or explicitly confirm a fixed Haiwell offline PC profile in an attended Windows session. Device selection and saving remain outside the runner.
- Preview the Haiwell Project selector or run an attended, opt-in Project → New project dialog test outside MCP. The operator dismisses the dialog.
- Inspect the Haiwell start page through Win32 and MSAA, recognize a supplied menu strip locally and compare filtered labels with `haiwell_assess_start_page`. The MCP server cannot drive the editor.
- Preview and generate an offline Haiwell CP2E lamp package with `haiwell-export`. Recheck the local bindings and layout without starting an editor or contacting a PLC.
- Preview the Omron CP2E ping-pong example as six read-only indicators, build a cMT3071 project with operator approval and compare the offline viewer sequence with the PLC scan model. The attended test required a separate simulation run.
- Separate attended Weintek writer for cMT3071 projects, object edits on disposable copies, offline simulation and a four-window tank example. The default MCP remains read-only.
- Per-process engineering exits, verified editor → viewer → runtime ownership, bounded shutdown waits and separate runtime diagnostics.
- Contributor sign-off, issue forms, security guidance and Windows-only Weintek dependencies.
- Riset awal Haiwell SCADA dengan sumber resmi dan pemeriksaan instalasi lokal.
- Spesifikasi serta rencana test conveyor native, disetujui pengguna.
- Runner PowerShell read-only sekali jalan (`tools/haiwell/Inspect-HaiwellEditor.ps1`) yang menolak target non-Haiwell, PID stale, dan privilege mismatch. Tidak self-elevate atau membuka bridge. Dua regression test menjalankan penolakan target nyata; smoke pada editor aktual menolak privilege mismatch dengan exit 2.
- Jalur A (impor XML) dipilih pengguna. Format `.hwExport` dipetakan dari 80 file vendor dan metadata assembly (`HwExportModel`, versi 3).
- `conveyor.task.js` (state machine task 100 ms) dengan 9 test Node yang menjalankan teks script yang sama; 4 mutasi tertangkap.
- `tags.csv` berisi 13 tag internal.
- `tools/haiwell/hwexport.py`, pembaca `.hwExport` read-only, dengan 4 test pada file vendor nyata.
- Pemeriksaan keamanan `vaveinn/TIA-HMI-MCP` (SkillSpector 27/100 MEDIUM; tidak berlisensi, jadi hanya polanya yang diambil).
- Paket `hmi_agent`: model layar netral, checker layout (9 aturan, tiap temuan membawa `fix`), render wireframe PNG/SVG, dan server MCP stdio read-only tanpa dependensi.
- Adapter Haiwell `.hwExport` (termasuk grup `Grp_*` dan latar transparan) dan Omron NB-Designer `.nbp`/`.whe`. Kinco `.dpj`, Delta `.dpa`, dan Mitsubishi `.GTX` ditolak dengan alasan.
- 34 test Python (adapter pada file vendor asli, server lewat JSON-RPC stdio) dan smoke MCP pada 3 proyek nyata.
- Shared conveyor signal map `examples/conveyor/signals.csv`: each signal of the multi-plc-agent conveyor demo with its Haiwell HMI tag and the address or symbol in 8 of the 9 PLC tools (GX Works2 has no text source). `examples/conveyor/SOURCES.md` names the file and line behind each cell; `tests/test_signals.py` checks the map against `tags.csv`. Explained in `docs/conveyor-signals.md` and `docs/conveyor-signals.id.md`.
- `pyproject.toml` for the package `multi-hmi-agent` with the console script `multi-hmi-agent` and the optional extra `render` (Pillow). Python 3.10+, no required dependencies.
- `LICENSE` (Apache-2.0) and `NOTICE` (credit for the ideas taken from vaveinn/TIA-HMI-MCP, trademarks, safety).
- English `README.md` as default with the Indonesian text in `README.id.md`, both with a Related section pointing to multi-plc-agent.
- `ROADMAP.md`.
- CI checks core MCP on Python 3.10, runs both suites on Ubuntu and Windows with Python 3.11 and 3.13, and scans history with Gitleaks. The graphics extra requires Python 3.11+ and Pillow 13+.

### Fixed
- `hmi_check_layout` no longer passes a project it could not check. A project without screens, or with screen files that are missing or outside its folder, now fails with `no_screens` or `missing_screen`. Selecting one `screen` still checks only that screen.
- Warn about switches without a tag or address (`Set Bit`, `Set Word` and `Multi-State Set` in NB-Designer; `BitSw`, `WordSw`, `MutiSw` and `SlideSwitch` in Haiwell) and about unbound lamps, fields and displays whose size could not be read. A lock tag no longer counts as the binding of a Haiwell switch.
- List items of unknown types in `unclassified_items` and mention them in `next_action`, because touch size, overlap and binding are not checked for them. `shared_bindings` lists tags written by several buttons, for information only.

### Changed
- Analisis ulang: manifest editor meminta `requireAdministrator`; inilah penyebab High integrity. Tidak ada jalur medium resmi.
- Generator `.hwExport` ditunda sampai ada ekspor seed dari editor; prosedur di `docs/operations/haiwell-path-a-import.md`.
- The package version has a single source, `hmi_agent.__version__`; the MCP `serverInfo` and the package metadata read it.
- The PowerShell runner tests are skipped when Windows PowerShell is not available (Linux CI).
- Updated all seven read-only Omron references to the public `examples/omron` catalog.

### Known issues
- A complete simulation can still return editor 10, viewer 0 and runtime 62097. This is a warning, not a clean shutdown. Intermittent engineering crashes remain failures.
- Probe aktual menemukan runner Medium dan editor High integrity; native write dihentikan.
- Proyek test native, compile dan runtime simulation di editor Haiwell belum tersedia; menunggu ekspor seed `Haiwell_Conveyor_Seed` dari pengguna.
