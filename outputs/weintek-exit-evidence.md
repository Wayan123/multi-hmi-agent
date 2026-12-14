# EasyBuilder Pro shutdown: evidence and limits

**Finding.** On the tested cMT3071 profile, waiting for the simulator processes is necessary for cleanup but did not turn editor exit 10 into zero. Treat this as a warning only on an otherwise verified simulation copy. Never apply the exception to authoring or readback.

## Controlled observations

On 2026-12-14 we opened three fresh copies of the same four-screen source in EasyBuilder Pro 6.10.01.371s. The editor alone returned 0. In each of two offline runs, the editor launched cMTViewer.exe, which launched com_c30.exe. We checked executable locations, parentage, sessions and creation times. We closed only the owned viewer, observed both process handles signaled, then waited a further 1.5 seconds before closing the host. Both times the viewer returned 0, the helper 62097 and the editor 10. All source hashes were unchanged; no matching processes remained. These observations test shutdown, not operator control scenarios. [Local comparison](#sources)

## Interpretation

Weintek distinguishes offline simulation from an online PLC session [1]. Windows process exit values can come from an application or an exception [2]. Use a signaled process handle before interpreting a result [3]. A disappearing window alone cannot prove that the runtime stopped. The previous writer measured the viewer but not the helper. Check both, and fail closed if identity, termination or status is unknown.

Earlier independent engineering sessions also produced Application Error events with 0xC0000409. This is consistent with fast fail [4]; the module name alone does not identify the fault's cause. These events are not the 10/62097 signature. Do not reuse a failed build as a successful receipt or silently retry a write.

## Open questions

No authoritative meaning for 10 or 62097 was found in the material reviewed. A successful run does not establish unattended reliability, causality or behavior on another version. Vendor confirmation or a supported diagnostic trace would be needed.

## Sources

1. [Weintek V6.10.01, ch. 3, §§3.4–3.6](https://dl.weintek.com/public/EBPro/UserManual/eng/UserManual_separate_chapter/Chapter-03-Create-an-EasyBuilder-Pro-Project-UserManual-eng.pdf)
2. [Microsoft: GetExitCodeProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getexitcodeprocess)
3. [Microsoft: WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)
4. [Microsoft: __fastfail](https://learn.microsoft.com/en-us/cpp/intrinsics/fastfail?view=msvc-180)
5. Local comparison: private comparison.json and two viewer captures; earlier engineering errors from the Windows Application log. No vendor binaries or workstation identifiers are distributed.
