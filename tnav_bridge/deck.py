"""A deliberately small ECLIPSE-style deck reader.

It understands exactly three things, which is enough to inspect and edit a
deck safely:

* a keyword starts a line with an alphabetic token,
* a block ends at the first line containing ``/``,
* ``--`` starts a comment, and ``INCLUDE`` pulls in another file.

Anything fancier (free-format arrays, repeating keywords, UDQ) is left to the
solver. The point of this module is to let a caller ask "what sections exists,
what keywords are in SCHEDULE, and what does WELSPECS look like" without
implementing a full simulator input parser.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

SECTIONS = {
    "RUNSPEC",
    "GRID",
    "EDIT",
    "PROPS",
    "REGIONS",
    "SOLUTION",
    "SUMMARY",
    "SCHEDULE",
    "OPTIMIZE",
    "TUNING",
}

_KEYWORD_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_+\-]*)")
_QUOTED_RE = re.compile(r"""['"]([^'"]+)['"]""")

# Keywords that toggle a mode and take no data, so they never get a closing
# slash. Without this list they swallow every block that follows them - the
# single most common way a naive deck reader goes wrong.
FLAG_KEYWORDS = {
    "METRIC",
    "FIELD",
    "LAB",
    "UNIFOUT",
    "UNIFIN",
    "OIL",
    "WATER",
    "GAS",
    "DISGAS",
    "VAPOIL",
    "BLACKOIL",
    "COMPOSITIONAL",
    "THERMAL",
    "ISOTHERMAL",
    "IMPLICIT",
    "FULLYIMPLICIT",
    "PARTIMPLICIT",
    "NEWTON",
    "NOECHO",
    "ECHO",
    "NOSIM",
    "FMTOUT",
    "MULTIPHASE",
    "GASWAT",
    "DUALPORO",
    "MISCIBLE",
    "SCALECRS",
    "NORSS",
    "PRESSURE",
    "STONE2",
    "INIT",
    "ELAPSED",
    "END",
}


@dataclass
class Block:
    keyword: str
    section: str
    file: str
    line: int
    text: str

    @property
    def closed(self) -> bool:
        """A block is complete if it ends in ``/`` or carries no data at all.

        Flag keywords (``END``, ``METRIC``, ``IMPLICIT``, ...) never take a
        terminating slash, so treating them as unterminated would bury the
        real problem in noise.
        """
        lines = [row for row in self.text.splitlines() if row.strip()]
        if self.text.rstrip().endswith("/"):
            return True
        if len(lines) == 1 and lines[0].strip().upper() == self.keyword:
            return True
        return False

    def to_dict(self) -> dict:
        return {
            "keyword": self.keyword,
            "section": self.section,
            "file": self.file,
            "line": self.line,
            "text": self.text,
            "closed": self.closed,
        }


def strip_comment(line: str) -> str:
    cut = line.find("--")
    if cut >= 0:
        line = line[:cut]
    return line.rstrip()


def _make(keyword: str, section: str, path: Path, line: int, lines: list[str]) -> Block:
    return Block(
        keyword=keyword,
        section=section,
        file=str(path),
        line=line,
        text="\n".join(lines).rstrip(),
    )


def read_blocks(
    path: str | Path,
    _depth: int = 0,
    _seen: set | None = None,
    _section: str = "",
) -> list[Block]:
    """Parse a deck into keyword blocks, expanding INCLUDE one level at a time.

    ``_section`` carries the enclosing section into an included file, which
    otherwise starts with no section and yields blocks nobody can find again.
    """
    path = Path(path).expanduser()
    if _depth > 8:
        return []
    seen = _seen if _seen is not None else set()
    key = str(path.resolve()).lower()
    if key in seen:
        return []
    seen.add(key)

    try:
        raw = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    blocks: list[Block] = []
    section = _section
    current: dict | None = None

    def close() -> None:
        nonlocal current
        if current is None:
            return
        block = _make(current["kw"], current["section"], path, current["line"], current["lines"])
        blocks.append(block)
        if block.keyword == "INCLUDE":
            blocks.extend(_expand_include(block, path, _depth, seen))
        current = None

    preproc = 0
    for number, line in enumerate(raw, 1):
        code = strip_comment(line)
        stripped = code.strip()
        lowered = stripped.lower()

        # tNavigator decks carry C-style conditionals; "#if 0" hides a block.
        if preproc:
            if lowered.startswith("#if"):
                preproc += 1
            elif lowered.startswith("#endif"):
                preproc -= 1
            continue
        if lowered.startswith("#if"):
            if re.search(r"(^|\s)0(\s|$)", stripped.split("//")[0]):
                preproc = 1
            continue
        if lowered.startswith(("#else", "#endif", "#define", "#include", "#")):
            continue

        if current is None:
            match = _KEYWORD_RE.match(code)
            if not match:
                continue
            keyword = match.group(1).upper()
            # Section headers and flag keywords take no data and no closing
            # slash. Treating them as data blocks swallows everything after.
            if keyword in SECTIONS:
                section = keyword
                blocks.append(_make(keyword, section, path, number, [stripped]))
                continue
            if keyword in FLAG_KEYWORDS:
                blocks.append(_make(keyword, section, path, number, [stripped]))
                continue
            current = {"kw": keyword, "section": section, "line": number, "lines": [stripped]}
            if "/" in code:
                close()
            continue

        current["lines"].append(stripped)
        if "/" in code:
            close()

    close()
    return blocks


def _expand_include(block: Block, path: Path, depth: int, seen: set) -> list[Block]:
    """Follow every file named by one INCLUDE block, in order."""
    body = "\n".join(block.text.splitlines()[1:])
    names = [match.group(1) for match in _QUOTED_RE.finditer(body)]
    if not names:
        token = body.strip().split("/")[0].strip()
        if token:
            names = [token]

    collected: list[Block] = []
    for name in names:
        target = (path.parent / name).resolve()
        if target.is_file():
            collected.extend(read_blocks(target, depth + 1, seen, block.section))
    return collected


def keywords(path: str | Path) -> list[dict]:
    return [block.to_dict() for block in read_blocks(path)]


def find(path: str | Path, keyword: str) -> list[dict]:
    wanted = keyword.upper()
    return [block.to_dict() for block in read_blocks(path) if block.keyword == wanted]


def section(path: str | Path, name: str) -> list[dict]:
    wanted = name.upper()
    return [block.to_dict() for block in read_blocks(path) if block.section == wanted]


def inventory(path: str | Path) -> dict:
    blocks = read_blocks(path)
    counts: dict[str, int] = {}
    for block in blocks:
        counts[block.keyword] = counts.get(block.keyword, 0) + 1
    sections: dict[str, int] = {}
    for block in blocks:
        if block.section:
            sections[block.section] = sections.get(block.section, 0) + 1
    return {
        "file": str(path),
        "block_count": len(blocks),
        "sections": sections,
        "keywords": dict(sorted(counts.items())),
        "unterminated": [b.keyword for b in blocks if not b.closed],
    }


def replace_block(path: str | Path, keyword: str, new_text: str, occurrence: int = 0) -> dict:
    """Swap one keyword block for new text, keeping a ``.bak`` of the original.

    Operates on the literal file only - blocks that came from an INCLUDE are
    refused rather than silently edited in the wrong file.
    """
    path = Path(path).expanduser()
    target = keyword.upper()
    blocks = [b for b in read_blocks(path) if b.keyword == target]
    if not blocks:
        return {"ok": False, "reason": f"{target} not found in {path.name}"}
    if len(blocks) > occurrence >= len(blocks):
        return {"ok": False, "reason": f"only {len(blocks)} occurrence(s) of {target}"}
    block = blocks[occurrence]
    if Path(block.file).resolve() != path.resolve():
        return {
            "ok": False,
            "reason": f"{target} lives in {Path(block.file).name}, not {path.name}; edit that file instead",
        }

    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    start = block.line - 1
    span = block.text.count("\n") + 1
    payload = new_text.rstrip("\n").splitlines()
    if not payload or "/" not in payload[-1]:
        payload.append("/")

    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    updated = lines[:start] + payload + lines[start + span:]
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return {"ok": True, "file": str(path), "line": block.line, "replaced": target, "backup": str(path.with_suffix(path.suffix + ".bak"))}


def append_block(path: str | Path, section: str, keyword: str, data: str) -> dict:
    """Insert a keyword block at the end of a named section."""
    path = Path(path).expanduser()
    wanted = section.upper()
    blocks = read_blocks(path)
    in_section = [b for b in blocks if b.section == wanted and Path(b.file).resolve() == path.resolve()]
    if not in_section:
        return {"ok": False, "reason": f"section {wanted} not found in {path.name}"}

    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    last = in_section[-1]
    insert_at = last.line + last.text.count("\n")
    payload = [keyword.upper()] + [f"  {row}" for row in data.rstrip("\n").splitlines()]
    if "/" not in payload[-1]:
        payload.append("/")

    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    updated = lines[:insert_at] + payload + lines[insert_at:]
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return {"ok": True, "file": str(path), "inserted_at": insert_at + 1, "keyword": keyword.upper()}
