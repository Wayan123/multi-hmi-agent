"""Backend registry: pick the reader for a project file, or refuse with the reason."""

from __future__ import annotations

from pathlib import Path

from . import haiwell, omron_nb


class UnsupportedProject(ValueError):
    pass


READERS = [
    ("haiwell", "Haiwell SCADA .hwExport (screen export)", haiwell),
    ("omron-nb", "Omron NB-Designer .nbp / .whe", omron_nb),
]

# Installed here, examined, and not readable as text. Reported instead of guessed.
UNSUPPORTED = {
    ".dpa": "Delta DOPSoft .dpa is a binary format; no reader",
    ".dpj": "Kinco DTools .dpj is an encrypted 'KINCOEN' container; no reader",
    ".gtx": "Mitsubishi GT Designer3 .GTX is a binary format; no reader",
    ".gtxx": "Mitsubishi GT Designer3 .GTXX is a binary format; no reader",
    ".hsr": "Haiwell .hsr is the compiled runtime package; export screens as .hwExport instead",
}


def list_backends() -> dict:
    return {
        "supported": [{"backend": key, "reads": label} for key, label, _ in READERS],
        "not_supported": [{"extension": ext, "reason": why} for ext, why in UNSUPPORTED.items()],
    }


def read_project(path):
    path = Path(path)
    if not path.is_file():
        raise UnsupportedProject(f"not a file: {path}")
    suffix = path.suffix.lower()
    if suffix in UNSUPPORTED:
        raise UnsupportedProject(UNSUPPORTED[suffix])
    with path.open("rb") as stream:
        head = stream.read(512)
    for _, _, module in READERS:
        if module.detect(path, head):
            return module.read(path)
    raise UnsupportedProject(f"no reader for {path.name}; supported: "
                             + ", ".join(label for _, label, _ in READERS))
