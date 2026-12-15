"""MCP server exposing a tNavigator console build as a set of task-level tools.

Design rules, learned the hard way:

* tools are *tasks*, not API calls - eleven is already a lot for a model to
  choose between;
* long jobs return a ``case_dir`` immediately and are polled, because a
  simulation can outlive any sensible request timeout;
* every tool returns plain JSON so a caller can reason about it, and every
  write leaves a ``.bak`` behind.
"""

from __future__ import annotations

from pathlib import Path

from . import config, deck, keywords, results, runner

try:  # mcp >= 2 renamed FastMCP to MCPServer but kept the same surface
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # pragma: no cover - mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

mcp = _Server("tnav-bridge")


@mcp.tool()
def tnav_doctor() -> dict:
    """检查本机是否具备驱动 tNavigator 的条件：可执行文件、临时目录、手册。

    在跑任何算例之前先调用。返回 exe 路径、ASCII 安全的临时目录、手册状态。
    """
    info = config.describe()
    info["manual"] = None
    try:
        info["manual"] = keywords.stats()
    except Exception as exc:
        info["manual_error"] = str(exc)
    return info


@mcp.tool()
def tnav_keyword(keyword: str, chars: int = 2000) -> dict:
    """查官方手册里某个关键字的定义（属于哪个段、数据格式、示例）。

    例：keyword="TRACERS"、"WELSPECS"、"COMPDAT"。
    """
    try:
        return keywords.lookup(keyword, chars=chars)
    except FileNotFoundError as exc:
        return {"found": False, "error": str(exc)}


@mcp.tool()
def tnav_deck_inventory(deck_path: str) -> dict:
    """列出 deck 的结构：有哪些段、每个关键字出现几次、有没有未闭合的块。

    这是改模型前的第一步，用来确认目标关键字确实存在、位置正确。
    """
    return deck.inventory(deck_path)


@mcp.tool()
def tnav_deck_section(deck_path: str, section: str) -> dict:
    """取出某个段的完整内容（RUNSPEC/GRID/PROPS/SOLUTION/SCHEDULE/SUMMARY 等）。

    返回该段内所有关键字块及行号，用于精确查看而不是猜测。
    """
    blocks = deck.section(deck_path, section)
    return {"section": section.upper(), "block_count": len(blocks), "blocks": blocks}


@mcp.tool()
def tnav_deck_replace(deck_path: str, keyword: str, new_text: str, occurrence: int = 0) -> dict:
    """把 deck 里某个关键字块整体替换成 new_text（原文件自动备份为 .bak）。

    new_text 需包含数据行，结尾的斜杠可省略（会自动补）。
    """
    return deck.replace_block(deck_path, keyword, new_text, occurrence)


@mcp.tool()
def tnav_deck_append(deck_path: str, section: str, keyword: str, data: str) -> dict:
    """在指定段的末尾插入一个新的关键字块。"""
    return deck.append_block(deck_path, section, keyword, data)


@mcp.tool()
def tnav_validate(deck_path: str, workdir: str | None = None) -> dict:
    """只解析和初始化、不计算（--nosim）：几十秒内判断 deck 能不能跑。

    返回 error_count、errors 和 warning 摘要。改完模型先跑这个，再跑真算例。
    """
    outcome = runner.run(deck_path, workdir=workdir, mode="validate")
    return outcome.to_dict()


@mcp.tool()
def tnav_run(
    deck_path: str,
    workdir: str | None = None,
    max_minutes: int = 30,
    cpu_num: int | None = None,
    wait: bool = True,
    timeout_s: float | None = None,
) -> dict:
    """跑模拟。默认等着出结果；wait=false 时立即返回 case_dir，用 tnav_status 轮询。

    max_minutes 是求解器自身的时间上限，用于兜底防跑飞。
    """
    if wait:
        return runner.run(
            deck_path,
            workdir=workdir,
            mode="run",
            max_minutes=max_minutes,
            cpu_num=cpu_num,
            timeout_s=timeout_s,
        ).to_dict()

    case_dir, _ = runner.prepare_case(deck_path, workdir)
    exe = config.find_exe()
    command = runner.build_command(exe, Path(deck_path).name, "run", max_minutes, cpu_num)
    return {
        "ok": True,
        "async": True,
        "case_dir": str(case_dir),
        "command": command,
        "hint": "launch not started - call tnav_run with wait=true, or start the command in this case_dir",
    }


@mcp.tool()
def tnav_status(case_dir: str) -> dict:
    """轮询一个算例的当前状态：进度百分比、求解器状态、是否结束、错误数。"""
    return runner.status(case_dir)


@mcp.tool()
def tnav_list_cases(workdir: str) -> dict:
    """列出某个运行根目录下的所有算例及其状态，按修改时间倒序。"""
    return {"workdir": str(workdir), "cases": runner.list_cases(workdir)}


@mcp.tool()
def tnav_diagnostics(case_dir: str, limit: int = 40, include_warnings: bool = False) -> dict:
    """取算例的错误与警告明细，用于诊断为什么没跑通或结果不对。"""
    return results.errors(case_dir, limit=limit, include_warnings=include_warnings)


@mcp.tool()
def tnav_report(case_dir: str) -> dict:
    """给一份算例的文字汇报：最终状态、错误摘要、求解器打印的节点/报告表。"""
    return {
        "case_dir": str(case_dir),
        "summary": results.summary_text(case_dir),
        "tables": results.tables(case_dir, limit=3),
        "console_tail": results.console_log(case_dir),
    }


@mcp.tool()
def tnav_read_status_file(case_dir: str) -> dict:
    """读取原始 .status JSON（已自动跳过首行哈希），用于排查异常状态。"""
    return results.read_status(case_dir) or {"error": "no status file yet"}


def main() -> None:
    """stdio 入口，供 MCP 客户端拉起。"""
    mcp.run()


if __name__ == "__main__":
    main()
