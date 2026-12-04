# v2 交付说明（验收用）

本目录是这一轮全部工作的归档：**除原始数据采集部分外，所有新增内容都在这里**。
采集器、落盘和 manifest 逻辑未改动；研究流水线读取 `data/raw/` 快照，并读取 `data/derived/` 下已构建的财务因子和 文本研判记录。

---

## 1. 目录

```text
v2/
├── cli.py                     # 命令行入口（run / backtest / experiment / grid / ladder）
├── conftest.py                # pytest 路径引导
├── research/                  # 建模、文本研判、风格与组合模块
├── tests/                     # 47 项验收测试（研究、API、文本研判、执行约束）
├── docs/
│   ├── usage.md               # 使用说明（简明版）
│   ├── walkthrough.md         # 完整示范（1000 日快照，旧版）
│   ├── walkthrough-v2.md      # 完整示范（2500 日 + 真实行业，当前版）
│   ├── final-model-validation.md # 当前快照的模型、文本研判特征与样本外回测
│   ├── summary.md             # 模型与分析总结
│   ├── model-report.md        # 模型构建思路报告（含消融对照）
│   ├── model-details.md       # 模型全细节：预处理、变量选择、调参依据
│   ├── code-map.md            # 每个模块、每个函数在干什么
│   └── workflow.md            # 设计与迭代记录（含验收口径）
└── artifacts/                 # 复跑结果 JSON（供核对，非代码）
```

---

## 2. 三步验收

在仓库根目录执行：

```powershell
# 1) 测试：约 2 分钟
python -m pytest v2/tests -q

# 2) 单次研究：空仓，五档阶梯 + 推荐组合
python v2/cli.py run --risk 5.5 --horizon 2

# 3) 组合层回测：净值为准
python v2/cli.py backtest --horizon 2 --risks 5.5,7,8.5,10 --modes rank --seeds 1 --capital 50000 --neutral-style --score-cache reports/v2-final-scores-h2.csv --out reports/v2-final-backtest-lots-50k.json --sentiment-bias 0.015
```

### 研究简报与文本研判特征

`sentiment` 命令对每只股票调用两次 DeepSeek：第一次只根据截至当日的事实材料生成研究报告；
第二次只把报告分类为 `positive / negative / neutral`，不保存 0-100 连续评分。
训练时使用两个 0/1 变量 `llm_positive`、`llm_negative`，证据不明确时两者均为 0；
最终排序再叠加文本证据偏置：有利证据 `+bias`，风险证据 `-bias`，证据不明确/缺失为 0。

```powershell
# 历史样本：每月末取成交额最高的 20 只，12 个月，约 480 次 API 调用
python v2/cli.py sentiment --history --history-months 12 --limit 20 --workers 8

# 5 万本金、固定 8 只、样本外回测（含整手可买性、费用和文本研判偏置）
python v2/cli.py backtest --horizon 2 --risks 5.5 --modes rank --seeds 1 --capital 50000 --neutral-style --score-cache reports/v2-sentiment-scores-h2.csv --out reports/v2-sentiment-rank-50k.json
```

文本研判特征按 `as_of` 严格向后生效，不用今天的新闻回填历史。历史月份缺少可追溯新闻时，
报告只依据当时可见的行情事实，因此历史文本研判覆盖率较低，不能把在线资讯效果直接外推到回测。

当前 248 份历史报告全部写有“材料不足”：历史截面没有可追溯公告与新闻，报告主要只能描述价格和波动，无法形成两类独立、与经营或事件相关的有利证据，所以“有利证据占优”为 0。这是数据充分性问题，不是分类阈值被压低；不能通过降低门槛或强行指定正样本比例制造标签。

特征集保留两套可复现口径：默认 `whitelist` 使用 10 个价量代表 + 14 个标准多因子，并在有研判记录时加入 2 个文本研判 0/1 特征；
`extended` 则使用 10 个价量代表 + 4 个经 IC/相关性筛出的基本面代表，用于同窗口消融。正式汇报结果是默认 26 特征口径。

第 2 步预期看到（`RAW-20261119-124359-05EA7E` 快照）：

当前快照 `RAW-20261110-225213-E359DC` 的关键结果：

- 2,983 只股票、1,045 个交易日、2,868,954 行，区间 2022-07-19 至 2026-11-10
- 期限 2 = 20 日标签，模型 `qg-v2/lightgbm/20d/26f`（24 个多因子 + 两个 文本研判 0/1）
- walk-forward Rank IC 0.0814，非重叠独立 IC 0.0818，有效独立样本 47
- P10/P90 突破率 13.34% / 14.28%，校准交叉率 0
- 5 万账户、8 只、整手与最低佣金、46 次月度调仓：风险 5.5 档年化 21.26%，风险 8.5 档年化 43.68%、最大回撤 -29.23%
- 43.68% 是历史样本外模拟，不是收益承诺；风险、偏差和逐年表现见 [final-model-validation.md](docs/final-model-validation.md)

`--holdings "002242:0.30,601857:0.20"` 可验证诊断与建议；`--report` 可验证 AI 简报
（无密钥时走模板回退）。

---

## 报告与文档

| 文件 | 内容 | 适合 |
| --- | --- | --- |
| [01-使用说明与模拟报告](docs/reports/01-usage-and-simulation.md) | 安装、采集、参数、一次完整模拟与逐项解读 | 验收者、第一次使用 |
| [02-构建思路与过程报告](docs/reports/02-construction-process.md) | 数据扩容、特征与模型取舍、消融、负面结果 | 老师、答辩 |
| [03-PPT 思路稿](docs/reports/03-ppt-plan.md) | 基本面变量选择与模型构建研究思路；最终版见 05 | 答辩准备与过程追溯 |
| [04-空仓投资者使用报告](docs/reports/04-investor-journey.md) | 以空仓用户视角走完整流程，含 AI 简报与真实感受 | 站在用户侧审视产品 |
| [05-PPT 最终交接包](docs/reports/05-final-ppt-handoff.md) | 19 页结构、逐页文案、讲稿与图表对应表 | 负责 PPT 的同学 |
| [06-成本收益与产品落地](docs/reports/06-cost-benefit-evaluation.md) | 实测成本、单账户产品经济性、P0–P3 上线闸门与敏感性 | 答辩与追问 |
| [07-PPT 逐页内容稿](docs/reports/07-ppt-slide-content-handoff.md) | 可直接照着排版的屏幕文案、图表、口播与问答速查 | 负责 PPT 与汇报的同学 |
| [模型全细节说明](docs/model-details.md) | 数据预处理、变量选择、超参数与调参依据、验证与已知局限 | 想复现或审查模型的人 |
| [代码地图](docs/code-map.md) | 每个模块、每个函数在干什么 | 读代码前先看这个 |

## 图表重建

汇报用的 17 张原生图表全部由 matplotlib 从 `docs/reports/ppt-data/` 的 CSV 和 `reports/` 的 JSON 生成。输出只包含坐标轴、数据标记、图例和必要注释，不含页眉、页脚、页码、卡片或固定 16:9 画布：

```powershell
python tools/build_figures.py
```

脚本会同时检查文字重叠和文字越出画布，当前 17 张图为 0 处版面问题；有错位时以非零退出码结束。交付格式统一为 PNG，尺寸由 matplotlib 根据图内容自动决定。不要直接手改 `assets/charts/png/` 下的文件，改脚本后统一重生成。

## 网页版（组合研究页）

命令行之外，v2 接入了原数据工作台的同一个服务，但**没有改动原有页面逻辑**：
新增一个独立页面与三个接口，原 `index.html` 只加了一个导航链接。

```powershell
python run_server.py --port 8789
```

打开 `http://127.0.0.1:8789/v2.html`：

| 区域 | 内容 |
| --- | --- |
| 参数 | 快照、风险档位（1–10）、期限（1–3）、本金、种子数、模拟持仓 |
| 概览 | 快照规模、模型版本、Rank IC、Top 超额、校准覆盖率、独立样本 |
| 验收 | 8 项检查（通过 / 失败 / 跳过三态） |
| 风险阶梯 | 五档 CVaR、预期收益、波动、仓位、持仓数、现金 |
| 推荐组合 | 权重与整手数（买不起的会标注） |
| 持仓诊断 | 六维卡片，红 / 黄 / 绿 |
| 加减仓建议 | 动作、变动、类型、改善 / 成本、原因 |
| 证据与产出 | 证据包 token、AI 简报、下载完整 JSON |

接口挂在原服务上：

```text
GET  /api/v2/snapshots     快照列表
POST /api/v2/jobs          创建分析任务（异步）
GET  /api/v2/jobs/<id>     查询状态与结果
```

任务串行执行；2500 日 × 997 只的默认配置约 8 分钟，240 只的小快照约 25 秒，
页面每 2.5 秒轮询一次进度。

## 3. 相对原始仓库的改动

| 类型 | 内容 |
| --- | --- |
| 新增 | `v2/` 整个目录（代码、测试、三份文档、结果 JSON） |
| 修改 | 根 `README.md`：增加 v2 入口与目录说明 |
| 修改 | `requirements.txt`：新增 `lightgbm>=4.0`（可选，缺失时自动退回 sklearn） |
| 修改 | `data_agent/server.py`：新增只读的样本外回测摘要接口 |
| 修改 | `data_agent/static/v2.*`：新增历史回测、文本研判双特征与研究结果展示 |
| 未改动 | `data_agent/` 的采集与落盘逻辑、`webapp/`、`tools/`、`data/`、其余测试与文档 |

没有修改任何采集逻辑。研究代码读取 `data/raw/<run_id>/` 快照，以及可选的 `data/derived/<run_id>/` 因子和文本研判产物。

---

## 4. 结果文件（artifacts/）

| 文件 | 内容 |
| --- | --- |
| `recalib_1000d.json` | 1000 日快照三档信号与覆盖率 |
| `calib_compare_1000d.json` | 静态 CQR vs 自适应校准对比 |
| `bt_1000d_h3.json` | 1000 日快照 20 日档组合回测 |
| `exp_new_h1.json` / `exp_new_h3.json` / `exp_new_h5.json` | 600 日快照变体对比 |
| `bt_h1_600.json` / `bt_h5_600.json` / `bt_final_h3.json` | 600 日快照组合回测 |
| `final_h3.json` / `h5_before.json` | 单次运行的完整输出（含证据包与验收项） |

JSON 是运行产物，不是代码；删除不影响任何功能。

---

## 5. 已知限制（验收时的预期）

- 股票池为当前可见的 2,983 只股票，退市股缺失，存在幸存者偏差
- 行业映射用当前映射回填历史，早期分类可能有偏差
- 文本研判只有 248 条历史记录、71 只股票，有利证据占多数样本为 0；不能把全部超额归因于文本研判
- 回测已计入整手、最低佣金、印花税和滑点，但未建模涨跌停排队、停牌和盘中冲击成本
- 43.68% 的强结果高度依赖 2023-2026 历史区间，尤其 2025 年；不能当作未来年化承诺
- 仓库自带 `.venv` 损坏时请使用可用 Python；当前机器使用 `C:\Users\25187\Desktop\因果低秩适配\venv`

---

## 6. 设计文档去哪了

原 `docs/quant-research-v2-*.md` 已整体移入本目录并改名为
`usage.md` / `summary.md` / `workflow.md`；根 README 的链接已同步更新。
