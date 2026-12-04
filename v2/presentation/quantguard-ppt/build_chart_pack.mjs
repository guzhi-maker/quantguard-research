import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..", "..");
const OUT_DATA = path.join(ROOT, "v2", "docs", "reports", "ppt-data");
const CHART_DIR = path.join(HERE, "assets", "charts");
const PNG_DIR = path.join(CHART_DIR, "png");

fs.mkdirSync(OUT_DATA, { recursive: true });

function readJson(relativePath) {
  // Some Python-generated reports contain bare NaN/Infinity, which strict JSON rejects.
  const text = fs
    .readFileSync(path.join(ROOT, relativePath), "utf8")
    .replace(/([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])/g, "$1null");
  return JSON.parse(text);
}

function splitCsvLine(line) {
  const cells = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (quoted && line[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else {
        quoted = !quoted;
      }
    } else if (char === "," && !quoted) {
      cells.push(cell);
      cell = "";
    } else {
      cell += char;
    }
  }
  cells.push(cell);
  return cells;
}

function readCsv(relativeOrAbsolutePath) {
  const file = path.isAbsolute(relativeOrAbsolutePath)
    ? relativeOrAbsolutePath
    : path.join(ROOT, relativeOrAbsolutePath);
  const lines = fs
    .readFileSync(file, "utf8")
    .replace(/^\uFEFF/, "")
    .split(/\r?\n/)
    .filter(Boolean);
  const headers = splitCsvLine(lines[0]);
  return lines.slice(1).map((line) => {
    const cells = splitCsvLine(line);
    return Object.fromEntries(headers.map((header, index) => [header, cells[index] ?? ""]));
  });
}

function csvEscape(value) {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function writeCsv(name, rows) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const body = [
    headers.map(csvEscape).join(","),
    ...rows.map((row) => headers.map((header) => csvEscape(row[header])).join(",")),
  ];
  fs.writeFileSync(path.join(OUT_DATA, name), `\uFEFF${body.join("\r\n")}\r\n`, "utf8");
}

const run = readJson("reports/v2-final-run.json");
const backtest = readJson("reports/v2-final-backtest-lots-50k.json");
const costBenefit = readJson("reports/cost-benefit.json");
const coverage = readJson(
  "data/derived/RAW-20261110-225213-E359DC/factors/factor_coverage.json",
);
const factorCoverage = readCsv(path.join(OUT_DATA, "selected_factor_coverage.csv")).map((row) => ({
  ...row,
  coverage: Number(row.coverage),
  non_null_rows: Number(row.non_null_rows),
  denominator_rows: Number(row.denominator_rows),
}));

const rawLines = fs
  .readFileSync(
    path.join(ROOT, "data", "raw", "RAW-20261110-225213-E359DC", "market_daily.csv"),
    "utf8",
  )
  .split(/\r?\n/)
  .filter(Boolean);
const rawHeaders = rawLines[0].replace(/^\uFEFF/, "").split(",");
const parseRawLine = (rawLine) => {
  const cells = rawLine.split(",");
  return Object.fromEntries(rawHeaders.map((header, index) => [header, cells[index] ?? ""]));
};
const latestTradeDate = rawLines
  .slice(1)
  .reduce((max, line) => {
    const value = line.slice(0, 10);
    return value > max ? value : max;
  }, "");
const seenSymbols = new Set();
const sampleRows = [];
for (const rawLine of rawLines.slice(1)) {
  if (!rawLine.startsWith(`${latestTradeDate},`)) continue;
  const row = parseRawLine(rawLine);
  if (!row.symbol || seenSymbols.has(row.symbol)) continue;
  seenSymbols.add(row.symbol);
  sampleRows.push(row);
  if (sampleRows.length === 10) break;
}

const yearly = [
  { year: "2023", return: 16.19, max_drawdown: -16.78 },
  { year: "2024", return: 35.53, max_drawdown: -26.31 },
  { year: "2025", return: 72.0, max_drawdown: -18.91 },
  { year: "2026 YTD", return: 45.04, max_drawdown: -24.71 },
];

const costRows = [
  { item: "全量快照采集", value: "22分19秒", unit: "min", note: "2,983 只股票；0 失败 / 0 重复（实测）" },
  { item: "模型完整训练", value: `${(costBenefit.timing.training.seconds / 60).toFixed(1)}分钟`, unit: "min", note: "三折 walk-forward，2,597,004 行（实测）" },
  { item: "回测（分数缓存）", value: `${costBenefit.timing.backtest.seconds.toFixed(1)}秒`, unit: "s", note: "46 次月度调仓（实测）" },
  { item: "248份历史研究简报", value: costBenefit.api.cost_peak_cny.toFixed(2), unit: "CNY", note: "API 返回 token 折算，峰值价" },
  { item: "单份研究简报", value: costBenefit.api.per_report_peak_cny.toFixed(3), unit: "CNY", note: "报告 + 证据判定两次调用（实测样本）" },
  { item: "月度8只报告", value: (costBenefit.api.per_report_peak_cny * 8).toFixed(2), unit: "CNY/month", note: "8 只持仓，约 35 秒" },
  { item: "交易成本合计", value: costBenefit.trading.fees_cny.toFixed(2), unit: "CNY", note: `3.78 年 46 次调仓；年均 ${costBenefit.trading.annual_fee_cny.toFixed(2)} 元` },
  { item: "交易成本拖累", value: "1.30%", unit: "annual", note: "已计入 8.5 档回测" },
  { item: "文本研判偏置边际贡献", value: "0.0000", unit: "pp", note: "有无 ±1.5% 偏置的回测结果完全相同" },
];

const stressRows = [
  { strategy: "排序·保守", annual_return: 9.5, volatility: 16.1, sharpe: 0.46, max_drawdown: -28.0 },
  { strategy: "排序·平衡", annual_return: 19.1, volatility: 25.4, sharpe: 0.67, max_drawdown: -39.8 },
  { strategy: "等权基准", annual_return: 28.1, volatility: 28.2, sharpe: 0.93, max_drawdown: -32.6 },
];

writeCsv(
  "daily_sample.csv",
  sampleRows.map((row) => ({
    date: row.date,
    symbol: row.symbol,
    name: row.name,
    industry: row.industry,
    open: row.open,
    high: row.high,
    low: row.low,
    close: row.close,
    amount_yi: (Number(row.amount) / 1e8).toFixed(4),
    turnover_pct: row.turnover,
  })),
);
writeCsv(
  "data_coverage_by_year.csv",
  coverage.by_year.map((row) => ({
    year: row.year,
    rows: row.rows,
    factor_ready_rows: row.factor_ready_rows,
    factor_ready_ratio: (row.factor_ready_rows / row.rows).toFixed(6),
    note: ["2022", "2026"].includes(row.year) ? "部分年度" : "完整年度",
  })),
);
writeCsv("text_evidence_summary.csv", [
  { metric: "report_records", value: 248, note: "2025-12-31 至 2026-11-10" },
  { metric: "covered_symbols", value: 71, note: "全历史股票数" },
  { metric: "cross_sections", value: 12, note: "历史截面数" },
  { metric: "favorable_records", value: 0, note: "全历史有利证据占多数" },
  { metric: "risk_records", value: 72, note: "全历史风险证据占多数" },
  { metric: "unclear_records", value: 176, note: "全历史证据不明确数" },
  { metric: "material_insufficient_records", value: 248, note: "报告正文明确写有材料不足" },
  { metric: "latest_coverage", value: 0.0238, note: "71 / 2,983" },
  { metric: "historic_nonzero_coverage", value: 0.00049, note: "约 1,540 / 311 万" },
  { metric: "bias_bp", value: 150, note: "有利 +1.5%，风险 -1.5%，证据不明确 0" },
]);
writeCsv("model_metrics.csv", [
  { metric: "rank_ic", value: run.metrics.rank_ic.ic_mean },
  { metric: "ic_ir", value: run.metrics.rank_ic.ic_ir },
  { metric: "ic_win_rate", value: run.metrics.rank_ic.ic_win_rate },
  { metric: "independent_ic", value: run.metrics.independent_ic.ic_mean },
  { metric: "independent_ic_dates", value: run.metrics.independent_ic.samples },
  { metric: "theoretical_independent_windows", value: run.metrics.effective_sample },
  { metric: "p10_breach_raw", value: run.metrics.coverage.p10_breach },
  { metric: "p90_breach_raw", value: run.metrics.coverage.p90_breach },
  { metric: "p10_breach_aci", value: run.metrics.calibration.holdout_coverage.p10_breach },
  { metric: "p90_breach_aci", value: run.metrics.calibration.holdout_coverage.p90_breach },
  { metric: "train_rows", value: run.model.train_rows },
]);
writeCsv(
  "risk_ladder.csv",
  backtest.table.map((row) => ({
    risk: row.risk,
    tier: row.tier,
    annual_return: row.annual_return,
    annual_volatility: row.annual_volatility,
    sharpe: row.sharpe,
    max_drawdown: row.max_drawdown,
    benchmark_annual_return: row.benchmark_annual_return,
    excess_annual_return: row.excess_annual_return,
    annual_turnover: row.annual_turnover,
    cost_drag_annual: row.cost_drag_annual,
    rebalances: row.rebalances,
    avg_positions: row.avg_positions,
  })),
);
writeCsv("yearly_returns.csv", yearly);
writeCsv(
  "equity_curve_daily.csv",
  Object.entries(backtest.curves["rank_R8.5"]).map(([date, value]) => ({
    date,
    net_value: value,
  })),
);
writeCsv("cost_summary.csv", costRows);
writeCsv(
  "product_economics.csv",
  costBenefit.product_planning.scenarios.map((row) => ({
    label: row.label,
    stage: row.stage,
    capital_cny: row.capital_cny,
    avg_positions: row.avg_positions,
    annual_return_pct: row.annual_return_pct,
    excess_annual_return_pct: row.excess_annual_return_pct,
    max_drawdown_pct: row.max_drawdown_pct,
    annual_total_cost_cny: row.annual_total_cost_cny,
    annual_gross_excess_cny: row.annual_gross_excess_cny,
    annual_net_excess_cny: row.annual_net_excess_cny,
    cost_share_of_gross_excess_pct: row.cost_share_of_gross_excess_pct,
    benefit_cost_ratio: row.benefit_cost_ratio,
    required_gross_excess_pct: row.required_gross_excess_pct,
    historical_gate_pass: row.historical_gate_pass,
    gate_reason: row.gate_reason,
    decision: row.decision,
  })),
);
writeCsv("product_rollout.csv", costBenefit.product_planning.rollout);
writeCsv("long_horizon_stress_test.csv", stressRows);
writeCsv(
  "model_features.csv",
  factorCoverage.map((row) => ({
    group: row.group,
    feature: row.feature,
    label_cn: row.label_cn,
    coverage: row.coverage,
    non_null_rows: row.non_null_rows,
    denominator_rows: row.denominator_rows,
    source: row.source,
  })),
);

const figureSpecs = [
  ["00_workflow", "数据采集到网页交付"],
  ["01_data_slice", "真实行情表头与前 10 行"],
  ["02_data_coverage", "年度样本量与因子就绪率"],
  ["03_factor_map", "24 个行情与财务入模因子的覆盖率"],
  ["04_ai_report", "文本研判分类与历史覆盖"],
  ["05_label_protocol", "时间切分与标签隔离"],
  ["06_history_windows", "样本量和有效独立窗口"],
  ["07_variable_selection", "课程流程与项目实现对应"],
  ["08_model_formula", "分位数模型结构与得分公式"],
  ["09_validation", "超额收益和区间校准"],
  ["09b_portfolio_choice", "组合构建方法比较"],
  ["10_risk_ladder", "风险档位收益与回撤"],
  ["11_equity_curve", "账户净值、回撤与逐年收益"],
  ["12_cost_tradeoff", "单户产品经济性：规模、成本覆盖与风险约束"],
  ["12b_cost_sensitivity", "成本假设敏感性"],
  ["13_stress_test", "十年压力测试"],
  ["14_repo_map", "仓库目录"],
];

const missing = figureSpecs
  .map(([stem]) => path.join(PNG_DIR, `${stem}.png`))
  .filter((file) => !fs.existsSync(file));
if (missing.length) {
  throw new Error(`Missing native chart files:\n${missing.join("\n")}`);
}

const manifest = {
  generated_at: new Date().toISOString(),
  snapshot: "RAW-20261110-225213-E359DC",
  generator: "python tools/build_figures.py",
  sizing: "Dimensions are determined by matplotlib; there is no fixed slide canvas.",
  figures: figureSpecs.map(([stem, content], index) => ({
    id: String(index + 1).padStart(2, "0"),
    name: stem,
    path: `png/${stem}.png`,
    content,
  })),
};
fs.writeFileSync(
  path.join(HERE, "assets", "chart-manifest.json"),
  `${JSON.stringify(manifest, null, 2)}\n`,
  "utf8",
);

console.log(
  JSON.stringify(
    {
      dataCount: fs.readdirSync(OUT_DATA).filter((name) => name.endsWith(".csv")).length,
      figureCount: manifest.figures.length,
      chartDirectory: PNG_DIR,
    },
    null,
    2,
  ),
);
