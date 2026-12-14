# Weintek process trainer: native objects and evidence

## Decision
Use one local 16-bit unsigned process value. Separate active indications from recorded transitions and a selected recipe from its application. The following is a design recommendation, not a simulator result. [V6.10.01 contents](https://dl.weintek.com/public/EBPro/UserManual/eng/EasyBuilder-Pro-V61001-UserManual-eng.pdf)

## Alarms and events
One Event (Alarm) Log word condition feeds Alarm Display. On cMT, enable Save to history on the individual event for Event Display. Use internal HMI storage only. Check a normal value, alarm, acknowledgement while high, then recovery. Acknowledgement alone must not count as recovery. [Event Log §§7.1–7.3, pp. 2–11](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-07-Event-Log-UserManual-eng.pdf) [Objects §§13.5, 13.17, 13.21–22, pp. 23–24, 117, 155–170](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf)

## Sampling and trend
Create time-based Data Sampling and select it as the source of Trend Display. cMT combines real-time and history in one trend. Verify successive plateaus and time progression, not a static chart or history export. One-second sampling is a design choice. [Data Sampling pp. 2–3](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-08-Data-Sampling-UserManual-eng.pdf) [Objects §§13.5, 13.17, 13.21–22, pp. 23–24, 117, 155–170](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf)

## Selection and navigation
Recipe View selects a zero-based record. Use an explicit local transfer with matching unsigned format. cMT supports a configured transfer using command 5; command 6 updates the record instead and is outside this design. A Function Key can change the full-screen base window. Verify selection, applied value, unchanged source records and return navigation independently. [Recipe Database pp. 4, 13, 16, 19](https://dl.weintek.com/public/Document/UM0/Recipe-Database-UserManual-eng.pdf) [Objects §§13.5, 13.17, 13.21–22, pp. 23–24, 117, 155–170](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-13-Objects-UserManual-eng.pdf)

## Open questions
Verify actual editor selectors, simulation storage scope and trend timing on V6.10.01.371s. Phase 2 observed an SD-card error even on a blank source; do not rely on defaults. No evidence yet of persistence across restarts, deployment or communication. Do not edit shared simulator files or issue clear commands. [Phase 2 evidence](../docs/operations/weintek-offline.md)

## Sources
Weintek V6.10.01 manual and chapters 7, 8 and 13; Weintek Recipe Database usage guide. Local results are separate from product documentation.
