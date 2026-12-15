"""Keyword lookup against the official tNavigator manual.

The manual is never redistributed with this project. Point ``TNAV_MANUAL`` at
your own copy (the PDF, or a text file you extracted) and this module builds a
local index on first use: keyword -> section number -> page.

The index lives in the user cache directory, keyed by the manual's size and
mtime, so it is rebuilt only when the source changes.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

TOC_RE = re.compile(
    r"^(\d+(?:\.\d+)*)\.\s+([A-Z][A-Z0-9_+\-]{1,24})\s+(?:\.\s*){2,}(\d+)\s*$",
    re.M,
)
PAGE_RE = re.compile(r"<<<PAGE (\d+)>>>")


def _cache_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    path = base / "tnav-bridge"
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_manual(explicit: str | Path | None = None) -> Path | None:
    for candidate in (explicit, os.environ.get("TNAV_MANUAL")):
        if candidate:
            path = Path(candidate).expanduser()
            if path.is_file():
                return path
            raise FileNotFoundError(f"manual not found: {path}")
    return None


def _text_for(manual: Path) -> Path:
    """Return a text file for the manual, extracting from PDF if needed."""
    if manual.suffix.lower() != ".pdf":
        return manual
    stamp = hashlib.sha1(f"{manual.stat().st_size}-{manual.stat().st_mtime}".encode()).hexdigest()[:12]
    out = manual.parent / f".tnav_manual_{stamp}.txt"
    if out.is_file() and out.stat().st_size > 0:
        return out

    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "reading the manual PDF needs pypdf: pip install pypdf, "
            "or set TNAV_MANUAL to an already extracted .txt"
        ) from exc

    reader = PdfReader(str(manual))
    with out.open("w", encoding="utf-8") as handle:
        for number, page in enumerate(reader.pages, 1):
            try:
                body = page.extract_text() or ""
            except Exception:
                body = ""
            handle.write(f"\n<<<PAGE {number}>>>\n{body}")
    return out


def build_index(manual: str | Path | None = None) -> dict:
    path = resolve_manual(manual)
    if path is None:
        raise FileNotFoundError(
            "no manual configured: set TNAV_MANUAL to your copy of "
            "tNavUserManualEnglish (the .pdf is fine)"
        )
    text_path = _text_for(path)
    stamp = hashlib.sha1(
        f"{text_path.stat().st_size}-{text_path.stat().st_mtime}".encode()
    ).hexdigest()[:12]
    cache = _cache_dir() / f"manual_index_{stamp}.json"

    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))

    text = text_path.read_text(encoding="utf-8", errors="replace")
    pages = {int(m.group(1)): m.start() for m in PAGE_RE.finditer(text)}

    entries: dict[str, dict] = {}
    for match in TOC_RE.finditer(text):
        section, keyword, page = match.group(1), match.group(2), int(match.group(3))
        if keyword in entries:
            continue
        entries[keyword] = {"section": section, "page": page}

    payload = {
        "source": str(text_path),
        "pages": len(pages),
        "keywords": entries,
    }
    cache.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def available(manual: str | Path | None = None) -> bool:
    try:
        return resolve_manual(manual) is not None
    except FileNotFoundError:
        return False


def _page_bounds(text: str, page: int) -> tuple[int, int] | None:
    start = text.find(f"<<<PAGE {page}>>>")
    if start < 0:
        return None
    start = text.index("\n", start) + 1
    end_marker = text.find(f"<<<PAGE {page + 1}>>>", start)
    end = end_marker if end_marker > 0 else len(text)
    return start, end


def lookup(keyword: str, chars: int = 2000, manual: str | Path | None = None) -> dict:
    """Return the manual's own description of one keyword."""
    payload = build_index(manual)
    entries = payload["keywords"]
    key = keyword.strip().upper()

    if key not in entries:
        near = [k for k in entries if key in k][:12]
        return {
            "found": False,
            "keyword": key,
            "page_count": payload["pages"],
            "suggestions": near,
            "message": f"'{key}' is not a section heading in the manual",
        }

    record = entries[key]
    text = Path(payload["source"]).read_text(encoding="utf-8", errors="replace")
    bounds = _page_bounds(text, record["page"])
    body = ""
    if bounds:
        body = text[bounds[0] : bounds[1]]
        if key not in body.upper():
            nxt = _page_bounds(text, record["page"] + 1)
            if nxt:
                body += "\n" + text[nxt[0] : nxt[1]]

    body = re.sub(r"\n{2,}", "\n", body).strip()
    return {
        "found": True,
        "keyword": key,
        "section": record["section"],
        "page": record["page"],
        "text": body[:chars],
        "truncated": len(body) > chars,
    }


def stats(manual: str | Path | None = None) -> dict:
    payload = build_index(manual)
    return {
        "source": payload["source"],
        "pages": payload["pages"],
        "keywords": len(payload["keywords"]),
    }
