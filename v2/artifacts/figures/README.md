# 技术图表（v2/artifacts/figures/）

由 `v2/make_figures.py` 调用 matplotlib 生成，数据来自真实运行结果。这里只输出普通图表，不包含页眉、页脚、页码、卡片或固定画布。

| 文件 | 内容 | 数据来源 |
| --- | --- | --- |
| `01_独立样本曲线.png` | 快照长度与非重叠标签窗口数 | 面板与 20 日标签口径 |
| `02_基本面因子IC.png` | 基本面候选因子的 20 日 Rank IC，绿色为最终入模 | 因子面板与 `extended_run.json` |
| `03_消融对比.png` | 价量特征与加入基本面特征后的四项指标 | `fund_compare.json` |
| `04_五档阶梯.png` | 风险档位的 CVaR 与现金比例 | `key_numbers.json` |
| `05_十年回测.png` | 保守档与平衡档的十年净值 | `samples/long_bt_rank_small.json` |
| `06_三线预测.png` | 个股未来 20 日 P10、P50、P90 区间 | `extended_run.json` |

`key_numbers.json` 是同一批指标的机器可读汇总。

重新生成：

```powershell
C:\Users\25187\Desktop\agent\.venv\Scripts\python.exe v2\make_figures.py
```

依赖：`v2/artifacts/fund_compare.json`、`extended_run.json`、`samples/long_bt_rank_small.json`，以及对应快照的因子产物。
