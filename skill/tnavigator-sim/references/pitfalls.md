# 踩坑清单

全部来自本机实跑，不是文档转述。每条都标了现象和修法。

## 1. `-ru` 不等于"运行"

**现象**：`tNavigator-con.exe -ru MODEL.DATA` 启动后进度永远是 0，
`SIM_STATUS` 停在 `TNAV_STATE_PAUSED`，进程带着一个 Sim 窗口不退出。

**原因**：`-ru` 被解析成 `-r -u`（restart + 其他），并不包含"运行"。
`--auto-run` 才是运行开关，默认 `off`。

**修法**：

```
tNavigator-con.exe --auto-run --auto-exit --max-calc-time=30 MODEL.DATA
```

这个坑曾经被误判成"repack 版功能残缺""许可证冲突"，浪费了很多时间。

## 2. `--auto-exit` 默认关闭

**现象**：算完了进程还赖着，批量循环卡死。

**修法**：始终加 `--auto-exit`。

## 3. 中文路径的 `%TEMP%` 会挂

**现象**：求解器报奇怪的初始化错误，或直接不出结果。

**原因**：`C:\Users\王楷逸\...\Temp` 含非 ASCII 字符。

**修法**：把 `TEMP`/`TMP` 指向 ASCII 目录（如 `D:\tnav_tmp`）。
`tnav-bridge` 会自动挑一个可写的 ASCII 目录并注入子进程环境。

## 4. `.status` 首行不是 JSON

**现象**：`ConvertFrom-Json` / `json.loads` 报"无效的 JSON 基元"，
误判成"还没开始跑"。

**原因**：文件结构是

```
<64 位十六进制哈希>
{ "simulator": { "PROGRESS": "100", ... } }
```

**修法**：从第一个 `{` 开始解析（`results.read_status` 已处理）。

## 5. `--nosim` 只解析不计算，但需要 `--auto-exit`

**现象**：单独 `--nosim` 会停在 `PAUSED` 不退出。

**修法**：`--nosim --auto-exit`。此时 `STATUS=finished`、`PROGRESS=0` 属正常，
表示"格式没问题、没计算"。

## 6. `TRACER` 块少一个收尾斜杠

**现象**：`错误：在 '0.0 ' 中预期整数` / `不能读取关键词'TRACER'`。

**原因**：`TRACER` 是多记录关键字，每条记录以 `/` 结尾，整个块还要再一个 `/` 收尾。
少了收尾斜杠，解析器会把下一个关键字（如 `SWOF`）的数据行当成 TRACER 的数据。

**修法**：

```
TRACER
 A WAT /
 B300 WAT /
/            ← 这个不能少
```

## 7. 段标题和标志关键字不带斜杠

**现象**：自己写 deck 解析器时，`RUNSPEC`/`PROPS`/`METRIC`/`OIL` 会把后面的
`TITLE`、`STONE2`、`INCLUDE` 整块吞掉，导致关键字"消失"。

**原因**：这些关键字没有数据行，也就不需要 `/` 终止。

**修法**：把它们当即时闭合的单行块处理（`tnav_bridge.deck` 已内置清单）。

## 8. deck 里有 `#if 0 ... #endif`

tNavigator 的 deck 可能带 C 风格条件编译。`#if 0` 里的内容是不生效的，
解析时要么跳过整块，要么会把禁用内容当成有效关键字（`tnav_bridge.deck` 会跳过）。

## 9. `{EE}` 标签里混着 GPU 提示

**现象**：跑得好好的算例报告"4 个错误"。

**原因**：求解器用 `{EE}` 打 CUDA 不可用的提示。

**修法**：按内容过滤 GPU/CUDA 相关行（`results.is_benign` 已处理）。

## 10. 单机许可不能并行

**现象**：第二个算例卡在许可等待，`PROGRESS` 长时间为 0。

**修法**：串行跑。残留的 tNavigator 进程会占着许可，批量前先确认没有僵尸实例。

## 11. `--ecl-rsm` 没有产出 RSM 文件

实测：退出码 0、算完了，但目录里没有 `.RSM`。曲线目前走 `.rlog` 解析，
够用但不是标准格式。待验证是否要配合 `-d` 或 SUMMARY 开关。

## 12. `.res` 二进制未解

示踪剂浓度等只存在 `*.res` 里（`.meta` 只描述结构，不含数值）。
头部结构试过 f4/f8 两种对齐，未得到干净数据。当前取不到，需 GUI 查看。

## 13. `--dump-graphs-ts` 名字有误导

它不是"导出曲线"，而是设置写曲线的时间步掩码
（`all` / `monthly` / `annually` / `first_and_2last`）。
