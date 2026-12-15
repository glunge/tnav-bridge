"""Demo: validate one deck, then optionally run it.

    python tests/demo_run.py --deck "D:\\tutorials\\MODEL.DATA" --mode validate
    python tests/demo_run.py --deck "D:\\tutorials\\MODEL.DATA" --run --max-minutes 5

Requires TNAV_EXE (or a discoverable install) and, for --run, a licence.
"""

from __future__ import annotations

import argparse
import json

from tnav_bridge import config, deck, results, runner


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deck", required=True)
    parser.add_argument("--workdir", default=None)
    parser.add_argument("--max-minutes", type=int, default=10)
    parser.add_argument("--run", action="store_true", help="actually compute")
    args = parser.parse_args()

    print("== environment ==")
    print(json.dumps(config.describe(), ensure_ascii=False, indent=2))

    inv = deck.inventory(args.deck)
    print("\n== deck ==")
    print(f"blocks={inv['block_count']} sections={inv['sections']}")
    print(f"unterminated={inv['unterminated']}")

    mode = "run" if args.run else "validate"
    outcome = runner.run(
        args.deck, workdir=args.workdir, mode=mode, max_minutes=args.max_minutes
    )
    print(f"\n== {mode} ==")
    print(json.dumps(outcome.to_dict(), ensure_ascii=False, indent=2))

    if outcome.ok and args.run:
        print("\n== report ==")
        print(results.summary_text(outcome.case_dir))
    return 0 if outcome.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
