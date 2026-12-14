# cMT3071 panel: native engineering choices

## Decision
Create one disconnected Local HMI panel. Give the macro and operator controls disjoint storage. Generate validated layouts, not user-provided automation or macro text. These are project design decisions.

## Findings
- Use a Toggle Switch with the same local read and write bit, and a manual Set Bit with a deliberate Set ON or Set OFF action. Momentary and periodic operations have different semantics. [1, §§13.3, 13.6]
- Use two Numeric objects. Disable Allow input on the monitor and enable it on the editor. A 16-bit unsigned value takes one word. [1, §13.9]
- Label duplication copies content; it is not evidence that an independent text object or shape was placed. Check the native object inventory. [2, §§9.3–9.4]
- Use one Periodical execution trigger, not an additional startup trigger. [3, §18.2]
- Fully compile before testing. Offline simulation needs no connected device. Do not infer it from a clean build or use Online Simulation. [4, §§3.4–3.6]

## Open questions
The manuals do not verify the installed UIA controls, drawable geometry, input keypad or runtime. Check the exact installed version by saving, reopening, and observing the offline viewer. Static text and shape creation remain native checks, not manual-derived claims.

## Sources

[1] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf

[2] https://dl.weintek.com/public/EBPro/UserManual/eng/EasyBuilder-Pro-V61001-UserManual-eng.pdf

[3] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-18-Macro-Reference-UserManual-eng.pdf

[4] https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-03-Create-an-EasyBuilder-Pro-Project-UserManual-eng.pdf

