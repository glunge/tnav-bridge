# 示例

这些 deck 是**自己手写的最小完整模型**，不含任何 Rock Flow Dynamics 的版权材料，
clone 下来就能跑：

```bash
python skill/tnavigator-sim/scripts/run_case.py examples/mini_blackoil/MINI.DATA --mode validate
```

| 目录 | 网格 | 相 | 用途 |
|---|---|---|---|
| `mini_blackoil/` | 5×5×3 = 75 格 | 油 + 水 | 最小可跑黑油模型，一注一采十年 |

每个目录里的 `README.md` 写了该模型的验证结果和预期数字——数字对不上，
说明你的环境（版本、许可、并行设置）和作者的不一样，先查 `tnav_doctor`。

## 为什么手写而不是用官方算例

官方教程模型有 166 个，但一个都不能进仓库：它们随安装包分发，版权归 Rock Flow Dynamics。
仓库能放的只有自己写的东西，所以这里从 75 个网格块开始。

小模型的价值在于**反馈快**：2 秒算完，改一个关键字立刻能看结果。
真实工区模型在 `--mode validate` 阶段就能筛掉绝大多数格式错误，不必等算完。
