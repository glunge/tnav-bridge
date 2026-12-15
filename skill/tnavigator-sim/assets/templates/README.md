# 模板说明

这里放的是**语法片段**，不是完整 deck。

完整的可运行模型请从你本地安装包自带的 tutorial 算例起步——那批 deck 属于
Rock Flow Dynamics 的版权内容，不能随本仓库分发，但你自己机器上通常已经有了
（安装包的 `tutorials` 目录，或厂商提供的教程包）。

用法：把片段的 `--` 注释去掉、按你的网格和井数改数字，粘贴进对应段。

改完一定要先 `python scripts/run_case.py MODEL.DATA --mode validate`，
几秒钟就能确认格式对不对，不必等真跑完才发现少个斜杠。
