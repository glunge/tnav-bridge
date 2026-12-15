# tnav-bridge

[![ci](https://github.com/glunge/tnav-bridge/actions/workflows/ci.yml/badge.svg)](https://github.com/glunge/tnav-bridge/actions/workflows/ci.yml)

用中文对话驱动 **Rock Flow Dynamics tNavigator** 跑油藏数值模拟。

> 说「按 300 方/天注水，跑十年，看含水」，模型改 deck、跑求解器、读结果、出报告。

一个 MCP 服务 + 一个 Agent Skill，两层分工：**MCP 是手，Skill 是脑。**

本仓库**不含**任何 Rock Flow Dynamics 的版权内容——没有手册、没有安装包、没有官方算例。
你用自己的授权副本运行它。

---

## 它解决什么

工业软件的操作门槛通常不在"会不会点"，而在：

1. 界面是英文，关键字的语义藏在几千页手册里；
2. 一次运行几十分钟，改错一个斜杠就白等；
3. 结果散在 `.status` `.rlog` `.err` `.UNSMRY` 里，格式还各有各的坑。

这个项目把这三件事拆开处理：**知识固化进 Skill，执行固化进 MCP 工具。**

| 层 | 内容 | 解决 |
|---|---|---|
| Skill | 中英术语表、踩坑库、单位约定、工作流 | "该改哪个关键字" |
| MCP | 13 个任务级工具：查、改、验、跑、看 | "怎么安全地跑起来" |

## 已验证

在 tNavigator `v21.1-1713`（Windows，单机许可）上实跑：

| 项 | 结果 |
|---|---|
| deck 解析 | 344 个关键字块，含 7 层 INCLUDE 展开 |
| 格式验证 | `--nosim`，5–15 秒出结论，坏 deck 十秒内被拒 |
| 真算例 | 215k 网格级教程模型，49 s 算完，`PROGRESS=100` / `TNAV_STATE_CALCULATED` |
| 示例 deck | 自带的 75 格模型，求解 2 秒、墙钟 7 秒跑完 10 年，0 错误 |
| 错误识别 | 0 误报（GPU 提示已过滤） |

## 安装

```bash
git clone https://github.com/<you>/tnav-bridge.git
cd tnav-bridge
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[pdf]"
```

需要一个**控制台版**可执行文件（`tNavigator-con.exe`）。
纯 GUI 单文件版无法无人值守运行——它没有 `--auto-run` 通道。

## 配置

三个环境变量，都可以不设，程序会自己找：

| 变量 | 作用 |
|---|---|
| `TNAV_EXE` | `tNavigator-con.exe` 的完整路径 |
| `TNAV_TMP` | 求解器用的临时目录，**必须是纯 ASCII 路径** |
| `TNAV_MANUAL` | 你自己的 `tNavUserManualEnglish.pdf`（或已提取的 `.txt`） |

`TNAV_MANUAL` 不给也能跑，只是查不了关键字。手册受版权保护，
请自行获取，本项目不附带、也不分发。

## 快速开始

命令行：

```bash
# 1. 环境体检
tnav-bridge                     # 或 python -m tnav_bridge.server

# 2. 只看格式，不计算（十几秒）
python skill/tnavigator-sim/scripts/run_case.py MODEL.DATA --mode validate

# 3. 真跑
python skill/tnavigator-sim/scripts/run_case.py MODEL.DATA --max-minutes 30

# 4. 查关键字
python skill/tnavigator-sim/scripts/kw.py TRACERS
```

接进 MCP 客户端（Claude Desktop / Cursor / 其他支持 MCP 的工具）：

```json
{
  "mcpServers": {
    "tnav-bridge": {
      "command": "python",
      "args": ["-m", "tnav_bridge.server"],
      "env": {
        "TNAV_EXE": "D:\\path\\to\\tNavigator-con.exe",
        "TNAV_MANUAL": "D:\\path\\to\\tNavUserManualEnglish.pdf"
      }
    }
  }
}
```

## 示例

[`examples/`](examples/) 里有手写的最小 deck，clone 下来就能验证环境：

```bash
# 只看格式，5–15 秒
python skill/tnavigator-sim/scripts/run_case.py examples/mini_blackoil/MINI.DATA --mode validate

# 真跑十年，2 秒算完
python skill/tnavigator-sim/scripts/run_case.py examples/mini_blackoil/MINI.DATA --mode run --max-minutes 2
```

75 个网格块、一注一采十年、0 外部依赖。这两条跑通，说明可执行文件、许可、
临时目录三件事都正常，可以换自己的工区模型了。

## 把 Skill 装到本机

Skill 不是 pip 包，靠**目录位置**被发现。两步：

```bash
pip install .        # 让 skill 里的脚本能 import tnav_bridge
```

```powershell
# 复制到 Agent 的 skills 目录（路径按你所用的客户端改）
Copy-Item skill/tnavigator-sim "$HOME\.agents\skills\" -Recurse
```

之后 Agent 在 `skills/tnavigator-sim/SKILL.md` 看到工作流，就会自己按
「查手册 → 看现状 → 改 → 验证 → 真跑 → 出报告」的顺序调用 MCP 工具。
脚本兼容两种跑法：在仓库里直接跑（自动向上找包），或装好后任意目录跑（直接 import）。

## 工具

| 工具 | 作用 |
|---|---|
| `tnav_doctor` | 检查 exe、临时目录、手册是否就绪 |
| `tnav_keyword` | 查手册里关键字的定义、所属段、数据格式 |
| `tnav_deck_inventory` | 列出段、关键字、未闭合块 |
| `tnav_deck_section` | 取出某段完整内容 |
| `tnav_deck_replace` | 整体替换一个关键字块（自动 `.bak`） |
| `tnav_deck_append` | 在段末插入关键字块 |
| `tnav_validate` | 只解析不计算 |
| `tnav_run` | 真跑，支持异步 |
| `tnav_status` | 轮询进度 |
| `tnav_list_cases` | 列出一个目录下所有算例及其状态 |
| `tnav_diagnostics` | 错误与警告明细 |
| `tnav_report` | 状态摘要 + 节点报告 |
| `tnav_read_status_file` | 读任意 `.status` 原文（排障用） |

工具是**任务级**的，不是 API 镜像。十三个已经够多，再拆下去模型选不准。

## 三个必须知道的坑

完整清单见 [`skill/tnavigator-sim/references/pitfalls.md`](skill/tnavigator-sim/references/pitfalls.md)。

**`-ru` 不是"运行"。** 它被解析成 `-r -u`，任务会停在 `TNAV_STATE_PAUSED` 不动。
真正运行靠 `--auto-run`。这个坑足以让人误判成"软件功能残缺"。

**`--auto-exit` 默认关闭。** 不加，算完了进程还赖着，批量循环直接卡死。

**中文路径的 `%TEMP%` 会让求解器出错。** 用户名是中文就中招。
本项目会自动挑一个 ASCII 目录注入子进程环境。

## 不做的事

- **GUI 操作**：不点菜单、不截图、不生成三维场图。
- **`.res` 二进制解析**：示踪剂浓度等只存在 `.res` 里的量，当前取不到。
- **解密/绕过许可**：只通过厂商自带的 console 入口调用。
- **替代工程判断**：AI 生成的结果必须由工程师复核后再用于生产。

## 法务与商标

- `tNavigator` 是 Rock Flow Dynamics 的商标。本项目**非官方**，与 RFD 无隶属关系。
- 使用本项目需要你拥有合法的 tNavigator 授权副本。
- 本项目不包含、也不分发任何 RFD 的文档、安装包、算例或二进制文件。
- 手册索引在**你本机**生成并缓存，不上传、不分发。
- 批量自动化是否在你所处环境的许可范围内，由你自行确认。

## 许可

代码以 MIT 发布。见 [`LICENSE`](LICENSE) 与 [`NOTICE.md`](NOTICE.md)。
