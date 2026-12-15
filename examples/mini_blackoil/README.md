# mini_blackoil

75 个网格块的最小黑油模型：**手写、无外部依赖、无 INCLUDE**，单个文件跑得起来。

## 模型

| 项 | 值 |
|---|---|
| 网格 | 5 × 5 × 3，每格 100 m × 100 m × 10 m |
| 顶深 | 2000 / 2010 / 2020 m（逐层） |
| 孔隙度 / 渗透率 | 0.2；Kx = Ky = 100 mD，Kz = 10 mD |
| 流体 | 油 + 水（`OIL` `WATER`，无气相） |
| 初始条件 | 显式 `PRESSURE` 200 bar + `SWAT` 0.25，不用 `EQUIL` |
| 井 | `PROD` 在 (1,1)，`INJ` 在 (5,5)，均射开 3 层 |
| 生产 | 定油 200 m³/d，最小井底流压 100 bar |
| 注入 | 定注水 200 m³/d，最大井底流压 400 bar |
| 时间 | 10 × 365 天 = 10 年，11 个报告步 |

`EQUIL` 被刻意避开：它需要水体、毛管压力和相间密度差一起自洽，是新手 deck 最常见的失败点。
显式给初值少一层耦合，出错时也更容易定位。

## 预期结果

在 tNavigator `v21.1-1713`、单机许可、16 线程上实测：

| 项 | 值 |
|---|---|
| `--mode validate` | 通过，约 5–15 秒（进程停在 0% 属正常，见下） |
| `--mode run` | `PROGRESS=100`，`TNAV_STATE_CALCULATED`，求解器 2 秒，墙钟约 7 秒 |
| 孔隙体积 | 1500 千 m³ |
| 原始地质储量 | 1099.44 千 sm³（油） |
| 错误 / 警告 | 0 / 1（唯一警告是重启次数统计信息的回显） |

## 两个容易误判的地方

**验证时进度停在 0%。** `--nosim` 让求解器读完 deck、建好网格、算完储量就停下，
不再往前推进，所以它**永远不会自己退出**——旧版本这里会一直等到超时。
现在 `--mode validate` 的判据是"读到初始储量那一段"，几秒内返回，看到
`validate passed` 即为通过。

**警告不等于错误。** `{EE}` 标签里混着"没有 CUDA GPU"这类硬件提示，
计错误数时会被过滤；`.err` 文件里的 GPU 段落同理。

## 用它验证环境

```bash
export TNAV_EXE=/path/to/tNavigator-con.exe
python skill/tnavigator-sim/scripts/run_case.py examples/mini_blackoil/MINI.DATA --mode validate
python skill/tnavigator-sim/scripts/run_case.py examples/mini_blackoil/MINI.DATA --mode run --max-minutes 2
```

跑通这两个命令，说明可执行文件、许可、临时目录都正常。之后换成你自己的工区模型，
把 `--max-minutes` 放大到够用即可。

## 改它试试

| 想改的 | 关键字 | 位置 |
|---|---|---|
| 注水量 | `WCONINJE` 第 5 个参数 | SCHEDULE |
| 生产井定压 | `WCONPROD` 第 9 个参数（`4*` 之后那个数） | SCHEDULE |
| 模拟时长 | `TSTEP` | SCHEDULE 末尾 |
| 渗透率 | `PERMX` / `PERMY` | GRID |
| 相渗曲线 | `SWOF` | PROPS |

改之前先 `tnav_deck_section` 看清现状，改之后先 `tnav_validate`——
关键词拼对但数据位置错一位，是这个格式最常见的失败方式，且不会在解析阶段报错，
只会在结果里表现为一条"某限制未指定，使用默认值"的警告。
