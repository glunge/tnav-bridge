# 中英术语对照

给"中文提问 → 英文关键字"这一跳用。左列是用户会说的话，右列是 deck 里真正要写的。

## 模型与网格

| 中文 | 英文 / 关键字 |
|---|---|
| 网格数 | `DIMENS` |
| 活动网格 | `ACTNUM` |
| 孔隙度 | porosity / `PORO` |
| 渗透率 | permeability / `PERMX` `PERMY` `PERMZ` |
| 净毛比 | net-to-gross / `NTG` |
| 断层 | fault / `FAULTS` |
| 局部网格加密 | LGR（local grid refinement） |
| 顶面深度 | `ZCORN` |
| 坐标 | `COORD` |
| 初始化 | `EQUIL`（平衡）/ `EQUIL` + `RSVD` `PVDZ` |
| 油水界面 | OWC（oil-water contact） |
| 气油界面 | GOC |

## 流体与相渗

| 中文 | 英文 / 关键字 |
|---|---|
| 黑油模型 | black oil |
| 组分模型 | compositional |
| 热采 | thermal |
| 相渗曲线 | relative permeability / `SWOF` `SGOF` `SOF3` |
| 毛管压力 | capillary pressure / `SWOF` 第 4 列 |
| 束缚水饱和度 | `SWL` / connate water |
| 残余油饱和度 | `SOR` / residual oil |
| 泡点压力 | bubble point pressure / `PBUB` |
| 溶解气油比 | `RS` / solution gas-oil ratio |
| 原油体积系数 | `BO` / formation volume factor |
| 粘度 | viscosity / `MU` |
| 压缩系数 | compressibility / `CW` `CO` |

## 井与生产

| 中文 | 英文 / 关键字 |
|---|---|
| 井 | well |
| 井位 / 井名 | `WELSPECS` |
| 完井段 / 射孔 | `COMPDAT` |
| 生产井定产 | `WCONPROD`（`ORAT` 油、`WRAT` 水、`LRAT` 液、`BHP` 定压） |
| 注入井 | `WCONINJE`（`RATE` + `WATER`/`GAS`） |
| 注采比 | injection/production ratio |
| 井底流压 | BHP（bottom-hole pressure） |
| 井口压力 | THP（tubing head pressure） |
| 含水率 | water cut / `WWCT`（井）、`FWCT`（场） |
| 日产油 | `WOPR` / 场 `FOPR` |
| 累产 | cumulative / `FOPT` `FWPT` `FGPT` |
| 采出程度 | recovery factor |
| 关井 | `WCONPROD` 设 `SHUT` / `WELOPEN` |
| 多段井 | multisegment well / `WELSEGS` `COMPSEGS` |
| 压裂 | hydraulic fracture / `WFRAC` 类关键字 |
| 示踪剂 | tracer / `TRACERS` `TRACER` `WTRACER` |

## 时间与输出

| 中文 | 英文 / 关键字 |
|---|---|
| 时间步 | timestep / `TSTEP` |
| 报告步 | report step / `RPTRST` |
| 日期 | `DATES` |
| 输出曲线项 | `SUMMARY` |
| 重启 | restart / `RESTART` |
| 历史拟合 | history matching / AHM |

## 求解控制

| 中文 | 英文 / 关键字 |
|---|---|
| 牛顿迭代 | Newton iteration / `NEWTON` |
| 时间步截断 | timestep cutback |
| 收敛 | convergence |
| 物质平衡误差 | mass balance error |
| 线性求解器 | linear solver |
