"""Path and environment resolution for tnav-bridge.

Nothing here is hard-coded to one machine: every location is discovered at
runtime or overridden through an environment variable.

    TNAV_EXE      absolute path to the tNavigator console executable
    TNAV_WORKDIR  root directory for generated case folders
    TNAV_TMP      ASCII-safe scratch directory handed to the solver
    TNAV_MANUAL   path to the tNavigator manual (.pdf or extracted .txt)
"""

from __future__ import annotations

import os
from pathlib import Path

EXE_NAMES = (
    "tNavigator-con.exe",
    "tnavigator-con.exe",
    "tNavigator-con",
    "tnavigator-con",
)

# Where a normal Windows install puts the console binary.
SEARCH_ROOTS = (
    r"C:\Program Files\Rock Flow Dynamics",
    r"C:\Program Files\tNavigator",
    r"C:\Program Files (x86)\Rock Flow Dynamics",
    r"C:\Program Files (x86)\tNavigator",
)

_DRIVE_SKIP = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    "appdata",
    "node_modules",
    ".git",
}


def is_ascii(text: str | os.PathLike) -> bool:
    """True when a path survives a non-Unicode filesystem round trip."""
    try:
        str(text).encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def _fixed_drives() -> list[Path]:
    if os.name != "nt":
        return []
    import string

    out = []
    for letter in string.ascii_uppercase:
        root = Path(f"{letter}:\\")
        if root.exists():
            out.append(root)
    return out


def _walk_limited(root: Path, filename: str, max_depth: int = 4):
    """Breadth-first search that never descends into the usual noise."""
    frontier = [(root, 0)]
    seen = 0
    while frontier:
        current, depth = frontier.pop(0)
        try:
            entries = list(current.iterdir())
        except (OSError, PermissionError):
            continue
        for entry in entries:
            seen += 1
            if seen > 200_000:
                return
            try:
                if entry.is_file() and entry.name.lower() == filename.lower():
                    yield entry
                elif entry.is_dir() and depth < max_depth:
                    if entry.name.lower() in _DRIVE_SKIP:
                        continue
                    frontier.append((entry, depth + 1))
            except OSError:
                continue


def find_exe(explicit: str | None = None) -> Path:
    """Locate the tNavigator console executable.

    Raises FileNotFoundError with an actionable message when the binary is
    genuinely absent - the solver cannot be driven without it.
    """
    for candidate in (explicit, os.environ.get("TNAV_EXE")):
        if candidate:
            path = Path(candidate).expanduser()
            if path.is_file():
                return path
            raise FileNotFoundError(f"TNAV_EXE points at a missing file: {path}")

    for root in SEARCH_ROOTS:
        for name in EXE_NAMES:
            direct = Path(root) / name
            if direct.is_file():
                return direct
        base = Path(root)
        if base.is_dir():
            for name in EXE_NAMES:
                for hit in base.glob(f"*/{name}"):
                    return hit

    for drive in _fixed_drives():
        for name in EXE_NAMES:
            for hit in _walk_limited(drive, name, max_depth=4):
                return hit

    raise FileNotFoundError(
        "tNavigator console executable not found. Set TNAV_EXE to the full "
        "path of tNavigator-con.exe (the GUI-only build cannot run headless)."
    )


def scratch_dir() -> Path:
    """An ASCII-only, writable scratch directory for the solver.

    The solver breaks on non-ASCII %TEMP% paths (a Chinese user name is
    enough). Every candidate is probed by actually writing a file.
    """
    candidates: list[Path] = []
    if os.environ.get("TNAV_TMP"):
        candidates.append(Path(os.environ["TNAV_TMP"]))
    else:
        try:
            candidates.append(Path(find_exe().anchor) / "tnav_tmp")
        except Exception:
            pass
        candidates.append(Path(r"C:\tnav_tmp"))
        temp = os.environ.get("TEMP") or ""
        if temp and is_ascii(temp):
            candidates.append(Path(temp) / "tnav_tmp")

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except Exception:
            continue

    raise RuntimeError(
        "No ASCII-safe scratch directory available. Set TNAV_TMP to a "
        "writable path such as D:\\tnav_tmp"
    )


def default_workdir(deck_path: str | os.PathLike) -> Path:
    if os.environ.get("TNAV_WORKDIR"):
        return Path(os.environ["TNAV_WORKDIR"]).expanduser()
    deck = Path(deck_path).expanduser().resolve()
    return deck.parent.parent / "tnav_runs"


def describe() -> dict:
    """Everything a caller needs to know before trusting this bridge."""
    info: dict = {"python": os.sys.version.split()[0], "platform": os.name}
    try:
        exe = find_exe()
        info["exe"] = str(exe)
        info["exe_exists"] = True
    except FileNotFoundError as exc:
        info["exe"] = None
        info["exe_error"] = str(exc)

    try:
        scratch = scratch_dir()
        info["scratch"] = str(scratch)
        info["scratch_ascii"] = is_ascii(scratch)
    except RuntimeError as exc:
        info["scratch"] = None
        info["scratch_error"] = str(exc)

    info["manual_hint"] = os.environ.get("TNAV_MANUAL")
    return info
