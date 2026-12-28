"""Build a read-only Node-RED signal page. Runs signals.mjs of the Node-RED example, the only flow generator."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "nodered" / "multi-plc"
PLCS = ("siemens", "omron", "mitsubishi", "delta", "codesys", "sysmac", "twincat")
output_dir: Path | None = None  # set once at launch by --nodered-output; without it nothing is written

TOOL = {
    "name": "nodered_build_flows",
    "description": "Check PLC signal lists for a read-only Node-RED signal page: which signals the protocol can read, in how many reads, and why others cannot be read. Writes a new flow file only when the server was started with --nodered-output. Never contacts a PLC and never generates a write to one.",
    "inputSchema": {
        "type": "object", "required": ["lists"], "additionalProperties": False,
        "properties": {
            "lists": {
                "type": "object", "minProperties": 1, "additionalProperties": False,
                "description": "CSV file for each PLC, such as signals.csv of a multi-plc-agent example. Columns: signal, reference or address, data_type or type; optional role, unit, description. Optional scale: factor and offset, or raw_min, raw_max, value_min and value_max; otherwise the raw PLC value is shown. Optional valid_signal: name of a BOOL signal of the same list; the value is hidden unless that signal is on. Optional alarm_low and alarm_high: limits in the shown unit. Signals with a raw range or valid_signal raise sensor alarms by default; write off in the optional column alarm for a spare input.",
                "properties": {plc: {"type": "string", "minLength": 1} for plc in PLCS},
            },
            "name": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{0,39}$", "default": "signals",
                     "description": "Name of the new file: live-flows-<name>.json. An existing file is never replaced."},
        },
    },
}


def build(arguments: dict) -> dict:
    lists, name = arguments.get("lists"), arguments.get("name", "signals")
    if set(arguments) - {"lists", "name"} or not isinstance(lists, dict) or not lists or set(lists) - set(PLCS):
        raise ValueError(f"lists needs one CSV file for each PLC. Choose from {', '.join(PLCS)}")
    if not all(isinstance(path, str) and path for path in lists.values()):
        raise ValueError("Each list must be the path of a CSV file")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", name):
        raise ValueError("name may use a-z, 0-9 and -, at most 40 characters")
    node, script = shutil.which("node"), EXAMPLE / "signals.mjs"
    if not script.is_file():
        raise ValueError("Start the server from a checkout of multi-hmi-agent; an installed package has no Node-RED example")
    if not node:
        raise ValueError("Node.js 22.9 or later is needed and was not found")
    command = [node, str(script), "--json", *(f"{plc}={Path(path).resolve()}" for plc, path in lists.items())]
    if output_dir:
        command += ["--out", str(output_dir / f"live-flows-{name}.json")]
    try:
        run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=30, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ValueError("The flow generator did not finish within 30 s") from None
    if run.returncode:
        raise ValueError(run.stderr.strip()[-2000:] or f"The flow generator stopped with code {run.returncode}")
    report = json.loads(run.stdout)
    report["next"] = (
        f"In {EXAMPLE}: run npm ci --ignore-scripts, set HMI_SIMULATOR=0, HMI_FLOWS={report['written']} and the listed settings in .env, "
        "then run npm start and open /dashboard/signals. Compare the values with the PLC software before relying on them."
        if report["written"] else "Preview only. To write the flows, start the server with --nodered-output <existing folder>."
    )
    return report
