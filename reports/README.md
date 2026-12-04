# 正式结果文件索引

本目录保存可复核的运行结果，不含原始行情、日志和临时输出。图表由
`python tools/build_figures.py` 从这里的 JSON 和 `v2/docs/reports/ppt-data/` 的 CSV 统一生成。

## 主结果

- `v2-final-run.json`：最终模型、因子覆盖、校准与验收结果。
- `v2-final-scores-h2.csv`：最终 20 日模型的样本外分数缓存，供回测复跑。
- `v2-final-backtest-lots-50k.json`：5 万元、100 股整手、费用感知的主回测。
- `v2-final-backtest-risk-ladder-50k.json`：四档风险阶梯回测。
- `v2-final-backtest-modes-neutral-50k.json`：同口径 CVaR 线性规划与排序组合对比。

## 成本与敏感性

- `cost-benefit.json`：采集、训练、API、交易成本以及六档单账户产品经济性。
- `cost-sensitivity.json`：六组成本假设敏感性结果。
- `cost-sens-*.json`：各敏感性场景的完整回测明细。
- `cost-plan-cap*.json`：1 万、3 万、10 万、30 万资金规模情景回测。
- `cost-probe*.json`：API token 实测与外推记录。

## 其他记录

- `v2-final-backtest-*.json`、`v2-rank-*.json`、`v2-local-*.json` 保留为迭代对照。
- `v2-sentiment-*.json` 保存文本研判特征接入前后的对照结果。
- 日志、`reports/output/` 和早期重复分数缓存不进入仓库。

正式口径与复现命令见 `v2/docs/final-model-validation.md`、
`v2/docs/reports/05-final-ppt-handoff.md` 和
`v2/docs/reports/06-cost-benefit-evaluation.md`。
