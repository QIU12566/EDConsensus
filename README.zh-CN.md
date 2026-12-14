# EDConsensus · 多智能体一致性分布式经济调度

本项目独立实现谢俊等（2016）论文中的经济调度方法。10 台发电机和 19 个柔性负荷构成 29 个通信智能体，以增量成本和增量效益为一致性变量。主机组 G1 和主负荷 11 还接收全系统供需偏差。

[英文说明](README.md) · [论文数值复核](docs/replication.zh-CN.md) · [算法接口](docs/method.md)

## 先看结果

![解析对照模式下的功率失配和最大价格误差](docs/benchmark/overview.png)

[分段汇总](docs/benchmark/summary.csv) · [增益与长时试验](docs/benchmark/study.csv) · [跨语言核对记录](docs/benchmark/matlab-check.txt)

[发行版](https://github.com/QIU12566/EDConsensus/releases)中的离线完整包包含 3 种约束设定、4 个场景和 15 张图。解压后打开 **results/index.html**。从 GitHub 下载源码的读者可按下文命令生成报告。

| 场景 | 实验设置 | 输出 |
| --- | --- | --- |
| 1 基准 | 43 条无向通信边，300 步 | case1.csv 和 case1.png |
| 2 改变通信拓扑 | 移除 10 条边，800 步 | case2.csv 和 case2.png |
| 3 调整功率下限 | 发电机 2 不低于 100 MW，负荷 11 不低于 50 MW | case3.csv 和 case3.png |
| 4 负荷即插即用 | 6 s 时负荷 29 退出，12 s 时以 67.92 MW 重新并入 | case4.csv 和 case4.png |

## 最快运行方法

在项目根目录打开终端，使用 Python 3.10 及以上版本。前两条命令只需要 Python 标准库。第一条从源码构建便携程序，离线完整包已包含该程序，可从第二条开始。

```powershell
python tools/build_zipapp.py
python dist/edconsensus.pyz --case 4
python dist/edconsensus.pyz --mode all --study --out runs/first
```

也可以在虚拟环境中安装源码包，之后从任何目录调用。

```powershell
python -m pip install .
python -m edconsensus --case 2 --mode physical --steps 5000
```

下列命令安装绘图依赖，生成报告。完成后打开 `runs/second/index.html`。重复运行时请使用新的输出目录。

```powershell
python -m pip install ".[plots]"
python -m edconsensus --mode all --study --plots --out runs/second
python tools/report.py runs/second
```

## MATLAB 原生运行

在 MATLAB 中将当前文件夹切换到项目根目录，运行以下命令。无需安装 Python。

```matlab
addpath('matlab')
test_ed
T = run_ed('', 'analytical');
plot(T{4}.time_s, T{4}.p_29, 'LineWidth', 1.5)
xlabel('时间 / s')
ylabel('负荷 29 / MW')
grid on
```

`T{1}` 到 `T{4}` 分别为四个场景的完整轨迹。可将 `analytical` 换成 `reference` 或 `physical`。传入新的输出目录，如 `run_ed('runs/m1','reference')`，可生成四份 CSV。已存在的同名文件不会覆盖。

## 怎么理解结果

- **analytical** 用于核对论文数值。无默认功率上下限，场景 3 单独增加两条约束。全员在线时可复核 λ≈9.62，但有 5 台机组为负出力。
- **reference** 保留本地参考脚本的 ±2.5 倍初值边界，并纠正发用电标签及负荷退出矩阵。全员在线 λ≈11.64。
- **physical** 在同一上限下设非负下限，得到 λ≈10.24。该设定是额外对照，只考虑有功总平衡和给定边界。

论文中负荷退出后 λ≈9.66 的数值未能复现。原因分析、判据、脚本差异及局限见[复核说明](docs/replication.zh-CN.md)。请不要把允许负功率的数学结果解释为实际机组运行计划。

## 输出格式

- `summary.csv` 与 `summary.json` 记录分段集中式基准、末步残差、价格误差与持续达标的起始步。
- `study.csv` 记录增益对照和 5000 步稀疏拓扑补充试验。
- 各模式下的 `case*.csv` 包含步号、时间、总发电、总用电、失配量、29 列边际值和 29 列功率。负荷 29 离线时以 0 占位，计算一致性误差时排除该节点。
- [matlab-check.txt](docs/benchmark/matlab-check.txt) 记录此次 Python 和 MATLAB 逐元素比对结果。

本地结果是数值实验。项目没有求解 39 母线潮流、网损或线路安全约束。论文与原始脚本的署名和使用范围见 [NOTICE.md](NOTICE.md)。
