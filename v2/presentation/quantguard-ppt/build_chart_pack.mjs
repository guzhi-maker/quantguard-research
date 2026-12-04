import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..", "..");
const OUT_DATA = path.join(ROOT, "v2", "docs", "reports", "ppt-data");
const OUT_SVG = path.join(HERE, "assets", "charts");
const OUT_PNG = path.join(OUT_SVG, "png");

const COLORS = {
  ink: "#17211F",
  ink2: "#34413D",
  muted: "#66736E",
  line: "#D8DFDB",
  paper: "#F7F8F4",
  white: "#FFFFFF",
  teal: "#0F766E",
  teal2: "#5EAAA3",
  tealPale: "#E5F1EE",
  gold: "#C47A22",
  goldPale: "#F5E9D7",
  red: "#C2413A",
  redPale: "#F7E5E2",
  blue: "#4E6E81",
  bluePale: "#E8EFF3",
  gray: "#AEB9B5",
  grayPale: "#ECEFED",
};

const W = 1600;
const H = 900;

fs.mkdirSync(OUT_DATA, { recursive: true });
fs.mkdirSync(OUT_SVG, { recursive: true });
fs.mkdirSync(OUT_PNG, { recursive: true });

function readJson(relativePath) {
  // Some Python-generated reports contain bare NaN/Infinity, which strict JSON rejects.
  const text = fs
    .readFileSync(path.join(ROOT, relativePath), "utf8")
    .replace(/([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])/g, "$1null");
  return JSON.parse(text);
}

function readCsv(relativeOrAbsolutePath) {
  const file = path.isAbsolute(relativeOrAbsolutePath)
    ? relativeOrAbsolutePath
    : path.join(ROOT, relativeOrAbsolutePath);
  const lines = fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/).filter(Boolean);
  const headers = splitCsvLine(lines[0]);
  return lines.slice(1).map((line) => {
    const cells = splitCsvLine(line);
    return Object.fromEntries(headers.map((header, index) => [header, cells[index] ?? ""]));
  });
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

function escapeXml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function text(x, y, value, options = {}) {
  const {
    size = 24,
    fill = COLORS.ink,
    weight = 400,
    anchor = "start",
    family = "Microsoft YaHei, Noto Sans CJK SC, sans-serif",
    opacity = 1,
    letterSpacing = 0,
  } = options;
  return `<text x="${x}" y="${y}" font-family="${family}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}" opacity="${opacity}" letter-spacing="${letterSpacing}">${escapeXml(value)}</text>`;
}

function lines(x, y, values, options = {}) {
  const {
    size = 24,
    fill = COLORS.ink2,
    weight = 400,
    leading = 1.45,
    anchor = "start",
    family = "Microsoft YaHei, Noto Sans CJK SC, sans-serif",
  } = options;
  const step = Math.round(size * leading);
  const spans = values
    .map((value, index) => `<tspan x="${x}" dy="${index === 0 ? 0 : step}">${escapeXml(value)}</tspan>`)
    .join("");
  return `<text x="${x}" y="${y}" font-family="${family}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}">${spans}</text>`;
}

function rect(x, y, width, height, options = {}) {
  const {
    fill = COLORS.white,
    stroke = "none",
    strokeWidth = 1,
    radius = 0,
    opacity = 1,
  } = options;
  return `<rect x="${x}" y="${y}" width="${width}" height="${height}" rx="${radius}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}" opacity="${opacity}"/>`;
}

function line(x1, y1, x2, y2, options = {}) {
  const { stroke = COLORS.line, width = 2, dash = "", opacity = 1 } = options;
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${width}" stroke-dasharray="${dash}" opacity="${opacity}"/>`;
}

function circle(cx, cy, r, options = {}) {
  const { fill = COLORS.teal, stroke = "none", strokeWidth = 1 } = options;
  return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}"/>`;
}

function svgPath(d, options = {}) {
  const { fill = "none", stroke = COLORS.teal, width = 3, opacity = 1 } = options;
  return `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${width}" opacity="${opacity}" stroke-linejoin="round" stroke-linecap="round"/>`;
}

function arrowRight(x1, x2, y, color = COLORS.teal2) {
  return [
    line(x1, y, x2 - 12, y, { stroke: color, width: 3 }),
    `<path d="M ${x2 - 14} ${y - 8} L ${x2} ${y} L ${x2 - 14} ${y + 8}" fill="none" stroke="${color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`,
  ].join("");
}

function svgDocument({ title, description, body, width = W, height = H }) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="title desc">
  <title id="title">${escapeXml(title)}</title>
  <desc id="desc">${escapeXml(description)}</desc>
  <rect x="0" y="0" width="${width}" height="${height}" fill="${COLORS.paper}"/>
  ${body}
</svg>
`;
}

function header(title, subtitle, kicker = "") {
  return [
    kicker ? text(72, 54, kicker, { size: 20, fill: COLORS.teal, weight: 700 }) : "",
    text(72, 112, title, { size: 48, fill: COLORS.ink, weight: 700 }),
    subtitle ? text(72, 166, subtitle, { size: 24, fill: COLORS.muted }) : "",
    line(72, 192, 1528, 192, { stroke: COLORS.line, width: 2 }),
  ].join("");
}

function footer(source) {
  return [
    line(72, 842, 1528, 842, { stroke: COLORS.line, width: 1 }),
    text(72, 872, source, { size: 17, fill: COLORS.muted }),
  ].join("");
}

function metricCard(x, y, width, height, value, label, color = COLORS.ink) {
  return [
    rect(x, y, width, height, { fill: COLORS.white, stroke: COLORS.line, strokeWidth: 1.5 }),
    text(x + 24, y + 58, value, { size: 42, fill: color, weight: 700 }),
    text(x + 24, y + 94, label, { size: 20, fill: COLORS.muted }),
  ].join("");
}

function pill(x, y, width, label, fill = COLORS.tealPale, color = COLORS.teal) {
  return [
    rect(x, y, width, 38, { fill, stroke: fill, radius: 19 }),
    text(x + width / 2, y + 26, label, { size: 18, fill: color, weight: 700, anchor: "middle" }),
  ].join("");
}

function writeSvg(name, payload) {
  const output = svgDocument(payload);
  fs.writeFileSync(path.join(OUT_SVG, name), output, "utf8");
}

function pct(value, digits = 1, fromRatio = false) {
  const number = fromRatio ? Number(value) * 100 : Number(value);
  return `${number.toFixed(digits)}%`;
}

function money(value) {
  return `¥${Number(value).toLocaleString("zh-CN", { maximumFractionDigits: 0 })}`;
}

function cny(value, digits = 2) {
  return `¥${Number(value).toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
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
const factorGroups = readCsv(path.join(OUT_DATA, "factor_group_coverage.csv")).map((row) => ({
  ...row,
  feature_count: Number(row.feature_count),
  median_coverage: Number(row.median_coverage),
  min_coverage: Number(row.min_coverage),
  max_coverage: Number(row.max_coverage),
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
// 取最近交易日的 10 只不同股票，避免切片整页都是同一只股票。
const latestTradeDate = rawLines
  .slice(1)
  .reduce((max, line) => { const value = line.slice(0, 10); return value > max ? value : max; }, "");
const seenSymbols = new Set();
const sampleRows = [];
for (const rawLine of rawLines.slice(1)) {
  if (!rawLine.startsWith(latestTradeDate + ",")) continue;
  const row = parseRawLine(rawLine);
  if (!row.symbol || seenSymbols.has(row.symbol)) continue;
  seenSymbols.add(row.symbol);
  sampleRows.push(row);
  if (sampleRows.length === 10) break;
}

const aiReport = run.sentiment?.rows?.find((row) => row.symbol === "301020") || {};
const aiRows = run.sentiment?.rows || [];
const latestNeutral = aiRows.filter((row) => row.verdict === "neutral").length;
const latestNegative = aiRows.filter((row) => row.verdict === "negative").length;
const latestPositive = aiRows.filter((row) => row.verdict === "positive").length;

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
  { item: "248份历史AI报告", value: costBenefit.api.cost_peak_cny.toFixed(2), unit: "CNY", note: "API 返回 token 折算，峰值价" },
  { item: "单份AI报告", value: costBenefit.api.per_report_peak_cny.toFixed(3), unit: "CNY", note: "报告 + 三分类两次调用（实测样本）" },
  { item: "月度8只报告", value: (costBenefit.api.per_report_peak_cny * 8).toFixed(2), unit: "CNY/month", note: "8 只持仓，约 35 秒" },
  { item: "交易成本合计", value: costBenefit.trading.fees_cny.toFixed(2), unit: "CNY", note: `3.78 年 46 次调仓；年均 ${costBenefit.trading.annual_fee_cny.toFixed(2)} 元` },
  { item: "交易成本拖累", value: "1.30%", unit: "annual", note: "已计入 8.5 档回测" },
  { item: "AI偏置边际贡献", value: "0.0000", unit: "pp", note: "有无 ±1.5% 偏置的回测结果完全相同" },
];

const stressRows = [
  { strategy: "排序·保守", annual_return: 9.5, volatility: 16.1, sharpe: 0.46, max_drawdown: -28.0 },
  { strategy: "排序·平衡", annual_return: 19.1, volatility: 25.4, sharpe: 0.67, max_drawdown: -39.8 },
  { strategy: "等权基准", annual_return: 28.1, volatility: 28.2, sharpe: 0.93, max_drawdown: -32.6 },
];













// 12 / 12b 的成本图由 tools/cost_charts.py（matplotlib）生成，不在本脚本内绘制。



// Data appendix.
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
writeCsv(
  "ai_sentiment_summary.csv",
  [
    { metric: "report_records", value: 248, note: "2025-12-31 至 2026-11-10" },
    { metric: "covered_symbols", value: 71, note: "全历史股票数" },
    { metric: "cross_sections", value: 12, note: "历史截面数" },
    { metric: "positive_records", value: 0, note: "最新截面的积极判定数" },
    { metric: "negative_records", value: 72, note: "最新截面的消极判定数" },
    { metric: "neutral_records", value: 176, note: "最新截面的中性判定数" },
    { metric: "latest_coverage", value: 0.0238, note: "71 / 2,983" },
    { metric: "historic_nonzero_coverage", value: 0.00049, note: "约 1,540 / 311 万" },
    { metric: "bias_bp", value: 150, note: "积极 +1.5%，消极 -1.5%，中性 0" },
  ],
);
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

const manifest = {
  generated_at: new Date().toISOString(),
  snapshot: "RAW-20261110-225213-E359DC",
  canvas: { width: W, height: H },
  slides: [
    { slide: 3, chart: "00_workflow.svg", use: "整页流程图", note: "数据采集到网页交付" },
    { slide: 4, chart: "01_data_slice.svg", use: "整页表格", note: "原始 CSV 表头和前 10 行" },
    { slide: 5, chart: "02_data_coverage.svg", use: "整页可视化", note: "年度数据量与因子就绪率" },
    { slide: 6, chart: "04_ai_report.svg", use: "整页可视化", note: "真实报告节选和情绪分布" },
    { slide: 8, chart: "05_label_protocol.svg", use: "整页示意图", note: "标签、embargo 和防泄漏纪律" },
    { slide: 9, chart: "06_history_windows.svg", use: "整页可视化", note: "长历史窗口与两套快照区分" },
    { slide: 10, chart: "03_factor_map.svg", use: "整页可视化", note: "26 个特征分组与覆盖" },
    { slide: 11, chart: "07_variable_selection.svg", use: "整页流程图", note: "数据挖掘与机器学习课程方法对应" },
    { slide: 12, chart: "08_model_formula.svg", use: "整页公式图", note: "LightGBM 分位数与最终得分" },
    { slide: 13, chart: "09_validation.svg", use: "整页验证图", note: "IC、walk-forward 与校准" },
    { slide: 14, chart: "09b_portfolio_choice.svg", use: "整页对比图", note: "CVaR 与排序逆波动的夏普区间" },
    { slide: 15, chart: "10_risk_ladder.svg", use: "整页风险收益图", note: "四档风险档位" },
    { slide: 16, chart: "11_equity_curve.svg", use: "整页回测图", note: "净值、回撤与逐年收益" },
    { slide: 17, chart: "12_cost_tradeoff.svg", use: "整页成本图", note: "采集、训练、API 与交易成本" },
    { slide: "A1", chart: "12b_cost_sensitivity.svg", use: "附录整页图", note: "六组成本假设与资金规模回测" },
    { slide: 18, chart: "13_stress_test.svg", use: "整页压力测试图", note: "10 年弱化配置" },
    { slide: 19, chart: "14_repo_map.svg", use: "整页工程页", note: "仓库、验收和提问" },
  ],
};
fs.writeFileSync(
  path.join(HERE, "assets", "chart-manifest.json"),
  JSON.stringify(manifest, null, 2),
  "utf8",
);



console.log(
  JSON.stringify(
    {
      svgCount: fs.readdirSync(OUT_SVG).filter((name) => name.endsWith(".svg")).length,
      dataCount: fs.readdirSync(OUT_DATA).filter((name) => name.endsWith(".csv")).length,
      output: OUT_SVG,
    },
    null,
    2,
  ),
);
