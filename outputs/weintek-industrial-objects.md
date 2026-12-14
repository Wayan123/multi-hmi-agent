# Weintek native editing and controls: Phase 1–2

## Executive summary
Use the installed editor on a fresh copy. Plan local addresses and object geometry before a write. Treat build, reopened content, interactive behavior and process exits as independent results. The ten requested capabilities are not ten distinct editor commands. [1, §§3, 6, 9; 2]

## Editing and shutdown
Profile edits X/Y and width/height; pinned objects resist these changes. Quick Copy uses Ctrl-drag; this does not establish a safe automation selector. Validate identity, inventory changes and unaffected objects on reopen. A selected tree row alone is not proof of deletion. The manual distinguishes offline simulation from online operation. [1, §§3.4–3.6, 6.5, 9.5]

On this host, the previous simulation viewer returned 0 and the editor that opened the simulation copy returned 10; without simulation the editor returned 0. No meaning for 10 was established from the surveyed documentation. Test the source of that difference without weakening the engineering exit policy. [3]

## Object contracts and proposed probes
- Momentary is a Set Bit mode: observe off, held on and released off. Word Lamp value mode uses a word and an offset; exercise distinct states. [2, §§13.2–3]
- Use a local Slider with constant limits to drive a Bar Graph and Meter Display. Check both ends and an intermediate value rather than the presence of a graphic. [2, §§13.8, 13.15–16]
- A 16-bit X-only Moving Shape consumes state and displacement in adjacent words. Reserve its travel area. Picture Library is a property resource, not Picture View. Inspect the selected picture and its rendered appearance. [2, §13.13; 1, §9.3]
- Limit Function Key to a defined local action such as changing a base window. Test the destination, not just a press. Date/Time displays the clock; do not set system time. ASCII requires controlled word count, byte order and input disabled for display. Test with known non-symmetric characters. [2, §§13.5, 13.58, 13.10]

## Caveats and open questions
The installed build's dialog IDs, cMT model availability, editor control of duplicate/delete, and 2×3 runtime remain native questions. Do not simulate unreviewed projects. Display evidence cannot establish physical machine safety.

## Sources
1. [Weintek EasyBuilder Pro 6.10.01 manual](https://dl.weintek.com/public/EBPro/UserManual/eng/EasyBuilder-Pro-V61001-UserManual-eng.pdf)
2. [Objects, chapter 13, 6.10.01](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf)
3. [Local offline runbook](../docs/operations/weintek-offline.md), 2026-12-14.
