"""Read-only MCP server over stdio (JSON-RPC 2.0, one message per line).

Standard library only, so it runs without installing an MCP SDK. It never
writes to a vendor project. It creates renders under `out_dir` (default:
./outputs/renders inside the current working directory) and, only when started
with --nodered-output, new Node-RED flow files in that folder.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import traceback

from . import __doc__ as PACKAGE_DOC, __version__
from . import haiwell_access, nodered
from .backends import UnsupportedProject, list_backends, read_project
from .checks import check_project
from .render import render
from .weintek import check_trace, inspect_lamps, trainer

PROTOCOL = "2025-06-18"
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

TOOLS = [
    haiwell_access.TOOL,
    {
        "name": "weintek_trainer",
        "description": "Get offline cMT3071 six-lamp authoring inputs and EasyBuilder Pro macro. Does not start the editor or write projects.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "weintek_inspect_lamps",
        "description": "Compare six supplied left-to-right object properties with Local HMI Bit Lamps LB100 through LB105. Does not parse .cmtp files.",
        "inputSchema": {
            "type": "object", "required": ["lamps"], "additionalProperties": False,
            "properties": {"lamps": {
                "type": "array", "minItems": 6, "maxItems": 6,
                "items": {
                    "type": "object", "required": ["device", "type", "address"], "additionalProperties": False,
                    "properties": {key: {"type": "string", "minLength": 1, "maxLength": 32}
                                   for key in ("device", "type", "address")},
                },
            }},
        },
    },
    {
        "name": "weintek_check_trace",
        "description": "Check 55 supplied one-second bit masks (lamp 01 is bit zero) for five round trips, including initial and terminal dark samples. Does not connect to a simulator.",
        "inputSchema": {
            "type": "object", "required": ["samples"], "additionalProperties": False,
            "properties": {"samples": {"type": "array", "minItems": 55, "maxItems": 55,
                                       "items": {"type": "integer", "minimum": 0, "maximum": 63}}},
        },
    },
    {
        "name": "hmi_list_backends",
        "description": "List the HMI project formats this server can read, and the installed formats it refuses with the reason.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "hmi_read_project",
        "description": "Read an HMI project or screen export into a vendor-neutral model: screens, sizes, and items with role, geometry, caption, tag/address binding and colours. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to a .hwExport (Haiwell) or .nbp/.whe (Omron NB-Designer) file."}},
            "required": ["path"], "additionalProperties": False,
        },
    },
    {
        "name": "hmi_check_layout",
        "description": "Check screens for items past the edge, overlapping controls, touch targets under 40 px, unbound fields, lamps and switches, low text contrast, small fonts and duplicate names. Returns verdict pass/fail; every issue has a fix. A project without screens or with unread screen files fails. shared_bindings lists tags written by several buttons, for information. unmeasured_items and unclassified_items were not fully checked. Optionally renders each screen to a PNG/SVG wireframe. Fix issues in the vendor editor, then call again.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "screen": {"type": "string", "description": "Check one screen by name; omit for all."},
                "render": {"type": "boolean", "default": True},
                "out_dir": {"type": "string", "description": "Folder for renders. Default outputs/renders."},
            },
            "required": ["path"], "additionalProperties": False,
        },
    },
    nodered.TOOL,
]
for tool in TOOLS:
    tool["annotations"] = READ_ONLY


def _check(arguments: dict) -> dict:
    project = read_project(arguments["path"])
    screens, missing = project.screens, project.missing_screens
    wanted = arguments.get("screen")
    if wanted:
        screens, missing = [s for s in screens if s.name == wanted], []
        if not screens:
            raise UnsupportedProject(f"no screen named {wanted!r}")
    report = check_project(screens, missing=missing)
    report["backend"] = project.backend
    report["notes"] = project.notes
    if arguments.get("render", True):
        out_dir = Path(arguments.get("out_dir") or Path.cwd() / "outputs" / "renders")
        report["images"] = {
            s.name: str(render(s, out_dir, r)) for s, r in zip(screens, report["screens"])
        }
    return report


def _call(name: str, arguments: dict) -> dict:
    if name == haiwell_access.TOOL["name"]:
        return haiwell_access.assess(arguments)
    if name.startswith("weintek_"):
        if name == "weintek_trainer" and not arguments:
            return trainer()
        if name == "weintek_inspect_lamps" and arguments.keys() == {"lamps"}:
            return inspect_lamps(arguments["lamps"])
        if name == "weintek_check_trace" and arguments.keys() == {"samples"}:
            return check_trace(arguments["samples"])
        raise ValueError("Missing or unexpected Weintek arguments")
    if name == "hmi_list_backends":
        return list_backends()
    if name == "hmi_read_project":
        return read_project(arguments["path"]).to_dict()
    if name == "hmi_check_layout":
        return _check(arguments)
    if name == nodered.TOOL["name"]:
        return nodered.build(arguments)
    raise KeyError(name)


def _result(payload: dict, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
            "structuredContent": payload, "isError": is_error}


def handle(message: dict) -> dict | None:
    method = message.get("method")
    msg_id = message.get("id")
    if msg_id is None:
        return None  # notification
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                  "serverInfo": {"name": "hmi-agent", "version": __version__},
                  "instructions": PACKAGE_DOC.strip() + " Use hmi_check_layout after editing screens in the vendor editor."}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params") or {}
        name, arguments = params.get("name"), params.get("arguments", {})
        if name not in {t["name"] for t in TOOLS}:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        try:
            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be an object")
            result = _result(_call(name, arguments))
        except (UnsupportedProject, ValueError, KeyError, OSError) as exc:
            result = _result({"error": f"{type(exc).__name__}: {exc}"}, is_error=True)
    else:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def main() -> None:
    parser = argparse.ArgumentParser(prog="multi-hmi-agent", description="Read-only MCP server over stdio.", allow_abbrev=False)
    parser.add_argument("--nodered-output", type=Path, metavar="FOLDER", help="Existing folder where nodered_build_flows may create new flow files")
    folder = parser.parse_args().nodered_output
    if folder:
        if not folder.is_dir():
            parser.error(f"{folder} is not an existing folder")
        nodered.output_dir = folder.resolve()
        nodered.TOOL["annotations"] = {**READ_ONLY, "readOnlyHint": False, "idempotentHint": False}
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        except Exception:  # keep serving; report on stderr, never on stdout
            traceback.print_exc(file=sys.stderr)
            reply = None
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()
