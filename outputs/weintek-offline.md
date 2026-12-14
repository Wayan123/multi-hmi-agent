# Weintek offline feasibility — 2026-12-13

## Decision
Use the installed EasyBuilder Pro 6.10.01 editor and test with a fresh local project. Do not control a connected viewer. This is a design choice, not a native pass.

## Findings
- The cMT source is `.cmtp`, the compiled artifact `.cxob`. Save and full compilation are separate. Off-line simulation needs no connected device; On-line simulation and the standalone network viewer are outside this exercise. [1]
- Use six Bit Lamps with distinct read addresses, not Toggle Switches. Disable inversion and blinking; test state 0 vs state 1. [2]
- Use a named compiled macro with Periodical Execution, not a macro left under development. Do not also schedule Window Cycle. [3]
- Resolve each control again after modal changes. Availability of Invoke on the startup dialog does not predict canvas access. [4]
- Preserve human approval and the existing read-only server. Only expose concrete bounded capabilities with checked arguments. [5]

## Open questions
The vendor manuals do not establish which actions the installed UIA provider exposes. Require readback from reopened editor properties and observation of the actual simulator. A generated macro, fixture, file hash or static UI report cannot substitute. Five round trips use the existing trainer observation contract (examples/omron/nb-trainer/replay.json), not evidence of a PLC run.

## Sources

[1] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-03-Create-an-EasyBuilder-Pro-Project-UserManual-eng.pdf

[2] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf

[3] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-18-Macro-Reference-UserManual-eng.pdf

[4] https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-control-patterns-overview

[5] https://modelcontextprotocol.io/specification/2025-06-18/server/tools
