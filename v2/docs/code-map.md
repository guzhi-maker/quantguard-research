# 代码地图：每个模块、每个函数在干什么

> 目录：`v2/research/`，共 17 个模块、145 个函数。
> 阅读顺序建议：先看「调用链」，再按模块查表。

---

## 一、一次分析的调用链

```
v2/cli.py run
  └─ pipeline.run_research()            ← 总编排
       ├─ pipeline.build_inputs()
       │    ├─ panel.load_snapshot()         读快照 → 宽表面板
       │    ├─ pipeline.apply_industry_map() 覆盖真实行业
       │    ├─ features.build_features()     18 个候选特征
       │    ├─ features.cluster_dedupe()     聚类去冗余
       │    ├─ labels.build_label_panel()    未来收益 − 行业中位数
       │    └─ labels.to_long()              拼成长表（date, symbol, 特征, label）
       ├─ validation.walk_forward_folds()    滚动 3 折
       ├─ primary.fit_quantiles()            每折训练 P10/P50/P90
       ├─ primary.adaptive_offsets()         区间校准
       ├─ preferences.ladder()               五档偏好
       ├─ portfolio.build_portfolio() × 5    五档组合
       │    └─ select_rank_portfolio()       排序 + 逆波动 + 波动目标
       ├─ diagnosis.diagnose()               六维诊断（有持仓时）
       ├─ advice.build_advice()              加减仓建议（有持仓时）
       ├─ evidence.build_evidence_pack()     组装证据包
       └─ report.generate()                  AI 简报（可选）
```

---

## 二、模块总览

| 模块 | 一句话职责 | 行数 |
| --- | --- | --- |
| `preferences.py` | 把风险档位、期限、持仓数解析成组合参数 | 252 |
| `panel.py` | 读原始 CSV，建宽表面板与可交易掩码 | 254 |
| `features.py` | 候选特征、中性化、去冗余、IC 检验 | 495 |
| `factor_source.py` | 读 `factors.duckdb`，提供 24 因子面板宽表 | 120 |
| `sentiment.py` | 文本研判记录与两个 0/1 特征 | 576 |
| `style.py` | 风格暴露统计与中性化 | 169 |
| `labels.py` | 生成超额收益标签，守住防泄漏纪律 | 151 |
| `primary.py` | 分位数主模型 + 区间校准 + 模型评估 | 392 |
| `meta.py` | 元模型（判断可信度，默认关闭） | 150 |
| `portfolio.py` | 组合构建：排序组合、CVaR、整手取整 | 748 |
| `diagnosis.py` | 六维持仓诊断 | 226 |
| `advice.py` | 加减仓建议、预算、交易包自洽 | 273 |
| `evidence.py` | 证据包组装（AI 的唯一输入） | 237 |
| `report.py` | AI 简报：提示词、校验、模板回退 | 252 |
| `validation.py` | 时间折、DSR、PBO、净值指标 | 163 |
| `scoring.py` | 滚动重训打分面板（回测用） | 106 |
| `backtest.py` | 组合层事后回测 | 327 |
| `experiments.py` | 多变体横向对比 | 216 |
| `pipeline.py` | 端到端编排 | 852 |
| `__init__.py` | 包入口，导出公共函数 | 25 |

---

## 三、逐模块函数表

### `preferences.py` — 偏好解析

| 函数 | 作用 |
| --- | --- |
| `resolve(risk, horizon, positions)` | 把风险档位/期限解析成完整参数，可覆盖持仓数 |
| `ladder(horizon, positions)` | 生成五档偏好，供一次解出整套阶梯 |
| `suggest_tier(max_monthly_loss)` | 用"最差月亏多少"反推推荐档位 |
| `describe(preference)` | 把偏好翻译成一句人话 |
| `cost_profile(preference)` | 期限档对应的成本假设 |
| `horizon_options()` | 三档期限定义（5/20/60 日） |
| `risk_tier_table()` | 五档风险定义（CVaR/波动/上限/持仓） |
| `iter_grid(horizons, risk_levels)` | 网格遍历，供批量实验 |
| `_interpolate_risk(level)` | 1–10 连续档位在五档之间插值 |
| `_clamp(value, low, high)` | 截断到区间内 |

### `panel.py` — 面板构建

| 函数 | 作用 |
| --- | --- |
| `load_snapshot(run_id)` | 读一个快照，返回宽表面板（close/amount/volume/…） |
| `list_runs()` / `latest_run()` | 列出全部快照 / 取最新一份 |
| `tradability(panels)` | 可买入掩码：停牌、涨跌停、历史不足、成交额不足 |
| `sellable(panels)` | 可卖出掩码：跌停与停牌不能卖 |
| `reject_rate(tradable, candidates)` | 因不可成交而放弃的比例 |
| `industry_proxy(panels)` | 有真实行业用行业，缺失时退化为板块代理 |
| `board_group(symbol)` | 按代码前缀判断板块 |
| `limit_pct(symbol, name)` | 该股票涨跌停幅度（ST 5%，其余按板块） |
| `panel_summary(panels)` | 面板规模摘要（股票数、日期数、起止日） |
| `equal_weight_return(panels)` | 等权日收益序列 |
| `manifest_for(run_id)` | 读快照对应的 manifest |
| `_read_csv_safe(path)` | 读 CSV 并统一 dtype |
| `_limit_by_row(panels)` | 每行的涨跌停幅度矩阵 |

### `features.py` — 特征工程

| 函数 | 作用 |
| --- | --- |
| `build_features(...)` | 构建 18 个候选特征（动量/波动/流动性/微观结构/行业相对） |
| `eligible_features(days, dates)` | 按标签期限与快照长度裁剪可用特征 |
| `neutralize(matrix, industry, size)` | 对行业与 ln(成交额) 逐截面回归，取残差 z 分 |
| `cross_sectional_zscore(row)` | 单行截面：先缩尾再标准化 |
| `drop_constant(features, names)` | 剔除全 NaN、覆盖率低、无区分度的特征 |
| `cluster_dedupe(features, close)` | 按 IC 相关性聚类，每簇留最强代表 |
| `ic_series(factor, forward)` | 逐日 Rank IC |
| `factor_ic_summary(features, close)` | 每个因子的 IC 均值/标准差/ICIR |
| `ic_decay(features, close)` | IC 衰减曲线与半衰期 |
| `size_proxy(amount)` | 规模代理：20 日均成交额 |
| `_rolling_std(frame, window)` | 滚动标准差 |

### `factor_source.py` — 因子面板读取

| 函数 | 作用 |
| --- | --- |
| `load_wide(run_id, symbols, dates)` | 读 `factors.duckdb`，返回 {因子: 宽表} + 覆盖率统计；文件缺失时返回空 |
| `available(run_id)` | 判断因子面板是否已构建 |
| `STYLE_FACTORS` | 只用于风格中性化、不进模型的两个字段（beta_20d、ln_cap） |

### `sentiment.py` / `style.py`

| 函数 | 作用 |
| --- | --- |
| `coverage_stats(run_id, ...)` | 文本研判记录数与覆盖率统计 |
| `indicator_matrices(...)` | 按 as_of 生成 有利/不利 两个 0/1 宽表 |
| `build_facts(...)` / `collect_batch(...)` | 组装事实材料、批量调用模型生成研判 |
| `style.exposure(...)` | 组合的风格暴露（beta、规模） |
| `style.neutralize(...)` | 按风格因子中性化 |

### `labels.py` — 标签与防泄漏

| 函数 | 作用 |
| --- | --- |
| `build_label_panel(close, industry, horizon)` | 返回（超额收益矩阵, 每行标签结束日） |
| `excess_returns(...)` | 未来收益减去基准（行业中位数或全市场） |
| `industry_median(frame, industry)` | 逐日行业中位数；成员太少退回全市场 |
| `market_median(frame)` | 全市场截面中位数 |
| `forward_returns(close, horizon)` | 未来 N 日收益 |
| `label_end_dates(dates, horizon)` | 每个信号日对应的标签结束日 |
| `training_mask(dates, signal_date)` | 哪些日期可以做训练样本（标签结束日 ≤ 信号日 − embargo） |
| `transform_labels(labels, mode)` | 标签缩尾或分位化 |
| `to_long(...)` | 拼成训练长表（date, symbol, 特征, label, label_end_date） |

### `primary.py` — 主模型与校准

| 函数 | 作用 |
| --- | --- |
| `fit_quantiles(train, features, seeds)` | 每个分位点训一个模型，多种子取平均 |
| `predict_quantiles(model, rows)` | 输出 P10/P50/P90，并强制顺序 |
| `conformal_offsets(predictions)` | 分裂保形校准：用残差修正边界 |
| `apply_offsets(predictions, offsets)` | 把偏移应用到新预测 |
| `cqr_offsets(predictions)` | CQR：用区间宽度归一化残差修正上下界 |
| `apply_cqr(predictions, offsets)` | 按 CQR 偏移缩放区间，不动中位数 |
| `adaptive_offsets(predictions)` | 自适应保形：逐日在线更新偏移 |
| `causal_coverage(predictions)` | 逐日因果覆盖率评估 |
| `coverage_report(predictions, actual)` | 覆盖率与区间宽度统计 |
| `rank_ic(predictions, actual)` | 逐日 Rank IC 汇总 |
| `nonoverlap_ic(predictions, horizon)` | 非重叠采样后的独立 IC |
| `top_bucket(predictions, actual)` | Top 分组超额与命中率 |
| `top_series(predictions)` | Top 组超额日序列（供 PBO 用） |
| `_fit_one(train, features, quantile, seed)` | 训单个分位模型（LightGBM，失败回退 sklearn） |

### `portfolio.py` — 组合构建

| 函数 | 作用 |
| --- | --- |
| `build_portfolio(expected, scenarios, preference, mode)` | 按模式分发：`rank` / `optimize` / `index` |
| `select_rank_portfolio(...)` | 排序选股 + 逆波动加权 + 波动目标缩放 |
| `select_index_portfolio(...)` | 信号不足时的等权分散方案 |
| `optimize_cvar(...)` | 单档 CVaR 约束线性规划（研究用） |
| `round_to_lots(weights, prices, capital)` | 目标权重 → 整手股数，买不起的不建仓 |
| `build_ladder(expected, scenarios, preferences)` | 五档各解一次 |
| `ladder_table(portfolios)` | 五档摘要表 |
| `enforce_monotonic_cvar(portfolios)` | 保证 CVaR 随档位严格上升 |
| `monotonic_cvar(portfolios)` | 检查是否单调 |
| `monthly_scenarios(returns)` | 日收益 → 20 日复合情景库 |
| `cvar(returns)` | 历史模拟法 CVaR |
| `excess_scenarios(scenarios, baseline)` | 情景转成相对基准的超额 |
| `risk_aversion(preference)` | 档位 → 风险厌恶系数 |
| `industry_exposure(weights, industries)` | 行业暴露汇总 |
| `_apply_risk_target(...)` | 按波动目标缩放仓位 |
| `_limit_turnover(...)` | 与上期持仓混合，限制换手 |
| `_finalize(...)` | 组装 Portfolio 并算成本、CVaR |
| `_fallback_portfolio(...)` | LP 不可行时的退路 |
| `_empty_portfolio(preference)` | 空组合 |
| `_preference_of(portfolio)` | 从组合标签反推最小 Preference |
| `_round(value)` | 安全四舍五入 |

### `diagnosis.py` / `advice.py` — 诊断与建议

| 函数 | 作用 |
| --- | --- |
| `diagnose(holdings, preference, ...)` | 六维体检：偏好一致性、合规、可持有性、集中度、机会成本、交易行为 |
| `diagnosis_summary(report)` | 一句话总结诊断结果 |
| `build_advice(holdings, target, ...)` | 生成建议：安全类全量 + 优化型按预算裁剪 |
| `advice_table(result)` | 建议列表转 DataFrame |
| `_item(key, label, status, ...)` | 组装单个诊断项 |
| `_industry_exposure(weights, industries)` | 按行业汇总权重 |
| `_band(preference)` | 建议带宽（±pp） |
| `_label(delta, band, current, target)` | 判定"买入/卖出/维持/清仓" |
| `_post_check(actions, ...)` | 执行建议后的约束自检 |

### `validation.py` / `scoring.py` / `backtest.py` — 验证与回测

| 函数 | 作用 |
| --- | --- |
| `walk_forward_folds(dates)` | 滚动时间折（前段训练、后段分块验证） |
| `train_cutoff(dates, fold_start)` | 训练集最后可用日期（含 embargo） |
| `effective_sample(dates, horizon)` | 不重叠标签的有效样本数 |
| `deflated_sharpe(...)` | DSR：按真实尝试次数惩罚夏普 |
| `pbo(performance)` | 回测过拟合概率（CSCV 近似） |
| `summarize_returns(returns)` | 年化/波动/夏普/回撤等净值指标 |
| `monotonic(values)` | 判断序列是否单调 |
| `rolling_scores(dataset, ...)` | 定期重训并只对训练截止日之后出预测 |
| `score_coverage(panel)` | 打分面板的日期/行数统计 |
| `run_ladder_backtest(...)` | 多档风险 × 多组合模式的回测对比 |
| `run_portfolio_backtest(...)` | 单组合回测（含换手缓冲、成本、漂移） |
| `buy_and_hold_benchmark(close)` | 等权买入持有基准 |
| `_rebalance_dates(...)` | 按 W/ME/QE 取调仓日 |
| `_expected_from_scores(...)` | P50 → 月化预期收益（收缩 + 截断） |
| `_apply_buffer(...)` | 换手缓冲：好才买，差很多才卖 |
| `_drift_weights(...)` | 持有期内按价格漂移 |
| `_scenarios(...)` | 只用调仓日之前的历史做情景 |
| `_metrics(nav, benchmark, records)` | 净值 → 指标字典 |

### `evidence.py` / `report.py` — 证据包与 AI 简报

| 函数 | 作用 |
| --- | --- |
| `build_evidence_pack(...)` | 组装六块证据包（meta/user/portfolio/stocks/diagnosis/advice/limits） |
| `_stock_block(...)` | 持仓在前、候选前五，控制证据包规模 |
| `estimate_tokens(pack)` | 粗估 token 数 |
| `assert_size(pack, limit)` | 超过上限直接报错 |
| `pack_digest(pack)` | 证据包哈希（缓存键） |
| `data_hash(payload)` | 数据指纹（SHA256 前 8 位） |
| `build_messages(pack, report_type)` | 拼系统提示 + 证据包 |
| `generate(pack, client)` | 优先 AI，校验不过重试一次，仍不过回退模板 |
| `fallback_report(pack, reason)` | 无 AI 时的规则模板报告 |
| `validate_report(text, pack)` | 校验段落、免责、禁用词、数字来源、语义 |
| `_numbers(text)` / `_allowed_values(pack)` | 提取数字 / 证据包允许的数字集合 |
| `clear_cache()` | 清空报告缓存 |

### `meta.py` / `experiments.py` / `pipeline.py`

| 函数 | 作用 |
| --- | --- |
| `build_meta_dataset(...)` | 样本外预测 + 真实结果 → 元模型数据集 |
| `fit_meta(frame)` | 时间切分训练 + 概率校准 |
| `meta_probability(model, rows)` | 输出可信度概率 |
| `multiplier(probability, preference)` | 概率 → 仓位乘数 |
| `apply_multiplier(...)` | 乘数作用到预期收益 |
| `evaluate_meta(probability, actual_up)` | AUC / 精确率 / 覆盖 |
| `run_variants(...)` | 逐个跑变体，返回对比表 |
| `format_table(result)` | 对比表格式化 |
| `preference_snapshot(risk, horizon)` | 偏好参数快照 |
| `_select(table)` | 按预注册规则选首选变体 |
| `_dsr(table)` | 用独立 IC 折算夏普做 DSR |
| `_performance_matrix(results)` | 各变体收益矩阵（供 PBO） |
| `make_variant(**overrides)` | 合并默认变体参数 |
| `build_inputs(...)` | 面板/特征/标签/训练集一条龙 |
| `run_research(...)` | 端到端编排（对应上面那张调用链） |
| `load_industry_map()` / `apply_industry_map(...)` | 读离线行业映射并覆盖 |
| `_shrink(expected)` | 预期收益向均值收缩 |
| `_attributions(...)` | 个股归因：特征重要度 × 个股 z 值 |
| `_coverage_ok(coverage)` | 覆盖率是否达标 |
| `_capital_band(capital)` | 资金区间标签 |
| `_hash_snapshot(panels)` | 快照内容哈希 |

---

## 四、按问题查函数

| 你想知道 | 看这个函数 |
| --- | --- |
| 模型怎么训练的 | `primary.fit_quantiles` |
| 区间为什么能信 | `primary.adaptive_offsets` + `causal_coverage` |
| 为什么只买 15 只 | `preferences.resolve` 的 `positions` + `portfolio.select_rank_portfolio` |
| 为什么留 57% 现金 | `portfolio._apply_risk_target` |
| 怎么防止用未来数据 | `labels.training_mask` + `validation.train_cutoff` |
| 整手怎么算 | `portfolio.round_to_lots` |
| 建议为什么被折叠 | `advice.build_advice` 里的 `budget` |
| AI 报告为什么能放心 | `report.validate_report` + `evidence.FIELD_GUIDE` |
| 回测为什么可能过拟合 | `validation.pbo` + `deflated_sharpe` |
