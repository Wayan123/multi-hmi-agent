# Haiwell start-page discovery

**Decision:** keep the editor off the network. A user-run probe can inspect the start page. The MCP server can compare filtered observations without receiving an administrative session. No evidence here authorizes clicks or proves import, compilation or simulation.

## Why another probe?

On 3.50.1.19 the operator ran UI Automation at the same integrity as the editor. The local report showed 44 panes, two windows and zero actionable controls (exit 5). That rules out a privilege mismatch for that inspection, not a missing accessibility implementation. The earlier medium-integrity refusal remains valid.

## Window ownership

Reject a null root. Enumerate descendants once and validate the owning process, including for handles returned through accessibility. A standard menu may be absent even when a custom menu is visible. [EnumChildWindows](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumchildwindows) · [GetWindowThreadProcessId](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindowthreadprocessid)

## MSAA

Request the client object. For integer children query the parent with the returned ID; for dispatch objects query the object itself. A matching label is not an invocation test. [AccessibleObjectFromWindow](https://learn.microsoft.com/en-us/windows/win32/api/oleacc/nf-oleacc-accessibleobjectfromwindow) · [AccessibleChildren](https://learn.microsoft.com/en-us/windows/win32/api/oleacc/nf-oleacc-accessiblechildren) · [WindowFromAccessibleObject](https://learn.microsoft.com/en-us/windows/win32/api/oleacc/nf-oleacc-windowfromaccessibleobject)

## Visual fallback

Run recognition on a reviewed menu strip only. A text match does not supply an HWND. Verify the recognizer on the actual host; do not assume desktop WinRT availability. [RecognizeAsync](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.recognizeasync?view=winrt-26100) · [WinRT desktop limits](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/winrt-api-desktop-app-support)

## Remote desktop or local tool?

TailRemote documents a browser viewer, network host and Windows capture. It could help a human view a remote display. The host documentation does not establish a Haiwell semantic API. Adding a remote desktop would expand access without solving this identification problem. Retain the existing SDK-free MCP stdio contract (2025-06-18), not a new network endpoint. [Windows host](https://github.com/LewisOrton/tailremote/blob/main/windows/README.md) · [MCP tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)

## Open questions

[Subsequent operator evidence](../docs/operations/haiwell-runner-verification.md) showed seven matching MSAA and OCR labels and no matching standard menu labels. The probe does not establish a unique role or parent for each label. OCR agreement across reports cannot establish that the observations were simultaneous.

## Sources

API and product references are linked above. Local evidence: operator-run UIA report, redacted totals only. The original report and user screenshot are not distributed.
