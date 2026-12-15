"""Driving the solver: prepare a case, launch it, wait, collect the outcome.

The knowledge baked in here is the part you cannot read off the manual:

* ``-ru`` is **not** "run". It is parsed as ``-r -u`` and the job sits in
  ``TNAV_STATE_PAUSED`` forever. The real switch is ``--auto-run``.
* ``--auto-exit`` is off by default, so without it the process outlives the
  calculation and a batch loop hangs.
* the solver fails on non-ASCII ``%TEMP%``; a Chinese user name is enough.
* the launcher returns immediately (GUI subsystem), so completion has to be
  detected from ``.status``, never from the process exit code.
"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import config, results

SKIP_COPY = {
    "RESULTS",
    "E1_RESULTS",
    "tnav_runs",
    "tnav_tmp",
    "__pycache__",
    ".venv",
    ".git",
}

MODES = {"run", "validate"}


@dataclass
class Outcome:
    ok: bool
    mode: str
    case_dir: str
    deck: str
    progress: int
    sim_status: str
    status_flag: str
    elapsed: str
    wall_seconds: float
    timed_out: bool
    error_count: int
    warning_count: int
    errors: list
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def prepare_case(deck_path: str | Path, workdir: str | Path | None = None) -> tuple[Path, Path]:
    """Copy the deck's folder into a fresh case directory.

    The original model is never run in place and never modified.
    """
    deck = Path(deck_path).expanduser().resolve()
    if not deck.is_file():
        raise FileNotFoundError(f"deck not found: {deck}")

    root = Path(workdir).expanduser() if workdir else config.default_workdir(deck)
    root.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    case_dir = root / f"{deck.stem}_{stamp}"
    suffix = 0
    while case_dir.exists():
        suffix += 1
        case_dir = root / f"{deck.stem}_{stamp}_{suffix}"

    shutil.copytree(
        deck.parent,
        case_dir,
        ignore=shutil.ignore_patterns(*SKIP_COPY),
    )
    return case_dir, case_dir / deck.name


def build_command(
    exe: Path,
    deck_name: str,
    mode: str = "run",
    max_minutes: int = 30,
    cpu_num: int | None = None,
    summary_only: bool = True,
    extra: list[str] | None = None,
) -> list[str]:
    args = [str(exe)]
    if mode == "validate":
        args.append("--nosim")
    else:
        args += ["--auto-run", f"--max-calc-time={max_minutes}"]
    args.append("--auto-exit")
    if summary_only:
        args.append("--summary-only")
    if cpu_num:
        args.append(f"--cpu-num={cpu_num}")
    if extra:
        args += extra
    args.append(deck_name)
    return args


def _kill_tree(pid: int) -> None:
    if pid <= 0:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def run(
    deck_path: str | Path,
    workdir: str | Path | None = None,
    mode: str = "run",
    max_minutes: int = 30,
    timeout_s: float | None = None,
    cpu_num: int | None = None,
    summary_only: bool = True,
    extra: list[str] | None = None,
) -> Outcome:
    """Run (or validate) one deck and return a structured outcome."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {sorted(MODES)}")

    exe = config.find_exe()
    case_dir, deck = prepare_case(deck_path, workdir)
    scratch = config.scratch_dir()

    env = dict(os.environ)
    env["TEMP"] = str(scratch)
    env["TMP"] = str(scratch)

    command = build_command(exe, deck.name, mode, max_minutes, cpu_num, summary_only, extra)
    log_path = case_dir / "tnav_console.log"

    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )

    started = time.time()
    with open(log_path, "w", encoding="utf-8", errors="replace") as handle:
        proc = subprocess.Popen(
            command,
            cwd=str(case_dir),
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )

    budget = timeout_s or (max_minutes * 60 + 240 if mode == "run" else 180)
    deadline = started + budget
    status: dict | None = None
    timed_out = False
    exited_early = False
    rejected = ""

    last_scan = 0.0
    validated = False
    while True:
        status = results.read_status(case_dir) or status
        if results.is_terminal(status):
            break
        now = time.time()
        if now > deadline:
            timed_out = True
            break
        if mode == "validate" and status is not None and now - started > 5:
            if results.init_completed(case_dir):
                validated = True
                break
        # A deck the solver refuses never becomes terminal - it just sits there
        # paused. Poll the error log so a bad deck fails in seconds, not minutes.
        if now - started > 10 and now - last_scan > 3:
            last_scan = now
            diag = results.errors(case_dir, limit=3)
            if diag["error_count"] > 0 and results.progress(status) == 0:
                rejected = diag["errors"][0] if diag["errors"] else "solver reported an error"
                break
        if proc.poll() is not None and status is None and now - started > 20:
            exited_early = True
            break
        time.sleep(1.0)

    if timed_out or exited_early or rejected or validated:
        pid = 0
        if status and str(status.get("PID", "")).isdigit():
            pid = int(status["PID"])
        _kill_tree(pid or proc.pid)
        proc.terminate()

    # The solver flips SIM_STATUS a moment before it writes STATUS=finished and
    # PROGRESS=100. Reading once right after the break catches a half-written
    # file and reports a finished run as a failure, so wait for it to settle.
    settle_until = time.time() + 10
    while time.time() < settle_until:
        fresh = results.read_status(case_dir)
        if fresh:
            status = fresh
            if str(status.get("STATUS", "")).lower() in results.TERMINAL_STATUS:
                break
        time.sleep(0.5)

    status = results.read_status(case_dir) or status
    diag = results.errors(case_dir)
    wall = round(time.time() - started, 1)

    expect_calculated = mode == "run"
    ok = (not timed_out) and (
        results.is_success(status, expect_calculated) or (validated and diag["error_count"] == 0)
    )

    if validated and diag["error_count"] == 0:
        message = (
            f"validate passed in {wall}s: deck read and initialisation finished; "
            f"the solver parks at 0% under --nosim, which is expected"
        )
    elif ok:
        message = f"{mode} finished: progress={results.progress(status)}% in {wall}s"
    elif rejected:
        message = f"deck rejected by the solver: {rejected}"
    elif timed_out:
        message = (
            f"timed out after {budget:.0f}s at progress={results.progress(status)}%; "
            f"raise max_minutes for a real run"
        )
    elif exited_early:
        tail = results.console_log(case_dir, 20)
        message = "solver exited before producing a status file" + (f"\n{tail}" if tail else "")
    else:
        message = (
            f"{mode} did not complete: status={status.get('STATUS') if status else 'missing'} "
            f"sim_status={status.get('SIM_STATUS') if status else 'missing'} "
            f"errors={diag['error_count']}"
        )

    return Outcome(
        ok=ok,
        mode=mode,
        case_dir=str(case_dir),
        deck=str(deck),
        progress=results.progress(status),
        sim_status=str(status.get("SIM_STATUS", "")) if status else "",
        status_flag=str(status.get("STATUS", "")) if status else "",
        elapsed=str(status.get("ELAPSED_TIME", "")) if status else "",
        wall_seconds=wall,
        timed_out=timed_out,
        error_count=diag["error_count"],
        warning_count=diag["warning_count"],
        errors=diag["errors"][:20],
        message=message,
    )


def status(case_dir: str | Path) -> dict:
    """Cheap poll for an already prepared case."""
    case = Path(case_dir).expanduser()
    data = results.read_status(case)
    diag = results.errors(case, limit=10)
    return {
        "case_dir": str(case),
        "exists": case.is_dir(),
        "progress": results.progress(data),
        "sim_status": str(data.get("SIM_STATUS", "")) if data else "",
        "status_flag": str(data.get("STATUS", "")) if data else "",
        "elapsed": str(data.get("ELAPSED_TIME", "")) if data else "",
        "terminal": results.is_terminal(data),
        "error_count": diag["error_count"],
        "warning_count": diag["warning_count"],
        "errors": diag["errors"][:5],
    }


def list_cases(workdir: str | Path) -> list[dict]:
    root = Path(workdir).expanduser()
    if not root.is_dir():
        return []
    out = []
    for entry in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not entry.is_dir():
            continue
        data = results.read_status(entry)
        out.append(
            {
                "case_dir": str(entry),
                "name": entry.name,
                "progress": results.progress(data),
                "sim_status": str(data.get("SIM_STATUS", "")) if data else "",
                "status_flag": str(data.get("STATUS", "")) if data else "",
                "modified": dt.datetime.fromtimestamp(entry.stat().st_mtime).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
            }
        )
    return out
