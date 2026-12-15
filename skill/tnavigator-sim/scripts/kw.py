#!/usr/bin/env python
"""查 tNavigator 手册里某个关键字的定义。

    python kw.py TRACERS
    python kw.py WELSPECS 1200

需要 TNAV_MANUAL 指向你自己的手册（.pdf 或已提取的 .txt）。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:  # 已 pip 安装到当前解释器
    import tnav_bridge  # noqa: F401
except ImportError:  # 直接在仓库里运行：仓库根就是脚本的上三级目录
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tnav_bridge import keywords  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="tNavigator keyword lookup")
    parser.add_argument("keyword", help="关键字，例如 TRACERS")
    parser.add_argument("chars", nargs="?", type=int, default=2000, help="返回字符数")
    parser.add_argument("--manual", help="手册路径，默认取 TNAV_MANUAL")
    args = parser.parse_args()

    try:
        hit = keywords.lookup(args.keyword, chars=args.chars, manual=args.manual)
    except FileNotFoundError as exc:
        print(exc)
        return 2

    if not hit.get("found"):
        print(f"未收录：{hit['keyword']}")
        if hit.get("suggestions"):
            print("相近：" + ", ".join(hit["suggestions"]))
        return 1

    print("=" * 62)
    print(f"{hit['keyword']}   章节 {hit['section']}   手册第 {hit['page']} 页")
    print("=" * 62)
    print(hit["text"])
    if hit.get("truncated"):
        print("\n[已截断，用更大的 chars 取更多]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
