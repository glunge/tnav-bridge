"""Deck parser tests. Self-contained: no vendor files, no solver needed."""

from __future__ import annotations

import tempfile
from pathlib import Path

from tnav_bridge import deck

SAMPLE = """-- sample deck
RUNSPEC

TITLE
 demo case
/

METRIC

DIMENS
 5 5 3 /

#if 0
HIDDENKW
 1 2 3 /
#endif

GRID

INCLUDE
 'inc/grid.inc' /

PROPS

STONE2

INCLUDE
 'inc/pvt.inc' /

SCHEDULE

WELSPECS
 'P1' 'G1' 2 2 1* 'OIL' /
/

TRACER
 A WAT /
/

END
"""

GRID_INC = """-- grid include
PORO
 75*0.2 /
PERMX
 75*100 /
"""

PVT_INC = """-- pvt include
PVTW
 1 1 1e-5 0.5 0 /
/
"""


def _make_case() -> Path:
    root = Path(tempfile.mkdtemp(prefix="tnav_deck_"))
    (root / "inc").mkdir()
    (root / "MODEL.DATA").write_text(SAMPLE, encoding="utf-8")
    (root / "inc" / "grid.inc").write_text(GRID_INC, encoding="utf-8")
    (root / "inc" / "pvt.inc").write_text(PVT_INC, encoding="utf-8")
    return root / "MODEL.DATA"


def test_flag_keywords_do_not_swallow() -> None:
    path = _make_case()
    names = [item["keyword"] for item in deck.keywords(path)]
    # METRIC is a flag: DIMENS must survive as its own block
    assert "METRIC" in names and "DIMENS" in names
    # section headers must not eat the following keyword
    assert "TITLE" in names and "STONE2" in names


def test_preprocessor_block_skipped() -> None:
    path = _make_case()
    names = [item["keyword"] for item in deck.keywords(path)]
    assert "HIDDENKW" not in names


def test_include_inherits_section() -> None:
    path = _make_case()
    inv = deck.inventory(path)
    grid = {b["keyword"] for b in deck.section(path, "GRID")}
    props = {b["keyword"] for b in deck.section(path, "PROPS")}
    assert {"PORO", "PERMX"} <= grid, grid
    assert "PVTW" in props, props
    assert inv["unterminated"] == [], inv["unterminated"]


def test_tracer_block_closed_by_trailing_slash() -> None:
    path = _make_case()
    block = deck.find(path, "TRACER")[0]
    assert block["closed"] is True
    assert block["text"].rstrip().endswith("/")


def test_replace_block_creates_backup() -> None:
    path = _make_case()
    result = deck.replace_block(path, "WELSPECS", "WELSPECS\n 'P9' 'G1' 3 3 1* 'OIL' /\n/")
    assert result["ok"], result
    assert Path(result["backup"]).is_file()
    text = path.read_text(encoding="utf-8")
    assert "P9" in text and "P1" not in text
    # the block after it must be untouched
    assert "TRACER" in text


def test_replace_refuses_include_target() -> None:
    path = _make_case()
    result = deck.replace_block(path, "PORO", "PORO\n 75*0.3 /")
    assert result["ok"] is False
    assert "grid.inc" in result["reason"]


def main() -> int:
    failures = 0
    for name, func in sorted(globals().items()):
        if not name.startswith("test_") or not callable(func):
            continue
        try:
            func()
            print(f"PASS {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    print(("全部通过" if not failures else f"{failures} 个失败"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
