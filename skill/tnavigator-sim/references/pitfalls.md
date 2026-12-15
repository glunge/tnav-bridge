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

## 5. `--nosim` 不保证自己收尾，别拿进度判成败

**现象**：同样的 `--nosim --auto-exit`，有的模型以 `STATUS=finished`、`PROGRESS=0`
正常退出；自写的小 deck 却一直停在 `TNAV_STATE_PAUSED`，把超时时间等满。

**原因**：`--nosim` 只跳过时间步推进。读完 deck、建网格、算初始储量之后是否自动收尾，
取决于模型的初始化路径，不是稳定行为——所以不能靠"进程退出"或"进度到 100"判通过。

**修法**：以**初始储量数字出现**为通过判据（`results.init_completed` 找
"孔隙体积 / 原始地质储量 / initial oil in place"）。看到这些数就是解析通过，
随即杀掉进程。`tnav-bridge` 的 `validate` 已按此实现，几秒返回 `validate passed`。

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

## 14. `.status` 的终态是分两次写的

**现象**：算完了，但一瞬间读到的状态是 `SIM_STATUS=TNAV_STATE_CALCULATED` 配
`STATUS=started`，被判定成"没跑完"。

**原因**：求解器先翻 `SIM_STATUS`，隔几百毫秒再补 `STATUS=finished` 和 `PROGRESS=100`。
在这段窗口里读文件，看到的是一个自相矛盾的状态。

**修法**：读到终态后再轮询最多十秒等它稳定（`runner.run` 已实现），
拿到 `STATUS` 才算数。反过来，也别只信 `PROGRESS`——它是最后才更新的那个。

## 15. 井控关键字列错一位，解析不报错

**现象**：跑得通、进度 100%，但 `.err` 里有一行
`井 PROD 的井底压力限制未指定。将使用默认值 1.013 巴。`

**原因**：`WCONPROD` 的字段是
`井名 状态 控制方式 ORAT WRAT GRAT LRAT RESV BHP THP`。
写 `ORAT 200 3* 100` 时，`100` 落进了 `RESV` 列，BHP 变成默认值。
正确写法是 `ORAT 200 4* 100`——`RESV` 也要占一个默认位。

**修法**：改完井控参数一定看 `tnav_diagnostics`。这类错位不会在解析阶段暴露，
只会安静地改掉物理含义，比报错危险得多。

## 16. `TOPS` 要逐格给

**现象**：`文件 'MINI.DATA' 行 43: 数组中元素数量不正确（收到 25，预期 75）`。

**原因**：`DIMENS 5 5 3` 有 75 个网格块。`DZ` 逐格给了 75 个值没问题，
但 `TOPS` 容易按"25 列"给，tNavigator 期望逐格 75 个（每层的顶面深度）。

**修法**：`25*2000 25*2010 25*2020 /`——三层各 25 个。
