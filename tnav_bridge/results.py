"""Reading what the solver leaves behind.

Three artefacts matter after a run:

* ``RESULTS/<stem>.status`` - JSON, but the first line is a hash that breaks
  naive parsing. That single detail has cost more debugging time than anything
  else in this project, hence :func:`read_status`.
* ``RESULTS/<stem>.rlog`` - a tagged text log. Tags seen in practice:
  ``{LL}`` log, ``{PP}`` progress, ``{EE}`` error, ``{WW}`` warning,
  ``{SS}`` screen/table output.
* ``RESULTS/<stem>.err``  - solver diagnostics, mostly warnings.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

TAG_RE = re.compile(r"^\{([A-Z]{2,3})\}(?:\{[^}]*\})?\s?(.*)$")

TERMINAL_STATUS = {"finished", "failed", "cancelled", "aborted"}
TERMINAL_SIM = {
    "TNAV_STATE_CALCULATED",
    "TNAV_STATE_ERROR",
    "TNAV_STATE_FAILED",
    "TNAV_STATE_ABORTED",
}

# The solver tags hardware notices with {EE}, the same tag it uses for real
# errors. Reporting "4 errors" when the only problem is "no CUDA device" is
# worse than useless, so these are filtered out of the error count.
BENIGN_MARKERS = (
    "gpu不可用",
    "cuda",
    "nvidia",
    "gpu available",
    "gpu is not",
)


def is_benign(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in BENIGN_MARKERS)


def results_dir(case_dir: str | Path) -> Path:
    return Path(case_dir).expanduser() / "RESULTS"


def status_path(case_dir: str | Path) -> Path | None:
    directory = results_dir(case_dir)
    if not directory.is_dir():
        return None
    files = sorted(directory.glob("*.status"))
    return files[0] if files else None


def read_status(case_dir: str | Path) -> dict | None:
    """Parse ``.status`` while tolerating the hash line and partial writes."""
    path = status_path(case_dir)
    if path is None:
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    start = text.find("{")
    if start < 0:
        return None
    try:
        payload = json.loads(text[start:])
    except json.JSONDecodeError:
        return None

    block = payload.get("simulator", payload)
    if not isinstance(block, dict):
        return None
    block["_file"] = str(path)
    return block


def progress(status: dict | None) -> int:
    if not status:
        return 0
    try:
        return int(float(status.get("PROGRESS", 0)))
    except (TypeError, ValueError):
        return 0


def is_terminal(status: dict | None) -> bool:
    if not status:
        return False
    if str(status.get("STATUS", "")).lower() in TERMINAL_STATUS:
        return True
    return str(status.get("SIM_STATUS", "")).upper() in TERMINAL_SIM


def is_success(status: dict | None, expect_calculated: bool = True) -> bool:
    if not status:
        return False
    if str(status.get("STATUS", "")).lower() != "finished":
        return False
    if str(status.get("SIM_STATUS", "")).upper() == "TNAV_STATE_ERROR":
        return False
    if expect_calculated:
        return progress(status) >= 100
    return True


# A deck the solver accepts is read, gridded and initialised before a single
# time step runs. Those initial-in-place numbers are the earliest honest proof
# that the deck is structurally sound. With ``--nosim`` the job then parks in
# ``TNAV_STATE_PAUSED`` at 0% forever - that is success, not a hang.
INIT_MARKERS = (
    "孔隙体积",
    "pore volume",
    "初始石油储量",
    "initial oil in place",
    "reservoir volumes",
    "原始地质储量",
)


def init_completed(case_dir: str | Path) -> bool:
    """True once the solver has printed the initial-in-place block."""
    directory = results_dir(case_dir)
    if not directory.is_dir():
        return False
    path = next(iter(directory.glob("*.rlog")), None)
    if path is None or not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False
    return any(marker in text for marker in INIT_MARKERS)


def read_events(case_dir: str | Path) -> list[tuple[str, str]]:
    """Return ``(tag, message)`` pairs from the rlog, in file order."""
    path = results_dir(case_dir) / next(
        (p.name for p in results_dir(case_dir).glob("*.rlog")), ""
    ) if results_dir(case_dir).is_dir() else None
    if path is None or not Path(path).is_file():
        return []

    events: list[tuple[str, str]] = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        match = TAG_RE.match(line)
        if match:
            events.append((match.group(1), match.group(2).strip()))
        elif line.strip():
            events.append(("", line.strip()))
    return events


def errors(case_dir: str | Path, limit: int = 40, include_warnings: bool = False) -> dict:
    events = read_events(case_dir)
    found = [msg for tag, msg in events if tag == "EE" and msg and not is_benign(msg)]
    warned = [msg for tag, msg in events if tag == "WW" and msg]

    err_file = next(iter(results_dir(case_dir).glob("*.err")), None) if results_dir(case_dir).is_dir() else None
    if err_file and err_file.is_file():
        for line in err_file.read_text(encoding="utf-8", errors="replace").splitlines():
            lowered = line.lower()
            if "错误" in line or "error" in lowered or "fatal" in lowered:
                found.append(line.strip())

    # keep order, drop duplicates
    unique: list[str] = []
    for item in found:
        if item not in unique:
            unique.append(item)

    payload = {
        "error_count": len(unique),
        "errors": unique[:limit],
        "warning_count": len(warned),
        "warnings": (warned[:limit] if include_warnings else warned[: min(limit, 10)]),
    }
    return payload


def tables(case_dir: str | Path, limit: int = 6) -> list[str]:
    """Screen blocks the solver printed - node report, report-step tables."""
    blocks: list[str] = []
    current: list[str] = []
    for tag, message in read_events(case_dir):
        if tag == "SS":
            current.append(message)
        elif current:
            blocks.append("\n".join(current).strip())
            current = []
    if current:
        blocks.append("\n".join(current).strip())
    return [b for b in blocks if b][:limit]


def summary_text(case_dir: str | Path, max_lines: int = 60) -> str:
    """Human-readable digest: final state, errors, and the last tables."""
    status = read_status(case_dir) or {}
    lines = [
        f"progress   : {status.get('PROGRESS', '?')}",
        f"sim_status : {status.get('SIM_STATUS', '?')}",
        f"status     : {status.get('STATUS', '?')}",
        f"elapsed    : {status.get('ELAPSED_TIME', '?')}",
    ]
    diag = errors(case_dir, limit=10)
    lines.append(f"errors     : {diag['error_count']}   warnings: {diag['warning_count']}")
    for item in diag["errors"][:5]:
        lines.append(f"  ! {item}")
    for block in tables(case_dir, limit=1):
        lines.append("")
        lines.extend(block.splitlines()[: max_lines - len(lines)])
    return "\n".join(lines)


def console_log(case_dir: str | Path, tail: int = 40) -> str:
    path = Path(case_dir).expanduser() / "tnav_console.log"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(text[-tail:])
