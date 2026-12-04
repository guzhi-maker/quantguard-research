# PPT 配图（v2/artifacts/figures/）

由 `v2/make_figures.py` 生成，数据全部来自真实运行结果。

| 文件 | 用在 | 内容 | 数据来源 |
| --- | --- | --- | --- |
| `01_独立样本曲线.png` | P5 | 独立样本数随快照交易日数增长（250→2500 天） | 面板 + `validation.effective_sample` |
| `02_基本面因子IC.png` | P7 / P9 | 13 个基本面候选的 20 日 Rank IC，绿色为最终入模 | 因子面板 + 中性化后 IC |
| `03_消融对比.png` | P22 | 价量 10 特征 vs 价量+基本面 14 特征（同一窗口 2024-07~2026-10） | `fund_compare.json` |
| `04_五档阶梯.png` | P16 / P18 | 五档的 CVaR 与现金比例、持仓数 | `sim15.json` 的 ladder |
| `05_十年回测.png` | P22 | 10 年回测净值（保守/平衡）与等权基准 | `long_bt_rank_small.json` |
| `06_三线预测.png` | P10 | 18 只股票的未来 20 日 P10–P90 区间 | `extended_run.json` 证据包 |

`key_numbers.json` 是同一批数字的机器可读版本（消融、IC、阶梯、回测、覆盖、入选特征）。

重新生成：

```powershell
python v2\make_figures.py
```

依赖：`v2/artifacts/fund_compare.json`、`extended_run.json`、`long_bt_rank_small.json`，以及
`data/derived/RAW-20261121-182536-31BABE/factors/` 下的因子面板。
