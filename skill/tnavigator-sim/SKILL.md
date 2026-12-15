---
name: tnavigator-sim
description: 用中文驱动 Rock Flow Dynamics tNavigator 跑油藏数值模拟。当用户提到 tNavigator、油藏模拟、黑油/组分/热采模型、ECLIPSE 关键字、跑预测、改注采制度、调井、看产量或压力曲线、history matching 时使用。依赖 tnav-bridge MCP 服务提供执行能力。
---

# tNavigator 中文模拟工作流

## 定位

用户用中文描述工程意图（"这个区块按 300 方/天注水，跑十年看看含水"），
本 Skill 负责把它翻译成对 deck 的确定性修改 + 一次可复现的运行 + 一份可读的结果。

**执行靠 MCP 工具，判断靠本 Skill 的知识。** 两者缺一不可：
只有工具会瞎改关键字，只有知识则跑不动程序。

## 开工前：先 tnav_doctor

每次会话第一次操作前调用 `tnav_doctor`，确认三件事：

1. `exe` 不为 null —— 控制台版存在，否则只能人点 GUI；
2. `scratch_ascii` 为 true —— 求解器不接受中文路径的 `%TEMP%`；
3. `manual` 有值 —— 关键字能查手册，否则只能靠猜。

任一项不满足就停下来告诉用户缺什么，不要绕过。

## 标准工作流

```
1. tnav_deck_inventory    看 deck 结构，确认目标关键字在哪、属于哪个段
2. tnav_deck_section      取出要改的那一段，看清现状再动手
3. tnav_keyword           改之前先查手册：数据格式、段归属、单位
4. tnav_deck_replace/append  改，自动留 .bak
5. tnav_validate          只解析不计算，几十秒内暴露格式错误
6. tnav_run               真跑，max_minutes 兜底
7. tnav_report            出状态、错误、节点报告
```

**第 3 步不能跳。** 关键字拼对但数据行格式错，是最常见的失败方式，
而手册第 13 章对每个关键字都写明了格式和示例。

**第 5 步不能跳。** 大模型跑一次几十分钟，先用 `--nosim` 花几十秒验证格式，
比跑完发现第 3 行少个斜杠划算得多。

## 工具清单

| 工具 | 什么时候用 |
|---|---|
| `tnav_doctor` | 会话开始，检查环境 |
| `tnav_keyword` | 任何关键字改动之前 |
| `tnav_deck_inventory` | 接手一个陌生模型 |
| `tnav_deck_section` | 精确查看某段内容 |
| `tnav_deck_replace` / `tnav_deck_append` | 改模型 |
| `tnav_validate` | 改完先验证 |
| `tnav_run` | 真跑 |
| `tnav_status` | 长作业轮询 |
| `tnav_list_cases` | 一个目录下有好几个算例时 |
| `tnav_report` / `tnav_diagnostics` | 出结果、查失败原因 |

## 判成功，别判错

**`tnav_validate` 成功的样子是进度 0%。** `--nosim` 让求解器读完 deck、建好网格、
算完初始储量就停下，不再往前推，所以它不会自己跑到 100%。工具以"初始储量出现"
作为判据，几秒内返回 `validate passed`。看到 0% 不要当失败，也不要重试。

**`tnav_run` 要三个字段同时到位**：`STATUS=finished`、`SIM_STATUS=TNAV_STATE_CALCULATED`、
`PROGRESS=100`。求解器先改 `SIM_STATUS`、后补 `STATUS`，中间差几百毫秒；
工具已内置等待，但如果仍然不一致，隔几秒再 `tnav_status` 一次，别急着报失败。

**"某限制未指定，使用默认值"通常是列错位。** 例如
`井 PROD 的井底压力限制未指定，将使用默认值 1.013 巴`——这不是缺参数，
而是 `WCONPROD` 的字段位置错了一格，BHP 被写进了 `RESV` 列。
这类错误解析阶段不报，只在结果里留一条警告，所以改井控参数后要 `tnav_diagnostics` 看一眼。

## 中文意图 → deck 改动的对应关系

| 用户说 | 通常要动 |
|---|---|
| "注水 300 方/天" | SCHEDULE：`WCONINJE` 的 rate |
| "定压生产 150 bar" | SCHEDULE：`WCONPROD` 的 BHP |
| "加一口水平井" | SCHEDULE：`WELSPECS` + `COMPDAT` |
| "跑十年" | SCHEDULE：`TSTEP`/`DATES`，检查 `SUMMARY` 时间步 |
| "看含水率" | SUMMARY：`FWCT`（场）/ `WWCT`（井） |
| "调相渗曲线" | PROPS：`SWOF`/`SGOF` |
| "加示踪剂" | RUNSPEC `TRACERS` + PROPS `TRACER` + SOLUTION `TBLKF` + SCHEDULE `WTRACER` |

不确定对应哪个关键字时，先 `tnav_keyword` 查，别凭记忆写。

## 必须遵守的约束

- **不要原地改用户的模型**：`tnav_run` 会把 deck 所在目录复制到新算例目录再跑。
- **每次改都留 .bak**：工具已自动做，不要手动删。
- **同一个许可不能并行跑**：串行执行，否则后一个会卡在许可等待。
- **不做 GUI 操作**：截图、点菜单、看三维场图不在能力范围内，如实拒绝。
- **`.res` 二进制结果未解析**：示踪剂浓度这类只存在 `.res` 里的量，当前取不到。

## 参考资料

- `references/pitfalls.md` —— 踩过的坑，改之前先扫一眼
- `references/glossary_zh_en.md` —— 中英术语对照
- `references/units.md` —— 单位陷阱
- `scripts/kw.py` —— 命令行查关键字（不装 MCP 时用）
- `scripts/run_case.py` —— 命令行跑算例（不装 MCP 时用）
