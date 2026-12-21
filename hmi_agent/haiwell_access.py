"""Assess supplied, untrusted start-page observations without accessing a desktop."""

MENUS = ("Project", "Edit", "View", "Debug", "Tool", "General", "Help")
_LABELS = {"type": "array", "items": {"type": "string", "enum": list(MENUS)},
           "maxItems": len(MENUS), "uniqueItems": True}
_BOUNDS = {"windows": (1, 500), "visible": (1, 500), "buttons": (0, 500),
           "nodes": (0, 500), "errors": (0, 1501), "actionsInvoked": (0, 0)}
_FIELDS = {key: {"type": "integer", "minimum": low, "maximum": high}
           for key, (low, high) in _BOUNDS.items()}
_FIELDS.update(truncated={"type": "boolean"}, win32=_LABELS, msaa=_LABELS)
TOOL = {
    "name": "haiwell_assess_start_page",
    "description": "Compare supplied Haiwell 3.50.1.19 Win32/MSAA and OCR menu labels. No file access, live connection or editor actions. Labels do not verify invocation.",
    "inputSchema": {
        "type": "object", "additionalProperties": False, "minProperties": 1,
        "properties": {"ocr": _LABELS, "native": {
            "type": "object", "additionalProperties": False, "required": list(_FIELDS), "properties": _FIELDS,
        }},
    },
}


def _labels(value: object) -> set[str]:
    if (not isinstance(value, list) or len(value) > len(MENUS)
            or any(item not in MENUS for item in value) or len(set(value)) != len(value)):
        raise ValueError("Expected unique, known Haiwell menu labels")
    return set(value)


def assess(arguments: dict) -> dict:
    if not arguments or arguments.keys() - {"native", "ocr"}:
        raise ValueError("Supply only a filtered native or OCR observation, or both")
    visual = _labels(arguments.get("ocr", []))
    labels = set()
    partial = None
    if "native" in arguments:
        report = arguments["native"]
        if (not isinstance(report, dict) or report.keys() != _FIELDS.keys()
                or type(report["truncated"]) is not bool
                or any(type(report[k]) is not int or not lo <= report[k] <= hi
                       for k, (lo, hi) in _BOUNDS.items())
                or not report["buttons"] <= report["visible"] <= report["windows"]):
            raise ValueError("Invalid read-only start-page inventory")
        msaa = _labels(report["msaa"])
        if len(msaa) > report["nodes"]:
            raise ValueError("More MSAA labels than inspected nodes")
        labels = msaa | _labels(report["win32"])
        partial = report["truncated"] or report["errors"] > 0
    return {
        "evidence": "native_labels" if labels else "visual_only" if visual else "no_menu",
        "native_labels": sorted(labels), "visual_labels": sorted(visual),
        "agreement": sorted(labels & visual), "partial": partial, "invocation_verified": False,
    }
