#!/usr/bin/env python
"""命令行跑一个 deck，不装 MCP 时用这个。

    python run_case.py MODEL.DATA --mode validate
    python run_case.py MODEL.DATA --max-minutes 30

需要 TNAV_EXE 指向 tNavigator-con.exe。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:  # 已 pip 安装到当前解释器
    import tnav_bridge  # noqa: F401
except ImportError:  # 直接在仓库里运行：仓库根就是脚本的上三级目录
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tnav_bridge import results, runner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="run one tNavigator deck")
    parser.add_argument("deck", help="deck 路径，例如 MODEL.DATA")
    parser.add_argument("--mode", choices=sorted(runner.MODES), default="run")
    parser.add_argument("--max-minutes", type=int, default=30)
    parser.add_argument("--cpu-num", type=int, default=None)
    parser.add_argument("--workdir", default=None, help="算例输出根目录")
    parser.add_argument("--timeout", type=float, default=None, help="墙钟超时（秒）")
    parser.add_argument("--json", action="store_true", help="只输出 JSON")
    args = parser.parse_args()

    outcome = runner.run(
        args.deck,
        workdir=args.workdir,
        mode=args.mode,
        max_minutes=args.max_minutes,
        cpu_num=args.cpu_num,
        timeout_s=args.timeout,
    )

    if args.json:
        print(json.dumps(outcome.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"[{'OK' if outcome.ok else 'FAIL'}] {outcome.message}")
        print(f"算例目录: {outcome.case_dir}")
        print(f"耗时: 求解器 {outcome.elapsed} / 墙钟 {outcome.wall_seconds}s")
        print(f"错误 {outcome.error_count} 个，警告 {outcome.warning_count} 个")
        for item in outcome.errors[:5]:
            print(f"  ! {item}")
        if outcome.ok:
            print("\n--- 报告 ---")
            print(results.summary_text(outcome.case_dir))
    return 0 if outcome.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
