# Contributing to multi-hmi-agent

[Bahasa Indonesia](CONTRIBUTING.id.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md)

Use [Issues](https://github.com/Wayan123/multi-hmi-agent/issues) for reproducible problems and proposals. Discuss a new vendor or a change of authority before implementing it. The repository owner reviews and merges changes. Use `fix/…`, `feat/…` or `docs/…` branches.

## Local checks

Use Python 3.11+, Node.js 22 and the [graphics prerequisites](README.md#tests). No vendor installation is required:

```sh
python -m unittest discover -s tests -v
node --test tests/conveyor.test.cjs
```

Some tests skip without vendor samples or Windows PowerShell. Report skips. Never launch attended desktop sessions in CI. For local package setup, use `python -m pip install .` in your chosen environment. See [README](README.md) for optional extras.

## What counts as evidence

- Readers: include a minimal synthetic input or a lawful reproduction procedure. Test user-visible failures as well as successful reads. Do not decode protected formats.
- Writers: keep preview and authorization separate. Use a fresh local workspace and an owned editor. Reject unsupported targets, operator input, unexpected dialogs and changed source files. Never attach to a personal project or change device state.
- Include editor build, language, model, resolution, scale, tool arguments, compiler counts, independent saved-property checks and exit results. State separately what was simulated. Do not claim hardware tests or safety certification from a successful build.
- Submit original, redistributable work only. Exclude vendor software, sample projects, manuals, customer data, raw logs, credentials and workstation paths. Review screenshots before sharing. Keep both README files consistent.

## Developer Certificate of Origin

Sign off each commit with `git commit -s -m "weintek: describe the change"`. The `Signed-off-by` trailer certifies the [DCO 1.1](https://developercertificate.org/). Contributions are under [Apache-2.0](LICENSE). Explain provenance and update [NOTICE](NOTICE) when appropriate.
