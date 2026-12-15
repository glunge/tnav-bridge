#!/usr/bin/env python
"""从你自己的 tNavigator 手册建立关键字索引。

    python build_manual_index.py "C:\\path\\to\\tNavUserManualEnglish.pdf"

手册受版权保护，本项目不附带、也不分发它的内容。
索引只在本地缓存，用于让模型查关键字时有据可依。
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
    parser = argparse.ArgumentParser(description="build the keyword index from a local manual")
    parser.add_argument("manual", nargs="?", help="手册路径（.pdf 或 .txt），默认取 TNAV_MANUAL")
    args = parser.parse_args()

    try:
        info = keywords.stats(args.manual)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"失败: {exc}")
        return 2

    print("索引建立完成")
    print(f"  源文件 : {info['source']}")
    print(f"  页数   : {info['pages']}")
    print(f"  关键字 : {info['keywords']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
