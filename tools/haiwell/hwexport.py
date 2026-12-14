"""Read-only summary of a Haiwell SCADA .hwExport file.

The .hwExport format is the XML serialization of the editor's HwExportModel
(observed in HaiwellScada3 3.50.1.19, Windows/Versions=3). This tool only
reads; it never writes an .hwExport, so it cannot produce a file the editor
would reject. Use it to inspect seed exports before any generator is built.

    python3 tools/haiwell/hwexport.py path/to/file.hwExport
"""

import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

# Attributes on a screen symbol that hold a variable name. Observed on
# BitSw/BitLamp/NumShowIput/TxtBlock in vendor screens; "-id" twins are
# skipped because the name is what the user configures.
_BINDING = re.compile(r"^[A-Za-z]*Var$")
_SYMBOL = re.compile(r"<g\b[^>]*\bsym-type=\"[^\"]+\"[^>]*>")
_ATTR = re.compile(r"([A-Za-z_:\-]+)=\"([^\"]*)\"")


def _dict_entries(element):
    """Yield (key, value-element) pairs of a Scada SerializableDictionary."""
    if element is None:
        return
    for entry in element.findall("SerializableDictionary"):
        key = entry.find("key")
        value = entry.find("value")
        if key is None or value is None or len(key) == 0:
            continue
        yield key[0].text, value


def _symbols(document):
    symbols = []
    for match in _SYMBOL.finditer(document or ""):
        attrs = dict(_ATTR.findall(match.group(0)))
        # Variable references are written as "$Group.Tag"; flags such as
        # DifVar="false" share the *Var suffix but are not bindings.
        bindings = {
            name: value
            for name, value in attrs.items()
            if _BINDING.match(name) and value.startswith("$")
        }
        symbols.append({
            "type": attrs.get("sym-type"),
            "hwkey": attrs.get("hwkey"),
            "bindings": bindings,
        })
    return symbols


def summarize(path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise ValueError(f"{path}: not XML ({exc})") from exc
    if root.tag != "HwExportModel":
        raise ValueError(f"{path}: root element is {root.tag!r}, not HwExportModel")

    windows_el = root.find("Windows")
    version_text = windows_el.findtext("Versions") if windows_el is not None else None

    windows = []
    for _, value in _dict_entries(windows_el.find("DicWinAndDoc") if windows_el is not None else None):
        model = value.find("WindowAndDocumentModel")
        window = model.find("Window")
        document = model.findtext("WindowDocument/Document")
        windows.append({
            "name": window.findtext("Name"),
            "width": int(window.findtext("Width")),
            "height": int(window.findtext("Height")),
            "symbols": _symbols(document),
        })

    names = {}
    for name, value in _dict_entries(windows_el.find("DicVarFunllNameAndID") if windows_el is not None else None):
        names[value.findtext("int")] = name
    types = {}
    for var_id, value in _dict_entries(windows_el.find("DicVarIDAndDataType") if windows_el is not None else None):
        types[var_id] = value.findtext("string")
    referenced = {
        var_id: {"name": name, "type": types.get(var_id)}
        for var_id, name in sorted(names.items(), key=lambda kv: int(kv[0]))
    }

    groups = []
    for group in root.findall("VariableGroups/ListVariableGroup/*"):
        groups.append({
            "name": group.findtext("VariableGroup/Name"),
            "variables": [
                {"name": v.findtext("Name"), "type": v.findtext("DataType"), "init": v.findtext("InitValue")}
                for v in group.findall("ListVariable/variable")
            ],
        })
    tasks = []
    for task in root.findall("Tasks/ListTask/*"):
        tasks.append({
            "name": task.findtext("Task/Name"),
            "type": task.findtext("Task/Type"),
            "script_chars": len(task.findtext("TaskDocument/Script") or ""),
        })

    return {
        "format_version": int(version_text) if version_text else None,
        "windows": windows,
        "variables_referenced": referenced,
        "variable_groups": groups,
        "tasks": tasks,
    }


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        summary = summarize(Path(argv[1]))
    except (ET.ParseError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
