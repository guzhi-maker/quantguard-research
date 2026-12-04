// 早期 PPTX 生成器，成本页已改为 reports/cost-benefit.json 的实测口径。
// 当前交接以 v2/docs/reports/05-final-ppt-handoff.md 与 assets/charts 为准。
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const DATA_DIR = path.join(ROOT, "v2", "docs", "reports", "ppt-data");
const BUILD_DIR = path.join(ROOT, "v2", "presentation", "quantguard-ppt", ".build");
const RENDER_DIR = path.join(BUILD_DIR, "layouts");
const SKILL_HELPER = path.join(
  "C:\\Users\\25187\\.codex\\plugins\\cache\\openai-primary-runtime\\presentations\\26.1201.11735",
  "skills", "presentations", "container_tools", "artifact_tool_utils.mjs",
);
const { makeNativeBulletParagraphs, makeSpeakerNotesParagraphs } = await import(
  pathToFileURL(SKILL_HELPER).href
);

const FONT = "Microsoft YaHei";
const C = {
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
  dark: "#10201E",
  dark2: "#1B302C",
  blue: "#4E6E81",
  bluePale: "#E8EFF3",
};

const SLIDE_W = 1280;
const SLIDE_H = 720;

function pct(value, digits = 1) {
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

function num(value, digits = 2) {
  return Number(value).toFixed(digits);
}

function textbox(slide, {
  name,
  text,
  left,
  top,
  width,
  height,
  fontSize = "16pt",
  bold = false,
  color = C.ink,
  align = "left",
  valign = "top",
  fill = "none",
  lineWidth = 0,
  insets = 0,
  lineSpacing = 1.05,
}) {
  const shape = slide.shapes.add({
    name,
    geometry: "textbox",
    position: { left, top, width, height },
    fill,
    line: lineWidth
      ? { style: "solid", fill: color, width: lineWidth }
      : { style: "solid", fill: "none", width: 0 },
  });
  shape.text = text;
  shape.text.style = {
    typeface: FONT,
    fontSize,
    bold,
    color,
    alignment: align,
    verticalAlignment: valign,
    autoFit: "none",
    insets,
    lineSpacing,
  };
  return shape;
}

function rect(slide, {
  name,
  left,
  top,
  width,
  height,
  fill = C.white,
  line = C.line,
  lineWidth = 1,
  text,
  fontSize = "16pt",
  color = C.ink,
  bold = false,
  align = "left",
  valign = "middle",
}) {
  const shape = slide.shapes.add({
    name,
    geometry: "rect",
    position: { left, top, width, height },
    fill,
    line: { style: "solid", fill: line, width: lineWidth },
  });
  if (text !== undefined) {
    shape.text = text;
    shape.text.style = {
      typeface: FONT,
      fontSize,
      bold,
      color,
      alignment: align,
      verticalAlignment: valign,
      autoFit: "none",
      insets: { left: 10, right: 10, top: 6, bottom: 6 },
      lineSpacing: 1.0,
    };
  }
  return shape;
}

function rule(slide, left, top, width, color = C.line, thickness = 1) {
  return slide.shapes.add({
    name: "Rule",
    geometry: "line",
    position: { left, top, width, height: thickness },
    fill: "none",
    line: { style: "solid", fill: color, width: thickness },
  });
}

function addBackground(slide, color = C.paper) {
  slide.background.fill = color;
}

function addTopBand(slide, page, kicker, dark = false) {
  rule(slide, 0, 0, SLIDE_W, dark ? C.teal2 : C.teal, 5);
  textbox(slide, {
    name: "Kicker",
    text: kicker,
    left: 64,
    top: 26,
    width: 760,
    height: 24,
    fontSize: "10.5pt",
    bold: true,
    color: dark ? "#BFD6D1" : C.teal,
    valign: "middle",
  });
  textbox(slide, {
    name: "Page number",
    text: String(page).padStart(2, "0"),
    left: 1168,
    top: 24,
    width: 48,
    height: 26,
    fontSize: "10.5pt",
    bold: true,
    color: dark ? "#BFD6D1" : C.muted,
    align: "right",
    valign: "middle",
  });
}

function addTitle(slide, title, subtitle, dark = false) {
  textbox(slide, {
    name: "Title",
    text: title,
    left: 64,
    top: 58,
    width: 1152,
    height: 52,
    fontSize: "30pt",
    bold: true,
    color: dark ? C.white : C.ink,
    valign: "middle",
  });
  if (subtitle) {
    textbox(slide, {
      name: "Subtitle",
      text: subtitle,
      left: 64,
      top: 114,
      width: 1152,
      height: 48,
      fontSize: "14pt",
      color: dark ? "#C4D4D0" : C.muted,
      valign: "top",
      lineSpacing: 1.08,
    });
  }
}

function addFooter(slide, source, page, dark = false) {
  rule(slide, 64, 673, 1152, dark ? "#34504A" : C.line, 1);
  textbox(slide, {
    name: "Source footnote",
    text: source,
    left: 64,
    top: 681,
    width: 1080,
    height: 22,
    fontSize: "8.5pt",
    color: dark ? "#9DB5AF" : C.muted,
    valign: "middle",
  });
  if (page > 1) {
    textbox(slide, {
      name: "Footer page number",
      text: `${page} / 19`,
      left: 1160,
      top: 681,
      width: 56,
      height: 22,
      fontSize: "8.5pt",
      color: dark ? "#9DB5AF" : C.muted,
      align: "right",
      valign: "middle",
    });
  }
}

function addNotes(slide, cues, sources) {
  slide.speakerNotes.text = makeSpeakerNotesParagraphs({ cues, sources });
  slide.speakerNotes.setVisible(true);
}

function addKpis(slide, items, top = 178, height = 88) {
  const left = 64;
  const width = 1152;
  const gap = 18;
  const itemWidth = (width - gap * (items.length - 1)) / items.length;
  items.forEach((item, index) => {
    const x = left + index * (itemWidth + gap);
    if (index > 0) rule(slide, x - gap / 2, top, 1, C.line, 1);
    textbox(slide, {
      name: `KPI ${index + 1} value`,
      text: item.value,
      left: x,
      top,
      width: itemWidth,
      height: 44,
      fontSize: item.size ?? "27pt",
      bold: true,
      color: item.color ?? C.ink,
      valign: "bottom",
    });
    textbox(slide, {
      name: `KPI ${index + 1} label`,
      text: item.label,
      left: x,
      top: top + 47,
      width: itemWidth,
      height: 32,
      fontSize: "10.5pt",
      color: C.muted,
      valign: "top",
    });
  });
  rule(slide, left, top + height, width, C.line, 1);
}

function addPanelHeading(slide, text, left, top, width) {
  textbox(slide, {
    name: "Panel heading",
    text,
    left,
    top,
    width,
    height: 28,
    fontSize: "13pt",
    bold: true,
    color: C.ink,
    valign: "middle",
  });
  rule(slide, left, top + 30, width, C.line, 1);
}

function styleTable(table, {
  headerFill = C.ink,
  headerColor = C.white,
  bodyColor = C.ink,
  fontSize = "9.5pt",
  headerSize = "9pt",
  rowHeights = [],
  aligns = [],
  borderColor = C.line,
  bandFill = "#F1F4F1",
} = {}) {
  table.borders.assign({ style: "solid", fill: borderColor, width: 1 });
  for (let r = 0; r < table.rows.length; r += 1) {
    if (rowHeights[r]) table.rows[r].height = rowHeights[r];
    for (let c = 0; c < table.columns.length; c += 1) {
      const cell = table.getCell(r, c);
      cell.fill = r === 0 ? headerFill : (r % 2 === 0 ? bandFill : C.white);
      cell.text.style = {
        typeface: FONT,
        fontSize: r === 0 ? headerSize : fontSize,
        bold: r === 0,
        color: r === 0 ? headerColor : bodyColor,
        alignment: aligns[c] ?? (c === 0 ? "left" : "right"),
        verticalAlignment: "middle",
        insets: { left: 8, right: 8, top: 4, bottom: 4 },
      };
    }
  }
}

function addBarChart(slide, {
  name,
  left,
  top,
  width,
  height,
  categories,
  series,
  direction = "column",
  grouping = "clustered",
  legend = true,
  yFormat = "0.0",
  yMin,
  yMax,
  labels = true,
  gapWidth = 55,
}) {
  const chart = slide.charts.add("bar", {
    name,
    position: { left, top, width, height },
    categories,
    series,
    barOptions: { direction, grouping, gapWidth },
    hasLegend: legend,
    legend: {
      position: "top",
      overlay: false,
      textStyle: { typeface: FONT, fontSize: "10.5pt", color: C.muted },
    },
    xAxis: {
      textStyle: { typeface: FONT, fontSize: "10.5pt", color: C.muted },
      line: { style: "solid", fill: C.line, width: 1 },
      majorGridlines: null,
    },
    yAxis: {
      textStyle: { typeface: FONT, fontSize: "10.5pt", color: C.muted },
      line: { style: "solid", fill: "none", width: 0 },
      majorGridlines: { style: "solid", fill: "#E8ECE9", width: 1 },
      numberFormatCode: yFormat,
      min: yMin,
      max: yMax,
    },
    dataLabels: labels ? {
      showValue: true,
      position: "outEnd",
      numberFormatCode: yFormat,
      numberFormatSourceLinked: false,
      textStyle: { typeface: FONT, fontSize: "10pt", color: C.ink2, bold: true },
    } : { visible: false },
    chartLine: { style: "solid", fill: "none", width: 0 },
    plotAreaFill: "none",
    chartFill: "none",
  });
  return chart;
}

function addLineChart(slide, {
  name,
  left,
  top,
  width,
  height,
  categories,
  series,
  yFormat = "0.0x",
  yMin,
  yMax,
}) {
  return slide.charts.add("line", {
    name,
    position: { left, top, width, height },
    categories,
    series,
    hasLegend: false,
    lineOptions: { smooth: false },
    xAxis: {
      textStyle: { typeface: FONT, fontSize: "9.5pt", color: C.muted },
      line: { style: "solid", fill: C.line, width: 1 },
      majorGridlines: null,
    },
    yAxis: {
      textStyle: { typeface: FONT, fontSize: "10pt", color: C.muted },
      line: { style: "solid", fill: "none", width: 0 },
      majorGridlines: { style: "solid", fill: "#E8ECE9", width: 1 },
      numberFormatCode: yFormat,
      min: yMin,
      max: yMax,
    },
    dataLabels: { visible: false },
    chartLine: { style: "solid", fill: "none", width: 0 },
    plotAreaFill: "none",
    chartFill: "none",
  });
}

async function loadInputs() {
  const run = JSON.parse(await fs.readFile(path.join(ROOT, "reports", "v2-final-run.json"), "utf8"));
  const backtest = JSON.parse(await fs.readFile(
    path.join(ROOT, "reports", "v2-final-backtest-lots-50k.json"), "utf8",
  ));
  const coverage = JSON.parse(await fs.readFile(
    path.join(ROOT, "data", "derived", "RAW-20261110-225213-E359DC", "factors", "factor_coverage.json"),
    "utf8",
  ));
  const rawLines = (await fs.readFile(
    path.join(ROOT, "data", "raw", "RAW-20261110-225213-E359DC", "market_daily.csv"), "utf8",
  )).split(/\r?\n/).filter(Boolean);
  const headers = rawLines[0].split(",");
  const sample = rawLines.slice(1, 11).map((line) => {
    const cells = line.split(",");
    return Object.fromEntries(headers.map((header, index) => [header, cells[index] ?? ""]));
  });
  return { run, backtest, coverage, sample };
}

const factors = {
  value: [
    "ep_ttm", "bp_ttm", "sp_ttm", "cfp_ttm", "div_yield",
  ],
  quality: [
    "roe_ttm", "roa_ttm", "gross_margin", "net_margin", "ocf_ni_ratio",
  ],
  growth: ["ni_growth_q", "rev_growth_q"],
  price: [
    "momentum_20", "momentum_60", "volatility_20", "volatility_60",
    "max_drawdown_60", "amount_ratio_5_20", "amihud_20", "gap_open_5",
    "industry_relative_momentum_20", "residual_vol_20",
  ],
  risk: ["leverage", "residual_vol"],
  ai: ["llm_positive", "llm_negative"],
};

function factorCoverageGroup(name, coverage) {
  const values = factors[name].map((feature) => coverage.by_factor[feature]?.coverage).filter(Number.isFinite);
  values.sort((a, b) => a - b);
  if (!values.length) return 0;
  const middle = Math.floor(values.length / 2);
  return values.length % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2;
}

function quarterSeries(curve) {
  const entries = Object.entries(curve).map(([date, value]) => [date, Number(value)]);
  const byQuarter = new Map();
  for (const [date, value] of entries) {
    const y = date.slice(0, 4);
    const month = Number(date.slice(5, 7));
    const quarter = `${y} Q${Math.floor((month - 1) / 3) + 1}`;
    byQuarter.set(quarter, value);
  }
  return [...byQuarter.entries()];
}

async function writeDataAppendix(inputs) {
  await fs.mkdir(DATA_DIR, { recursive: true });
  const sampleHeader = "date,symbol,name,industry,open,high,low,close,amount_yi,turnover_pct";
  const sampleRows = inputs.sample.map((row) => [
    row.date, row.symbol, row.name, row.industry, row.open, row.high, row.low, row.close,
    (Number(row.amount) / 1e8).toFixed(4), row.turnover,
  ].join(","));
  await fs.writeFile(path.join(DATA_DIR, "daily_sample.csv"), [sampleHeader, ...sampleRows].join("\n"), "utf8");

  const yearRows = inputs.coverage.by_year.map((row) => [
    row.year, row.rows, row.factor_ready_rows, (row.factor_ready_rows / row.rows).toFixed(6),
  ]);
  await fs.writeFile(
    path.join(DATA_DIR, "coverage_by_year.csv"),
    ["year,rows,factor_ready_rows,factor_ready_ratio", ...yearRows.map((row) => row.join(","))].join("\n"),
    "utf8",
  );

  const factorRows = Object.entries(factors).flatMap(([group, names]) => names.map((name) => {
    const item = inputs.coverage.by_factor[name];
    return [group, name, item?.group_label ?? "", item?.coverage ?? "", item?.non_null_rows ?? ""];
  }));
  await fs.writeFile(
    path.join(DATA_DIR, "factor_coverage.csv"),
    ["group,feature,group_label,coverage,non_null_rows", ...factorRows.map((row) => row.join(","))].join("\n"),
    "utf8",
  );

  const metrics = inputs.run.metrics;
  const metricRows = [
    ["rank_ic", metrics.rank_ic.ic_mean, metrics.rank_ic.samples],
    ["ic_ir", metrics.rank_ic.ic_ir, metrics.rank_ic.samples],
    ["ic_win_rate", metrics.rank_ic.ic_win_rate, metrics.rank_ic.samples],
    ["independent_ic", metrics.independent_ic.ic_mean, metrics.independent_ic.samples],
    ["p10_breach_raw", metrics.coverage.p10_breach, metrics.coverage.samples],
    ["p90_breach_raw", metrics.coverage.p90_breach, metrics.coverage.samples],
    ["p10_breach_aci", metrics.calibration.holdout_coverage.p10_breach, metrics.calibration.holdout_coverage.samples],
    ["p90_breach_aci", metrics.calibration.holdout_coverage.p90_breach, metrics.calibration.holdout_coverage.samples],
  ];
  await fs.writeFile(
    path.join(DATA_DIR, "model_validation.csv"),
    ["metric,value,samples", ...metricRows.map((row) => row.join(","))].join("\n"),
    "utf8",
  );

  const btRows = inputs.backtest.table.map((row) => [
    row.risk, row.tier, row.annual_return, row.annual_volatility, row.sharpe,
    row.max_drawdown, row.benchmark_annual_return, row.excess_annual_return,
    row.annual_turnover, row.cost_drag_annual, row.rebalances, row.avg_positions,
  ]);
  await fs.writeFile(
    path.join(DATA_DIR, "risk_ladder.csv"),
    [
      "risk,tier,annual_return,annual_volatility,sharpe,max_drawdown,benchmark_annual_return,excess_annual_return,annual_turnover,cost_drag_annual,rebalances,avg_positions",
      ...btRows.map((row) => row.join(",")),
    ].join("\n"),
    "utf8",
  );

  const quarters = quarterSeries(inputs.backtest.curves["rank_R8.5"]);
  await fs.writeFile(
    path.join(DATA_DIR, "equity_curve_quarterly.csv"),
    ["quarter,net_value", ...quarters.map(([quarter, value]) => `${quarter},${value}`)].join("\n"),
    "utf8",
  );

  await fs.writeFile(
    path.join(DATA_DIR, "cost_assumptions.csv"),
    [
      "item,value,unit,note",
      "full_snapshot_collection,22:19,min,measured from collect-3000x1000.log to manifest",
      "model_full_run,23.1,min,1387.7 seconds on this local machine",
      "ai_report_peak,0.005,cny_per_report,3-symbol 6-call probe extrapolated by report length",
      "single_report_share,0.00001,percent_of_50000,0.005 CNY / 50000",
      "monthly_reports_annual,0.48,cny_per_year,8 positions x 12 months x 0.005 CNY",
      "monthly_reports_annual_share,0.00096,percent_of_50000,0.48 CNY / 50000",
      "trading_cost_3_78y,4358.72,cny,cost-model reconstruction from daily post-cost NAV",
      "excess_profit_to_total_cost,25.75,x,after subtracting equal-weight benchmark and API cost",
    ].join("\n"),
    "utf8",
  );
}

async function main() {
  const inputs = await loadInputs();
  await fs.mkdir(BUILD_DIR, { recursive: true });
  await fs.mkdir(RENDER_DIR, { recursive: true });
  await writeDataAppendix(inputs);

  const presentation = Presentation.create({ slideSize: { width: SLIDE_W, height: SLIDE_H } });

  // 01 Cover
  {
    const slide = presentation.slides.add();
    addBackground(slide, C.dark);
    rule(slide, 0, 0, SLIDE_W, C.teal2, 6);
    const cells = [];
    for (let row = 0; row < 9; row += 1) {
      for (let col = 0; col < 7; col += 1) {
        const accent = (row * 3 + col * 5) % 17;
        const fill = accent < 2 ? C.gold : accent < 5 ? C.teal2 : "#213A35";
        rect(slide, {
          name: `Cover matrix ${row}-${col}`,
          left: 872 + col * 48,
          top: 100 + row * 44,
          width: accent < 2 ? 38 : 30,
          height: accent < 2 ? 30 : 24,
          fill,
          line: C.dark,
          lineWidth: 1,
        });
      }
    }
    textbox(slide, {
      name: "Cover kicker",
      text: "课程项目 / 数据挖掘与机器学习",
      left: 64,
      top: 78,
      width: 690,
      height: 34,
      fontSize: "13pt",
      bold: true,
      color: "#BFD6D1",
      valign: "middle",
    });
    textbox(slide, {
      name: "Title",
      text: "QuantGuard",
      left: 64,
      top: 158,
      width: 760,
      height: 92,
      fontSize: "54pt",
      bold: true,
      color: C.white,
      valign: "middle",
    });
    textbox(slide, {
      name: "Subtitle",
      text: "从真实行情到可解释的风险组合",
      left: 64,
      top: 260,
      width: 720,
      height: 56,
      fontSize: "26pt",
      bold: true,
      color: "#E8EFEC",
      valign: "middle",
    });
    textbox(slide, {
      name: "Cover description",
      text: "面向个人投资者的低成本量化研究工作台\n公开数据、AI 研究简报、因子模型与风险预算",
      left: 64,
      top: 342,
      width: 690,
      height: 90,
      fontSize: "17pt",
      color: "#C4D4D0",
      lineSpacing: 1.35,
    });
    rule(slide, 64, 500, 680, "#34504A", 1);
    textbox(slide, {
      name: "Cover stats",
      text: "2,983 只股票    1,045 个交易日    26 个特征    46 次月度调仓",
      left: 64,
      top: 522,
      width: 820,
      height: 38,
      fontSize: "14pt",
      bold: true,
      color: "#DDE8E4",
      valign: "middle",
    });
    textbox(slide, {
      name: "Cover date",
      text: "2026-12-04",
      left: 64,
      top: 580,
      width: 260,
      height: 30,
      fontSize: "13pt",
      italic: true,
      color: "#9DB5AF",
      valign: "middle",
    });
    textbox(slide, {
      name: "Cover note",
      text: "历史样本外模拟，不构成收益承诺",
      left: 64,
      top: 626,
      width: 620,
      height: 28,
      fontSize: "10.5pt",
      color: "#9DB5AF",
      valign: "middle",
    });
    addNotes(slide, [
      "开场先讲项目定位：这是一个个人投资者能跑通的研究工具，不对标机构的毫秒级交易系统。",
      "今天会展示真实数据、真实报告、模型公式、回测结果与局限。",
    ], [
      "项目数据快照：data/raw/RAW-20261110-225213-E359DC。",
      "完整收益为历史样本外模拟，不是未来收益承诺。",
    ]);
  }

  // 02 Positioning
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 2, "01 / 产品定位");
    addTitle(
      slide,
      "做一套个人投资者能跑通的量化研究流程",
      "不依赖昂贵终端。先回答买什么，再回答买多少，以及最坏可能亏多少。",
    );
    textbox(slide, {
      name: "Positioning statement",
      text: "研究目标\n把公开数据转成可复核的组合建议",
      left: 64,
      top: 188,
      width: 480,
      height: 118,
      fontSize: "20pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.25,
    });
    const columns = [
      {
        title: "研究边界",
        lines: ["公开行情与财务数据", "不接交易接口", "所有收益均标注为历史模拟"],
        top: 340,
      },
      {
        title: "核心输出",
        lines: ["P10 / P50 / P90 收益区间", "风险阶梯与目标持仓", "AI 研究简报与风险提示"],
        top: 340,
      },
      {
        title: "目标账户",
        lines: ["5 万元级起做研究", "100 股整手与最低佣金", "先控制回撤，再讨论收益"],
        top: 340,
      },
    ];
    columns.forEach((item, index) => {
      const x = 64 + index * 382;
      rule(slide, x, item.top - 16, 348, C.teal, 3);
      textbox(slide, {
        name: `Positioning column ${index + 1}`,
        text: item.title,
        left: x,
        top: item.top,
        width: 348,
        height: 34,
        fontSize: "16pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Positioning supporting text ${index + 1}`,
        text: item.lines.join("\n"),
        left: x,
        top: item.top + 50,
        width: 348,
        height: 116,
        fontSize: "14pt",
        color: C.ink2,
        lineSpacing: 1.45,
      });
    });
    textbox(slide, {
      name: "Positioning takeaway",
      text: "研究结论可以开放，但数据口径、回测区间和失败结果必须同时开放",
      left: 64,
      top: 585,
      width: 1152,
      height: 44,
      fontSize: "15pt",
      bold: true,
      color: C.teal,
      valign: "middle",
    });
    addFooter(slide, "来源：QuantGuard v2 项目说明、最终模型验证文档", 2);
    addNotes(slide, [
      "这一页先把项目从“预测股价”拉回到“个人研究流程”。",
      "目标不是承诺收益，而是让数据、模型和风险建议都能解释。",
    ], ["v2/docs/final-model-validation.md"]);
  }

  // 03 Workflow
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 3, "02 / 研究工作流");
    addTitle(
      slide,
      "一条从数据采集到研究报告的完整链路",
      "每一步都有中间产物，能够单独检查和复跑。",
    );
    const stages = [
      ["01", "数据采集", "2,983 只股票\n日线、财务、行业"],
      ["02", "因子加工", "26 个特征\n公告日对齐与中性化"],
      ["03", "模型训练", "LightGBM 分位数\n三折 walk-forward"],
      ["04", "组合构建", "排序、逆波动\n风险预算与整手"],
      ["05", "报告交付", "AI 风险简报\n网页与证据包"],
    ];
    const x0 = 82;
    const stageW = 190;
    const gap = 48;
    rule(slide, x0 + 40, 258, 1010, C.teal2, 2);
    stages.forEach(([number, title, detail], index) => {
      const x = x0 + index * (stageW + gap);
      rect(slide, {
        name: `Workflow number ${index + 1}`,
        left: x,
        top: 224,
        width: 54,
        height: 54,
        fill: index === 4 ? C.gold : C.teal,
        line: index === 4 ? C.gold : C.teal,
        text: number,
        fontSize: "14pt",
        color: C.white,
        bold: true,
        align: "center",
      });
      textbox(slide, {
        name: `Workflow stage ${index + 1}`,
        text: title,
        left: x - 20,
        top: 292,
        width: stageW,
        height: 36,
        fontSize: "16pt",
        bold: true,
        color: C.ink,
        align: "center",
      });
      textbox(slide, {
        name: `Workflow detail ${index + 1}`,
        text: detail,
        left: x - 20,
        top: 338,
        width: stageW,
        height: 84,
        fontSize: "12pt",
        color: C.muted,
        align: "center",
        lineSpacing: 1.35,
      });
    });
    rect(slide, {
      name: "Workflow audit band",
      left: 64,
      top: 502,
      width: 1152,
      height: 110,
      fill: C.tealPale,
      line: C.tealPale,
    });
    textbox(slide, {
      name: "Workflow audit heading",
      text: "可核查的中间产物",
      left: 92,
      top: 524,
      width: 210,
      height: 32,
      fontSize: "15pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "Workflow audit details",
      text: "不可变快照  ·  因子面板  ·  预测分数  ·  风险阶梯  ·  网页证据包",
      left: 310,
      top: 518,
      width: 850,
      height: 44,
      fontSize: "16pt",
      bold: true,
      color: C.ink,
      valign: "middle",
    });
    textbox(slide, {
      name: "Workflow audit note",
      text: "所有页面和报告都引用同一套快照与模型版本",
      left: 310,
      top: 562,
      width: 760,
      height: 28,
      fontSize: "11pt",
      color: C.muted,
      valign: "middle",
    });
    addFooter(slide, "来源：v2/research、v2/cli.py、data_agent/v2_api.py", 3);
    addNotes(slide, [
      "按从左到右的顺序讲，不要先讲回测收益。",
      "强调每一步都有中间产物，后续同学可以替换其中一层而不重写全链路。",
    ], ["v2/research/pipeline.py", "v2/research/portfolio.py"]);
  }

  // 04 Raw data sample
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 4, "03 / 真实数据");
    addTitle(
      slide,
      "原始行情表：保留可核查的字段与时间戳",
      "展示快照前 10 行，字段包含前复权 OHLC、成交额、换手率和抓取时间。",
    );
    rect(slide, {
      name: "Sample source badge",
      left: 930,
      top: 150,
      width: 286,
      height: 28,
      fill: C.tealPale,
      line: C.tealPale,
      text: "2,868,954 行  /  17 个字段",
      fontSize: "10pt",
      color: C.teal,
      bold: true,
      align: "center",
    });
    const values = [
      ["日期", "代码", "名称", "行业", "开盘", "最高", "最低", "收盘", "成交额(亿)", "换手率(%)"],
      ...inputs.sample.map((row) => [
        row.date,
        row.symbol,
        row.name,
        row.industry,
        row.open,
        row.high,
        row.low,
        row.close,
        (Number(row.amount) / 1e8).toFixed(2),
        row.turnover,
      ]),
    ];
    const table = slide.tables.add({
      rows: values.length,
      columns: 10,
      left: 64,
      top: 194,
      width: 1152,
      height: 392,
      columnWidths: [108, 64, 102, 350, 76, 76, 76, 76, 112, 112],
      values,
    });
    styleTable(table, {
      fontSize: "8.5pt",
      headerSize: "8.5pt",
      rowHeights: [30, ...Array(10).fill(31)],
      aligns: ["left", "center", "left", "left", "right", "right", "right", "right", "right", "right"],
    });
    textbox(slide, {
      name: "Sample annotation",
      text: "前复权价格；成交额单位为亿元；抓取时间为 2026-11-10",
      left: 64,
      top: 600,
      width: 760,
      height: 30,
      fontSize: "10.5pt",
      color: C.muted,
    });
    addFooter(slide, "来源：data/raw/RAW-20261110-225213-E359DC/market_daily.csv，原始 CSV 前 10 行", 4);
    addNotes(slide, [
      "这一页直接展示原始表头和前 10 行，避免只给统计摘要。",
      "指出成交额、换手率和抓取时间都能让后续同学核对数据来源。",
    ], ["data/raw/RAW-20261110-225213-E359DC/market_daily.csv"]);
  }

  // 05 Data scale and slices
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 5, "04 / 数据切片");
    addTitle(
      slide,
      "数据规模足够做横截面，也要按年份检查覆盖",
      "2022 与 2026 为不完整年度。因子就绪率随公告数据补齐而上升。",
    );
    addKpis(slide, [
      { value: "2,983", label: "股票数" },
      { value: "1,045", label: "交易日" },
      { value: "2,868,954", label: "股票日记录", size: "22pt" },
      { value: "96.52%", label: "因子就绪率", color: C.teal },
    ], 174, 92);
    const years = inputs.coverage.by_year.map((row) => row.year);
    const ready = inputs.coverage.by_year.map((row) => row.factor_ready_rows / 10000);
    const missing = inputs.coverage.by_year.map((row) => (row.rows - row.factor_ready_rows) / 10000);
    addPanelHeading(slide, "股票日记录（万行）", 64, 286, 700);
    addBarChart(slide, {
      name: "Coverage by year",
      left: 64,
      top: 320,
      width: 700,
      height: 292,
      categories: years,
      series: [
        { name: "因子就绪", values: ready, fill: C.teal },
        { name: "缺因子", values: missing, fill: "#C9D2CE" },
      ],
      grouping: "stacked",
      yFormat: "0",
      legend: true,
      labels: false,
      gapWidth: 64,
    });
    addPanelHeading(slide, "数据质量检查", 810, 286, 406);
    const checks = [
      ["行业覆盖", "78 个"],
      ["重复主键", "0"],
      ["非法价格", "0"],
      ["日期范围", "2022-07-19 至 2026-11-10"],
      ["前复权", "是"],
    ];
    checks.forEach(([label, value], index) => {
      const y = 332 + index * 48;
      textbox(slide, {
        name: `Data check label ${index + 1}`,
        text: label,
        left: 810,
        top: y,
        width: 150,
        height: 30,
        fontSize: "12pt",
        color: C.muted,
      });
      textbox(slide, {
        name: `Data check value ${index + 1}`,
        text: value,
        left: 958,
        top: y,
        width: 258,
        height: 30,
        fontSize: "12pt",
        bold: true,
        color: index === 1 || index === 2 ? C.teal : C.ink,
        align: "right",
      });
      if (index < checks.length - 1) rule(slide, 810, y + 36, 406, "#E4E8E5", 1);
    });
    addFooter(slide, "来源：factor_coverage.json、coverage.json；2022 与 2026 为部分年度", 5);
    addNotes(slide, [
      "先讲总量，再讲按年份的因子就绪率。",
      "2022 的低覆盖是因为历史财务与公告数据只覆盖部分时期，不是把缺失值补成 0 来凑齐。",
      "提醒老师：这一年是不完整年度，不能直接与完整年度比较。",
    ], ["data/derived/RAW-20261110-225213-E359DC/factors/factor_coverage.json"]);
  }

  // 06 AI report
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 6, "05 / 文本研判与研究报告");
    addTitle(
      slide,
      "先写研究简报，再按固定规则判定证据方向",
      "报告负责解释证据，0/1 指示变量进入模型；连续评分不进入训练。",
    );
    const steps = [
      ["01", "数据包", "行情、财务、新闻与公告"],
      ["02", "研究简报", "把可见证据写成风险报告"],
      ["03", "三分类", "positive / negative / neutral"],
    ];
    steps.forEach(([number, title, detail], index) => {
      const x = 64 + index * 392;
      rect(slide, {
        name: `AI step ${index + 1}`,
        left: x,
        top: 174,
        width: 356,
        height: 58,
        fill: index === 2 ? C.goldPale : C.tealPale,
        line: index === 2 ? "#E7C99E" : "#C7E3DD",
      });
      textbox(slide, {
        name: `AI step number ${index + 1}`,
        text: number,
        left: x + 12,
        top: 186,
        width: 40,
        height: 28,
        fontSize: "11pt",
        bold: true,
        color: index === 2 ? C.gold : C.teal,
      });
      textbox(slide, {
        name: `AI step title ${index + 1}`,
        text: title,
        left: x + 54,
        top: 183,
        width: 100,
        height: 28,
        fontSize: "13pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `AI step detail ${index + 1}`,
        text: detail,
        left: x + 150,
        top: 182,
        width: 188,
        height: 36,
        fontSize: "10pt",
        color: C.muted,
        align: "right",
      });
    });
    rect(slide, {
      name: "AI report quote panel",
      left: 64,
      top: 254,
      width: 650,
      height: 380,
      fill: C.white,
      line: C.line,
    });
    textbox(slide, {
      name: "AI report ticker",
      text: "301020  密封科技  ·  2026-11-10  ·  证据不明确 0.90",
      left: 88,
      top: 278,
      width: 600,
      height: 30,
      fontSize: "13pt",
      bold: true,
      color: C.teal,
      valign: "middle",
    });
    textbox(slide, {
      name: "AI report excerpt",
      text: "截至 2026-11-10，收盘 21.65 元，当日上涨 5.87%，但 20 日收益为 -1.14%，20 日年化波动 59.12%，20 日均成交额仅 0.46 亿元。\n\n现有材料只支持交易层面的描述，不足以形成基本面判断；建议在取得公告与财务数据后再补充分析。",
      left: 88,
      top: 326,
      width: 596,
      height: 250,
      fontSize: "16pt",
      color: C.ink2,
      lineSpacing: 1.55,
    });
    textbox(slide, {
      name: "AI report footer note",
      text: "报告中的每个数字都来自 as_of 之前可见的数据",
      left: 88,
      top: 580,
      width: 580,
      height: 30,
      fontSize: "10.5pt",
      color: C.muted,
    });
    addPanelHeading(slide, "本次报告用到的指标", 752, 254, 464);
    const metricRows = [
      ["当日收益", "+5.87%", "短期价格变化"],
      ["20 日收益", "-1.14%", "一个月趋势"],
      ["20 日年化波动", "59.12%", "短期风险"],
      ["60 日最大回撤", "-11.78%", "区间下行"],
      ["20 日均成交额", "0.46 亿元", "流动性"],
      ["换手率", "3.48%", "交易活跃度"],
      ["证据判定", "证据不明确", "不产生文本研判偏置"],
    ];
    const table = slide.tables.add({
      rows: metricRows.length + 1,
      columns: 3,
      left: 752,
      top: 294,
      width: 464,
      height: 274,
      columnWidths: [150, 120, 194],
      values: [["指标", "数值", "衡量什么"], ...metricRows],
    });
    styleTable(table, {
      fontSize: "10pt",
      headerSize: "9.5pt",
      rowHeights: [30, ...Array(metricRows.length).fill(34)],
      aligns: ["left", "right", "left"],
    });
    rect(slide, {
      name: "AI report interpretation",
      left: 752,
      top: 590,
      width: 464,
      height: 54,
      fill: C.goldPale,
      line: "#E7C99E",
      text: "不用 0–100 分：报告固定，三分类更适合作为模型特征",
      fontSize: "11pt",
      color: "#8B5414",
      bold: true,
      align: "center",
    });
    addFooter(slide, "来源：reports/v2-final-run.json 中 sentiment.rows[301020]；不展示 API Key", 6);
    addNotes(slide, [
      "这一页展示真实报告节选，强调 AI 在材料不足时会明确说“不足以判断”。",
      "第一次调用生成报告，第二次调用只输出三分类和置信度，避免连续分数抖动。",
      "当前正式记录只有 248 条、71 只股票、12 个截面，全部报告都标注材料不足，因此有利证据为 0；不能把文本研判单独说成收益来源。",
    ], ["reports/v2-final-run.json", "v2/docs/final-model-validation.md"]);
  }

  // 07 Live demo
  {
    const slide = presentation.slides.add();
    addBackground(slide, C.dark);
    addTopBand(slide, 7, "现场演示 / 90 秒", true);
    textbox(slide, {
      name: "Title",
      text: "从快照到组合：现在打开网页",
      left: 64,
      top: 92,
      width: 1000,
      height: 64,
      fontSize: "34pt",
      bold: true,
      color: C.white,
      valign: "middle",
    });
    textbox(slide, {
      name: "Subtitle",
      text: "预跑结果已就绪，现场只操作页面，不重新跑数据",
      left: 64,
      top: 166,
      width: 900,
      height: 40,
      fontSize: "15pt",
      color: "#C4D4D0",
    });
    rect(slide, {
      name: "Demo URL box",
      left: 64,
      top: 240,
      width: 710,
      height: 88,
      fill: C.dark2,
      line: C.teal2,
      text: "http://127.0.0.1:8790/",
      fontSize: "27pt",
      color: "#D9F1EB",
      bold: true,
      align: "center",
    });
    textbox(slide, {
      name: "Demo hint",
      text: "如需重启：python run_server.py --port 8790",
      left: 64,
      top: 344,
      width: 680,
      height: 28,
      fontSize: "11pt",
      color: "#9DB5AF",
    });
    const demoItems = [
      ["01", "选择快照", "确认 2,983 只股票与 1,045 个交易日"],
      ["02", "看 AI 简报", "读指标、结论和信息缺口"],
      ["03", "看风险组合", "检查权重、手数与现金"],
      ["04", "看证据边界", "指出局限和可复现文件"],
    ];
    demoItems.forEach(([number, title, detail], index) => {
      const x = 64 + index * 290;
      rule(slide, x, 430, 248, "#34504A", 2);
      textbox(slide, {
        name: `Demo item number ${index + 1}`,
        text: number,
        left: x,
        top: 452,
        width: 42,
        height: 28,
        fontSize: "11pt",
        bold: true,
        color: C.teal2,
      });
      textbox(slide, {
        name: `Demo item title ${index + 1}`,
        text: title,
        left: x,
        top: 486,
        width: 248,
        height: 32,
        fontSize: "15pt",
        bold: true,
        color: C.white,
      });
      textbox(slide, {
        name: `Demo item detail ${index + 1}`,
        text: detail,
        left: x,
        top: 524,
        width: 248,
        height: 58,
        fontSize: "11pt",
        color: "#9DB5AF",
        lineSpacing: 1.25,
      });
    });
    textbox(slide, {
      name: "Demo close",
      text: "演示后回到 PPT，继续讲标签、模型和回测",
      left: 64,
      top: 620,
      width: 1000,
      height: 30,
      fontSize: "11pt",
      color: "#C4D4D0",
    });
    addFooter(slide, "现场演示地址：http://127.0.0.1:8790/", 7, true);
    addNotes(slide, [
      "页面演示控制在 90 秒内，点击快照、风险档、AI 简报、组合和局限即可。",
      "不要现场重新跑全量数据或完整训练，避免等待。",
      "演示完成后回到本页或下一页继续讲模型，不要在现场即兴改参数。",
    ], ["webapp / data_agent/static", "当前本地服务端口：8790"]);
  }

  // 08 Label
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 8, "06 / 标签问题");
    addTitle(
      slide,
      "先定义 20 日行业相对收益，再训练模型",
      "标签要可交易、可比较，并且不能把未来财报或未来新闻带进训练。",
    );
    rect(slide, {
      name: "Label formula surface",
      left: 64,
      top: 184,
      width: 690,
      height: 226,
      fill: C.white,
      line: C.line,
    });
    textbox(slide, {
      name: "Label formula",
      text: "r(i,t,20) = Close(i,t+20) / Close(i,t) − 1\n\n y(i,t) = r(i,t,20) − median r(j,t,20)\n              j ∈ Industry(i)",
      left: 92,
      top: 208,
      width: 630,
      height: 124,
      fontSize: "17pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.28,
    });
    textbox(slide, {
      name: "Label fallback",
      text: "行业成员少于 8 只时退回全市场中位数，避免把小组中位数当成稳定基准",
      left: 92,
      top: 346,
      width: 620,
      height: 34,
      fontSize: "11pt",
      color: C.muted,
    });
    rect(slide, {
      name: "No leakage surface",
      left: 790,
      top: 184,
      width: 426,
      height: 226,
      fill: C.tealPale,
      line: "#C7E3DD",
    });
    textbox(slide, {
      name: "No leakage title",
      text: "防泄漏纪律",
      left: 816,
      top: 206,
      width: 180,
      height: 30,
      fontSize: "15pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "No leakage formula",
      text: "label_end_date ≤ signal_date − 5 个交易日",
      left: 816,
      top: 256,
      width: 374,
      height: 54,
      fontSize: "14pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.2,
    });
    textbox(slide, {
      name: "No leakage explanation",
      text: "每行记录标签结束日；训练集只使用已经结束的标签。随机打乱被视为错误。",
      left: 816,
      top: 326,
      width: 366,
      height: 62,
      fontSize: "11pt",
      color: C.ink2,
      lineSpacing: 1.3,
    });
    const reasons = [
      ["月度频率", "20 日与月频调仓一致"],
      ["降低噪声", "比 5 日更少受微观波动影响"],
      ["保留窗口", "比 60 日有更多独立观察"],
    ];
    reasons.forEach(([title, detail], index) => {
      const x = 64 + index * 382;
      rule(slide, x, 458, 348, C.gold, 3);
      textbox(slide, {
        name: `Label reason ${index + 1}`,
        text: title,
        left: x,
        top: 480,
        width: 348,
        height: 30,
        fontSize: "15pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Label reason detail ${index + 1}`,
        text: detail,
        left: x,
        top: 518,
        width: 348,
        height: 50,
        fontSize: "12pt",
        color: C.muted,
        lineSpacing: 1.25,
      });
    });
    addFooter(slide, "来源：v2/research/labels.py；正式模型使用 20 日标签，5/60 日作为可选期限", 8);
    addNotes(slide, [
      "这里解释为什么选 20 日，不把它和数据量问题混在一起。",
      "公式由未来 20 日收益减去行业中位数得到。训练时要求标签结束日早于信号日并留出 5 个交易日缓冲。",
      "行业少于 8 只时退回全市场，避免小行业的中位数本身变成噪声。",
    ], ["v2/research/labels.py"]);
  }

  // 09 History and independent windows
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 9, "07 / 历史长度");
    addTitle(
      slide,
      "更长的历史提供独立窗口，也暴露失效区间",
      "独立窗口约为交易日数除以 20。重叠日样本不能当作独立证据。",
    );
    addPanelHeading(slide, "20 日独立窗口数量", 64, 184, 690);
    addBarChart(slide, {
      name: "Independent window history",
      left: 64,
      top: 218,
      width: 690,
      height: 350,
      categories: ["267 日", "619 日", "1,000 日", "2,500 日"],
      series: [{
        name: "理论独立窗口",
        values: [8, 23, 43, 133],
        fill: C.teal,
        points: [{ idx: 3, fill: C.gold }],
      }],
      direction: "column",
      legend: false,
      yFormat: "0",
      labels: true,
      gapWidth: 64,
    });
    textbox(slide, {
      name: "History chart note",
      text: "柱状图来自长历史实验。正式 5 万账户回测使用另一套快照。",
      left: 64,
      top: 578,
      width: 690,
      height: 28,
      fontSize: "10pt",
      color: C.muted,
    });
    addPanelHeading(slide, "两套数据不要混用", 790, 184, 426);
    const compare = [
      ["项目", "正式回测", "长历史实验"],
      ["股票数", "2,983", "997"],
      ["交易日", "1,045", "2,500"],
      ["20 日理论窗口", "47", "133"],
      ["实际非重叠测试", "26 个 IC 日期", "未用于本次回测"],
      ["用途", "5 万账户结果", "模型与特征压力测试"],
    ];
    const table = slide.tables.add({
      rows: compare.length,
      columns: 3,
      left: 790,
      top: 224,
      width: 426,
      height: 300,
      columnWidths: [136, 132, 158],
      values: compare,
    });
    styleTable(table, {
      fontSize: "9.5pt",
      headerSize: "9pt",
      rowHeights: [38, 40, 40, 44, 64, 60],
      aligns: ["left", "left", "left"],
    });
    rect(slide, {
      name: "History warning",
      left: 790,
      top: 546,
      width: 426,
      height: 80,
      fill: C.goldPale,
      line: "#E7C99E",
    });
    textbox(slide, {
      name: "History warning text",
      text: "报告中的 43.68% 来自 1,045 日正式快照；2,500 日实验不是同一组收益数字。",
      left: 812,
      top: 560,
      width: 382,
      height: 52,
      fontSize: "11pt",
      bold: true,
      color: "#8B5414",
      lineSpacing: 1.25,
    });
    addFooter(slide, "来源：v2/docs/reports/02-construction-process.md；reports/v2-final-run.json", 9);
    addNotes(slide, [
      "这一页专门防止把 2,500 日实验和当前 1,045 日正式快照混在一起。",
      "理论窗口是交易日除以 20，实际非重叠 IC 日期受数据起止和训练切分影响，所以是 26 个。",
      "长历史实验用于特征和模型压力测试，正式 5 万账户回测报告的是另一套数据。",
    ], ["v2/docs/reports/02-construction-process.md", "reports/v2-final-run.json"]);
  }

  // 10 Factors
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 10, "08 / 因子特征");
    addTitle(
      slide,
      "26 个特征分成六组，核心因子覆盖保持在高位",
      "24 个价量与财务因子进入主模型，文本研判只占 2 个稀疏示性变量。",
    );
    const factorTableRows = [
      ["因子组", "数量", "字段"],
      ["价值 Value", "5", "ep_ttm, bp_ttm, sp_ttm, cfp_ttm, div_yield"],
      ["质量 Quality", "5", "roe_ttm, roa_ttm, gross_margin, net_margin, ocf_ni_ratio"],
      ["成长 Growth", "2", "ni_growth_q, rev_growth_q"],
      ["量价与流动性", "10", "momentum_20/60, volatility_20/60, max_drawdown_60, amount_ratio_5_20, amihud_20, gap_open_5, industry_relative_momentum_20, residual_vol_20"],
      ["风险中性", "2", "leverage, residual_vol"],
      ["文本研判", "2", "llm_positive, llm_negative"],
    ];
    const factorTable = slide.tables.add({
      rows: factorTableRows.length,
      columns: 3,
      left: 64,
      top: 188,
      width: 746,
      height: 332,
      columnWidths: [150, 64, 532],
      values: factorTableRows,
    });
    styleTable(factorTable, {
      fontSize: "8.5pt",
      headerSize: "8.5pt",
      rowHeights: [34, 44, 44, 40, 88, 40, 40],
      aligns: ["left", "right", "left"],
    });
    textbox(slide, {
      name: "Factor normalization note",
      text: "建模前逐截面缩尾、标准化，并对行业与 ln(成交额) 做中性化；文本研判两列保持 0/1 原始语义。",
      left: 64,
      top: 538,
      width: 746,
      height: 54,
      fontSize: "11pt",
      color: C.muted,
      lineSpacing: 1.35,
    });
    addPanelHeading(slide, "核心因子覆盖率中位数", 842, 188, 374);
    const groupNames = ["价值", "质量", "成长", "量价", "风险中性"];
    const groupValues = ["value", "quality", "growth", "price", "risk"].map((name) => factorCoverageGroup(name, inputs.coverage) * 100);
    addBarChart(slide, {
      name: "Factor group coverage",
      left: 842,
      top: 222,
      width: 374,
      height: 276,
      categories: groupNames,
      series: [{
        name: "覆盖率",
        values: groupValues,
        fill: C.teal,
      }],
      direction: "bar",
      legend: false,
      yFormat: "0.0",
      yMin: 90,
      yMax: 100,
      labels: true,
      gapWidth: 46,
    });
    rect(slide, {
      name: "AI coverage callout",
      left: 842,
      top: 514,
      width: 374,
      height: 88,
      fill: C.goldPale,
      line: "#E7C99E",
    });
    textbox(slide, {
      name: "AI coverage callout text",
      text: "文本研判最新截面覆盖 71 / 2,983 = 2.38%\n全历史非零文本证据单元格约 0.049%",
      left: 862,
      top: 528,
      width: 334,
      height: 58,
      fontSize: "11pt",
      bold: true,
      color: "#8B5414",
      lineSpacing: 1.3,
    });
    addFooter(slide, "来源：factor_coverage.json；reports/v2-final-run.json；factor_coverage.csv", 10);
    addNotes(slide, [
      "因子页先讲语义，再讲覆盖。不要逐个念字段名。",
      "前 24 个核心因子覆盖大多在 97.9% 到 100%。文本研判两列很稀疏，覆盖不足是后面局限页的重要证据。",
      "量价与流动性这一组共 10 个字段，避免在表里把中文名逐个展开导致页面拥挤。",
    ], ["data/derived/RAW-20261110-225213-E359DC/factors/factor_coverage.json"]);
  }

  // 11 Variable selection and course methods
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 11, "09 / 变量选择");
    addTitle(
      slide,
      "变量选择不是每次聚类，而是固定可解释的白名单",
      "41 个候选字段筛到 26 个特征，处理顺序与课程里的数据挖掘流程一致。",
    );
    const pipeline = [
      ["01", "清洗", "缺失值不补造；\n3σ 缩尾"],
      ["02", "标准化", "逐截面 z-score；\n统一量纲"],
      ["03", "中性化", "行业 + ln(成交额)；\n取回归残差"],
      ["04", "选择", "24 个白名单；\n2 个 AI 示性变量"],
      ["05", "验证", "walk-forward；\n禁止随机切分"],
    ];
    pipeline.forEach(([number, title, detail], index) => {
      const x = 64 + index * 228;
      rect(slide, {
        name: `Variable pipeline ${index + 1}`,
        left: x,
        top: 188,
        width: 204,
        height: 148,
        fill: index === 4 ? C.tealPale : C.white,
        line: index === 4 ? "#C7E3DD" : C.line,
      });
      textbox(slide, {
        name: `Variable pipeline number ${index + 1}`,
        text: number,
        left: x + 14,
        top: 202,
        width: 36,
        height: 24,
        fontSize: "10.5pt",
        bold: true,
        color: C.teal,
      });
      textbox(slide, {
        name: `Variable pipeline title ${index + 1}`,
        text: title,
        left: x + 14,
        top: 232,
        width: 168,
        height: 32,
        fontSize: "15pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Variable pipeline detail ${index + 1}`,
        text: detail,
        left: x + 14,
        top: 276,
        width: 164,
        height: 46,
        fontSize: "10.5pt",
        color: C.muted,
        lineSpacing: 1.35,
      });
    });
    rect(slide, {
      name: "Variable decision callout",
      left: 64,
      top: 374,
      width: 690,
      height: 134,
      fill: C.goldPale,
      line: "#E7C99E",
    });
    textbox(slide, {
      name: "Variable decision heading",
      text: "为什么不再做“每轮聚类选特征”",
      left: 88,
      top: 394,
      width: 420,
      height: 30,
      fontSize: "15pt",
      bold: true,
      color: "#8B5414",
    });
    textbox(slide, {
      name: "Variable decision detail",
      text: "换一份快照，聚类选出来的特征会变，变量选择本身就会变成过拟合；固定白名单更容易跨快照比较，也能在答辩时解释每一个变量。",
      left: 88,
      top: 434,
      width: 624,
      height: 54,
      fontSize: "12pt",
      color: C.ink2,
      lineSpacing: 1.35,
    });
    addPanelHeading(slide, "课程方法对应", 800, 374, 416);
    const course = [
      ["数据清洗", "缺失、极值、重复主键"],
      ["特征工程", "量价、财务、文本分类"],
      ["变量选择", "白名单与消融对照"],
      ["模型训练", "集成树与分位数损失"],
      ["模型评估", "IC、覆盖率、时间切分"],
    ];
    course.forEach(([title, detail], index) => {
      const y = 414 + index * 43;
      textbox(slide, {
        name: `Course method ${index + 1}`,
        text: title,
        left: 800,
        top: y,
        width: 150,
        height: 28,
        fontSize: "12pt",
        bold: true,
        color: C.teal,
      });
      textbox(slide, {
        name: `Course method detail ${index + 1}`,
        text: detail,
        left: 952,
        top: y,
        width: 264,
        height: 28,
        fontSize: "10.5pt",
        color: C.muted,
        align: "right",
      });
    });
    textbox(slide, {
      name: "Variable conclusion",
      text: "白名单的价值是稳定与可解释，而非更高的 IC",
      left: 64,
      top: 548,
      width: 1152,
      height: 42,
      fontSize: "15pt",
      bold: true,
      color: C.ink,
      valign: "middle",
    });
    addFooter(slide, "来源：v2/research/features.py、pipeline.py；compare: v2/docs/model-report.md", 11);
    addNotes(slide, [
      "这一段按真实处理顺序讲：先清洗和标准化，再做行业与规模中性化，最后进入固定白名单。",
      "老师如果问为什么不用聚类，回答“每次换快照选出来的变量会变，选择本身也会过拟合”。",
      "把课程里的缺失值、特征工程、变量选择、集成学习和时间序列验证串起来。",
    ], ["v2/research/features.py", "v2/research/pipeline.py", "v2/docs/model-report.md"]);
  }

  // 12 Final model formula
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 12, "10 / 最终模型");
    addTitle(
      slide,
      "模型输出三档收益分布，最终得分再做风格中性化",
      "LightGBM 分位数回归给出 P10/P50/P90，排序分数由 P50 收缩后生成。",
    );
    const modelSteps = [
      ["26 个特征", "截面标准化与中性化"],
      ["3 个分位点", "P10 / P50 / P90"],
      ["3 折滚动", "walk-forward 训练"],
      ["最终得分", "收缩、中性化、文本研判偏置"],
    ];
    modelSteps.forEach(([title, detail], index) => {
      const x = 64 + index * 286;
      rect(slide, {
        name: `Model step ${index + 1}`,
        left: x,
        top: 184,
        width: 260,
        height: 82,
        fill: index === 3 ? C.goldPale : C.tealPale,
        line: index === 3 ? "#E7C99E" : "#C7E3DD",
      });
      textbox(slide, {
        name: `Model step title ${index + 1}`,
        text: title,
        left: x + 16,
        top: 202,
        width: 228,
        height: 28,
        fontSize: "14pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Model step detail ${index + 1}`,
        text: detail,
        left: x + 16,
        top: 232,
        width: 224,
        height: 22,
        fontSize: "10pt",
        color: C.muted,
      });
    });
    rect(slide, {
      name: "Quantile loss surface",
      left: 64,
      top: 312,
      width: 382,
      height: 250,
      fill: C.white,
      line: C.line,
    });
    textbox(slide, {
      name: "Quantile loss heading",
      text: "分位数损失",
      left: 88,
      top: 332,
      width: 300,
      height: 30,
      fontSize: "15pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "Quantile loss formula",
      text: "min_f  Σ  ρτ ( yi − f(xi) )\nτ ∈ {0.10, 0.50, 0.90}",
      left: 88,
      top: 382,
      width: 316,
      height: 90,
      fontSize: "18pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.45,
    });
    textbox(slide, {
      name: "Quantile loss note",
      text: "P10 用来描述下行尾部，P90 用来描述上行尾部，P50 用于排序。",
      left: 88,
      top: 496,
      width: 302,
      height: 42,
      fontSize: "10.5pt",
      color: C.muted,
      lineSpacing: 1.35,
    });
    rect(slide, {
      name: "Final score surface",
      left: 478,
      top: 312,
      width: 738,
      height: 250,
      fill: C.tealPale,
      line: "#C7E3DD",
    });
    textbox(slide, {
      name: "Final score heading",
      text: "最终排序得分",
      left: 504,
      top: 332,
      width: 300,
      height: 30,
      fontSize: "15pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "Final score formula",
      text: "score_i = Residual_{Beta, Size, Industry}(\n  0.35·P50_i + 0.65·μ )\n  + 1.5%·1[positive] − 1.5%·1[negative]",
      left: 504,
      top: 380,
      width: 682,
      height: 118,
      fontSize: "18pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.38,
    });
    textbox(slide, {
      name: "Final score note",
      text: "μ 为当日截面均值；有利与风险证据只加对称偏置，证据不明确或缺失为 0。元模型当前关闭。",
      left: 504,
      top: 510,
      width: 668,
      height: 34,
      fontSize: "10.5pt",
      color: C.muted,
    });
    const params = [
      ["训练行数", "2,597,004"],
      ["特征数", "26"],
      ["学习率", "0.05"],
      ["叶子数", "15"],
      ["树数量", "300"],
      ["量化模型", "LightGBM"],
    ];
    addKpis(slide, params.map(([label, value]) => ({ value, label })), 586, 66);
    addFooter(slide, "来源：v2/research/primary.py、pipeline.py、style.py；正式模型 qg-v2/lightgbm/20d/26f", 12);
    addNotes(slide, [
      "这一页是模型主体，不要把损失函数和得分公式混成一个公式。",
      "先训练三个分位点，再用 P50 构造排序得分。得分先向截面均值收缩，再剥离 Beta、市值与行业，最后叠加 AI 三分类偏置。",
      "模型当前是 LightGBM 分位数回归，元模型关闭，不额外声称有门控增益。",
    ], ["v2/research/primary.py", "v2/research/pipeline.py", "v2/research/style.py"]);
  }

  // 13 Validation and calibration
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 13, "11 / 验证与校准");
    addTitle(
      slide,
      "排序信号有统计信息，预测区间需要校准",
      "三折 walk-forward，训练只用已结束标签，预测只发生在截止日之后。",
    );
    addKpis(slide, [
      { value: "0.0814", label: "Rank IC" },
      { value: "1.89", label: "IC IR" },
      { value: "69.88%", label: "IC 胜率" },
      { value: "0.0818", label: "非重叠 IC", color: C.teal },
    ], 174, 88);
    addPanelHeading(slide, "各折训练与预测区间", 64, 284, 560);
    const folds = inputs.run.metrics.folds.map((fold) => [
      fold.label,
      fold.start,
      fold.end,
      fold.train_rows.toLocaleString("en-US"),
    ]);
    const foldTable = slide.tables.add({
      rows: folds.length + 1,
      columns: 4,
      left: 64,
      top: 320,
      width: 560,
      height: 204,
      columnWidths: [88, 132, 132, 208],
      values: [["折", "预测起点", "预测终点", "训练行数"], ...folds],
    });
    styleTable(foldTable, {
      fontSize: "10pt",
      headerSize: "9.5pt",
      rowHeights: [32, 52, 52, 52],
      aligns: ["left", "left", "left", "right"],
    });
    textbox(slide, {
      name: "Validation caveat",
      text: "正式数据理论上有 47 个 20 日独立窗口；实际非重叠 IC 测试日期为 26 个。",
      left: 64,
      top: 548,
      width: 560,
      height: 48,
      fontSize: "11pt",
      color: C.muted,
      lineSpacing: 1.3,
    });
    addPanelHeading(slide, "区间突破率（目标 10%）", 682, 284, 534);
    const breachChart = addBarChart(slide, {
      name: "Calibration breach rates",
      left: 682,
      top: 320,
      width: 534,
      height: 278,
      categories: ["P10 未校准", "P10 ACI", "P90 未校准", "P90 ACI"],
      series: [{
        name: "突破率",
        values: [13.34, 10.19, 14.29, 10.04],
        fill: C.teal,
        points: [
          { idx: 0, fill: "#C9D2CE" },
          { idx: 1, fill: C.teal },
          { idx: 2, fill: "#C9D2CE" },
          { idx: 3, fill: C.teal },
        ],
      }],
      yFormat: "0.0",
      yMin: 0,
      yMax: 18,
      labels: true,
      legend: false,
      gapWidth: 58,
    });
    breachChart.yAxis.title = { text: "%", textStyle: { typeface: FONT, fontSize: "9pt", color: C.muted } };
    textbox(slide, {
      name: "Calibration note",
      text: "未校准时 P10/P90 突破率高于名义 10%；自适应保形把样本外突破率拉回约 10%。",
      left: 682,
      top: 602,
      width: 534,
      height: 34,
      fontSize: "10pt",
      color: C.muted,
      lineSpacing: 1.25,
    });
    addFooter(slide, "来源：reports/v2-final-run.json metrics；P10/P90 为原始覆盖率，ACI 为因果 holdout", 13);
    addNotes(slide, [
      "先讲 Rank IC 和 IC IR，再讲区间校准。不要把 IC 0.08 说成收益率。",
      "三折 walk-forward 是时间序列验证，不能随机打乱。校准目标是把 P10/P90 的突破率拉回约 10%。",
      "26 个实际非重叠 IC 日期和 47 个理论窗口要分开说。",
    ], ["reports/v2-final-run.json", "v2/research/primary.py"]);
  }

  // 14 Portfolio method choice
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 14, "12 / 组合取舍");
    addTitle(
      slide,
      "弱信号下，简单排序比 CVaR 优化更稳定",
      "优化器会把估计误差当成机会放大。最终组合采用排序、逆波动和风险预算。",
    );
    addPanelHeading(slide, "1000 日快照的夏普区间", 64, 184, 590);
    const axisLeft = 170;
    const axisRight = 600;
    const scale = (value) => axisLeft + (value / 2.0) * (axisRight - axisLeft);
    const ranges = [
      { label: "CVaR 线性规划", low: 0.09, high: 1.0, color: "#AEB9B5", y: 286 },
      { label: "排序 + 逆波动", low: 1.47, high: 1.72, color: C.teal, y: 366 },
    ];
    [0, 0.5, 1.0, 1.5, 2.0].forEach((tick) => {
      const x = scale(tick);
      rule(slide, x, 246, 1, C.line, 1);
      textbox(slide, {
        name: `Sharpe tick ${tick}`,
        text: tick.toFixed(1),
        left: x - 20,
        top: 218,
        width: 40,
        height: 22,
        fontSize: "9pt",
        color: C.muted,
        align: "center",
      });
    });
    ranges.forEach((item, index) => {
      textbox(slide, {
        name: `Sharpe range label ${index + 1}`,
        text: item.label,
        left: 64,
        top: item.y - 16,
        width: 120,
        height: 30,
        fontSize: "12pt",
        bold: true,
        color: C.ink,
      });
      rule(slide, scale(item.low), item.y, scale(item.high) - scale(item.low), item.color, 12);
      rect(slide, {
        name: `Sharpe range low ${index + 1}`,
        left: scale(item.low) - 7,
        top: item.y - 7,
        width: 14,
        height: 26,
        fill: item.color,
        line: item.color,
      });
      rect(slide, {
        name: `Sharpe range high ${index + 1}`,
        left: scale(item.high) - 7,
        top: item.y - 7,
        width: 14,
        height: 26,
        fill: item.color,
        line: item.color,
      });
      textbox(slide, {
        name: `Sharpe low value ${index + 1}`,
        text: item.low.toFixed(2),
        left: scale(item.low) - 30,
        top: item.y - 48,
        width: 60,
        height: 24,
        fontSize: "10pt",
        bold: true,
        color: item.color,
        align: "center",
      });
      textbox(slide, {
        name: `Sharpe high value ${index + 1}`,
        text: item.high.toFixed(2),
        left: scale(item.high) - 30,
        top: item.y - 48,
        width: 60,
        height: 24,
        fontSize: "10pt",
        bold: true,
        color: item.color,
        align: "center",
      });
    });
    rect(slide, {
      name: "Optimizer risk note",
      left: 64,
      top: 444,
      width: 590,
      height: 118,
      fill: C.goldPale,
      line: "#E7C99E",
    });
    textbox(slide, {
      name: "Optimizer risk text",
      text: "IC 只有 0.05–0.08 时，协方差和预期收益的估计误差会被优化器放大；还会因波动目标留下过多现金。",
      left: 88,
      top: 462,
      width: 542,
      height: 72,
      fontSize: "12pt",
      color: "#8B5414",
      lineSpacing: 1.35,
    });
    addPanelHeading(slide, "最终组合规则", 708, 184, 508);
    const portfolioSteps = [
      ["01", "读入分数", "P50 收缩、风格中性化、文本研判偏置"],
      ["02", "排序选股", "按目标持仓数截取，带换手缓冲"],
      ["03", "逆波动加权", "同组内波动越低，权重越高"],
      ["04", "风险预算", "波动目标、单票与行业上限、CVaR 约束"],
      ["05", "执行约束", "100 股整手、最低佣金、现金检查"],
    ];
    portfolioSteps.forEach(([number, title, detail], index) => {
      const y = 222 + index * 64;
      textbox(slide, {
        name: `Portfolio step number ${index + 1}`,
        text: number,
        left: 708,
        top: y,
        width: 38,
        height: 28,
        fontSize: "10.5pt",
        bold: true,
        color: C.teal,
      });
      textbox(slide, {
        name: `Portfolio step title ${index + 1}`,
        text: title,
        left: 754,
        top: y - 2,
        width: 160,
        height: 28,
        fontSize: "13pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Portfolio step detail ${index + 1}`,
        text: detail,
        left: 916,
        top: y - 2,
        width: 300,
        height: 36,
        fontSize: "10.5pt",
        color: C.muted,
        lineSpacing: 1.25,
      });
      rule(slide, 708, y + 44, 508, "#E4E8E5", 1);
    });
    addFooter(slide, "来源：v2/research/portfolio.py；夏普区间来自 1000 日快照对照，非 5 万账户最终回测", 14);
    addNotes(slide, [
      "先讲为什么放弃线性规划，再讲现在怎么组合。",
      "CVaR 仍是风险约束语言，但最终求解不用 LP；排序加逆波动更适合当前 IC 强度。",
      "1000 日快照的夏普区间和 5 万账户回测是两组证据，不要混为一谈。",
    ], ["v2/research/portfolio.py", "v2/docs/model-report.md"]);
  }

  // 15 Risk ladder
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 15, "13 / 风险阶梯");
    addTitle(
      slide,
      "5 万账户先受整手约束，再比较四档风险",
      "同样八只股票，风险档位改变仓位与现金比例。回测区间 2023-01-31 至 2026-11-10。",
    );
    const tableRows = inputs.backtest.table.map((row) => [
      row.risk.toFixed(1),
      row.tier,
      pct(row.annual_return, 2),
      pct(row.annual_volatility, 2),
      row.sharpe.toFixed(2),
      pct(row.max_drawdown, 2),
      pct(row.excess_annual_return, 2),
    ]);
    const riskTable = slide.tables.add({
      rows: tableRows.length + 1,
      columns: 7,
      left: 64,
      top: 190,
      width: 732,
      height: 250,
      columnWidths: [72, 72, 118, 118, 88, 132, 132],
      values: [["风险档", "名称", "年化", "年化波动", "Sharpe", "最大回撤", "超额年化"], ...tableRows],
    });
    styleTable(riskTable, {
      fontSize: "10pt",
      headerSize: "9.5pt",
      rowHeights: [34, 54, 54, 54, 54],
      aligns: ["center", "left", "right", "right", "right", "right", "right"],
    });
    riskTable.cells.block({ row: 3, column: 0, rowCount: 1, columnCount: 7 }).fill = C.goldPale;
    riskTable.cells.block({ row: 3, column: 0, rowCount: 1, columnCount: 7 }).textStyle.bold = true;
    riskTable.cells.block({ row: 3, column: 0, rowCount: 1, columnCount: 7 }).textStyle.color = "#7A4B16";
    textbox(slide, {
      name: "Risk table note",
      text: "8.5 档是历史表现最高的档位，不代表未来最优；10 档提高风险偏好后收益反而下降。",
      left: 64,
      top: 458,
      width: 732,
      height: 48,
      fontSize: "10.5pt",
      color: C.muted,
      lineSpacing: 1.3,
    });
    addPanelHeading(slide, "年化收益与最大回撤", 830, 190, 386);
    const btChart = addBarChart(slide, {
      name: "Risk ladder returns and drawdowns",
      left: 830,
      top: 226,
      width: 386,
      height: 330,
      categories: inputs.backtest.table.map((row) => row.risk.toFixed(1)),
      series: [
        {
          name: "年化收益",
          values: inputs.backtest.table.map((row) => row.annual_return * 100),
          fill: C.teal,
        },
        {
          name: "最大回撤",
          values: inputs.backtest.table.map((row) => row.max_drawdown * 100),
          fill: "#B9C4BF",
        },
      ],
      yFormat: "0",
      yMin: -40,
      yMax: 50,
      labels: false,
      legend: true,
      gapWidth: 58,
    });
    btChart.yAxis.title = { text: "%", textStyle: { typeface: FONT, fontSize: "9pt", color: C.muted } };
    textbox(slide, {
      name: "Risk ladder callout",
      text: "43.68% 是历史样本外模拟，最大回撤仍有 -29.23%",
      left: 830,
      top: 570,
      width: 386,
      height: 44,
      fontSize: "12pt",
      bold: true,
      color: C.gold,
      align: "center",
    });
    addFooter(slide, "来源：reports/v2-final-backtest-lots-50k.json；46 次月度调仓，整手与费用已计入", 15);
    addNotes(slide, [
      "这四档都是 8 只股票的排序组合，风险档位不同主要体现为仓位与现金比例。",
      "8.5 档年化最高，但 10 档收益反而更低，说明提高风险偏好不保证收益单调。",
      "不要把 43.68% 说成可实现收益，也不要把 10 档当成更激进的必然选择。",
    ], ["reports/v2-final-backtest-lots-50k.json"]);
  }

  // 16 Equity curve
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 16, "14 / 回测结果");
    addTitle(
      slide,
      "8.5 档的收益来自少数强势阶段，回撤也同样明显",
      "46 次月度调仓，100 股整手、最低 5 元佣金、印花税、过户费与滑点计入。",
    );
    const quarters = quarterSeries(inputs.backtest.curves["rank_R8.5"]);
    addPanelHeading(slide, "8.5 档净值（季度末）", 64, 184, 700);
    addLineChart(slide, {
      name: "Equity curve quarterly",
      left: 64,
      top: 222,
      width: 700,
      height: 336,
      categories: quarters.map(([label]) => label.replace(" Q", "Q")),
      series: [{
        name: "净值",
        values: quarters.map(([, value]) => value),
        line: { style: "solid", fill: C.teal, width: 3 },
        marker: { symbol: "circle", size: 4, fill: C.teal },
      }],
      yFormat: "0.0x",
      yMin: 0.8,
      yMax: 2.4,
    });
    textbox(slide, {
      name: "Equity curve note",
      text: "净值按整手成交与费用后计算；曲线为历史模拟，不代表未来路径。",
      left: 64,
      top: 568,
      width: 700,
      height: 30,
      fontSize: "10pt",
      color: C.muted,
    });
    addPanelHeading(slide, "逐年收益", 810, 184, 406);
    const yearly = [
      ["2023", 16.19],
      ["2024", 35.53],
      ["2025", 72.0],
      ["2026 YTD", 45.04],
    ];
    const yearlyChart = addBarChart(slide, {
      name: "Annual returns R8.5",
      left: 810,
      top: 222,
      width: 406,
      height: 280,
      categories: yearly.map(([year]) => year),
      series: [{
        name: "收益",
        values: yearly.map(([, value]) => value),
        fill: C.teal,
        points: [{ idx: 2, fill: C.gold }],
      }],
      yFormat: "0",
      yMin: 0,
      yMax: 80,
      labels: true,
      legend: false,
      gapWidth: 58,
    });
    yearlyChart.yAxis.title = { text: "%", textStyle: { typeface: FONT, fontSize: "9pt", color: C.muted } };
    addKpis(slide, [
      { value: "34 / 46", label: "正收益月份" },
      { value: "5.35x", label: "年化换手" },
      { value: "1.30%", label: "年化成本拖累" },
    ], 526, 78);
    textbox(slide, {
      name: "Yearly note",
      text: "2026 截至 11-10；2025 年的强势表现对总结果影响很大",
      left: 810,
      top: 612,
      width: 406,
      height: 28,
      fontSize: "9.5pt",
      color: C.muted,
      align: "center",
    });
    addFooter(slide, "来源：reports/v2-final-backtest-lots-50k.json；逐年收益见 final-model-validation.md", 16);
    addNotes(slide, [
      "先看净值曲线，再看逐年收益。2025 年的 72% 对总年化贡献很大。",
      "34/46 个月为正，不代表每个月都赚钱；最大回撤约 29.2% 必须和收益一起说。",
      "2026 是截至 11 月 10 日的年内收益，不是完整年度。",
    ], ["reports/v2-final-backtest-lots-50k.json", "v2/docs/final-model-validation.md"]);
  }

  // 17 Cost trade-off
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 17, "15 / 产品经济性");
    addTitle(
      slide,
      "单户产品经济性：规模不单调，按闸门放量",
      "15% 成本覆盖与 35% 最大回撤为内部上线门槛；收益均为历史样本外模拟。",
    );
    const costBlocks = [
      {
        number: "5 万",
        label: "最匹配的小资金试点",
        detail: "成本覆盖 7.39%，历史最大回撤 29.23%，建议先跑 6 个月。",
        color: C.teal,
        width: 280,
      },
      {
        number: "1–3 万",
        label: "只做纸面验证",
        detail: "成本覆盖 21.2%–23.6%；3 万档历史回撤 40.61%。",
        color: C.gold,
        width: 330,
      },
      {
        number: "10–100 万",
        label: "逐级验证，不自动放量",
        detail: "成本覆盖约 10.5%–12.1%，容量与冲击成本仍未实测。",
        color: C.blue,
        width: 340,
      },
    ];
    let x = 64;
    costBlocks.forEach((item, index) => {
      rect(slide, {
        name: `Cost block ${index + 1}`,
        left: x,
        top: 190,
        width: item.width,
        height: 172,
        fill: C.white,
        line: C.line,
      });
      textbox(slide, {
        name: `Cost number ${index + 1}`,
        text: item.number,
        left: x + 20,
        top: 210,
        width: item.width - 40,
        height: 50,
        fontSize: "24pt",
        bold: true,
        color: item.color,
      });
      textbox(slide, {
        name: `Cost label ${index + 1}`,
        text: item.label,
        left: x + 20,
        top: 264,
        width: item.width - 40,
        height: 30,
        fontSize: "13pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Cost detail ${index + 1}`,
        text: item.detail,
        left: x + 20,
        top: 300,
        width: item.width - 40,
        height: 44,
        fontSize: "10pt",
        color: C.muted,
        lineSpacing: 1.25,
      });
      x += item.width + 24;
    });
    addPanelHeading(slide, "六档资金规模如何决策", 64, 410, 560);
    const costTableRows = [
      ["1 万", "21.22%", "P0 纸面"],
      ["3 万", "23.63% · 回撤 40.6%", "P0 纸面"],
      ["5 万", "7.39% · 回撤 29.2%", "P1 试点"],
      ["10 万", "11.54% · 回撤 34.2%", "P2 扩仓验证"],
      ["30 万", "10.49% · 回撤 30.6%", "P2 扩仓验证"],
      ["100 万", "12.05% · 回撤 33.0%", "P3 容量测试"],
    ];
    const costTable = slide.tables.add({
      rows: costTableRows.length + 1,
      columns: 3,
      left: 64,
      top: 450,
      width: 560,
      height: 226,
      columnWidths: [110, 270, 180],
      values: [["资金", "成本覆盖 / 回撤", "产品动作"], ...costTableRows],
    });
    styleTable(costTable, {
      fontSize: "10pt",
      headerSize: "9.5pt",
      rowHeights: [30, 28, 28, 28, 28, 28, 28],
      aligns: ["left", "right", "right"],
    });
    rect(slide, {
      name: "Cost conclusion",
      left: 670,
      top: 410,
      width: 546,
      height: 204,
      fill: C.tealPale,
      line: "#C7E3DD",
    });
    textbox(slide, {
      name: "Cost conclusion title",
      text: "结论",
      left: 696,
      top: 434,
      width: 120,
      height: 32,
      fontSize: "16pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "Cost conclusion text",
      text: "成本覆盖与回撤必须同时过关，才进入下一阶段。\n\n5 万是当前最匹配的试点；10–30 万做规模验证；100 万先做容量测试。资金越大，不保证收益越高。",
      left: 696,
      top: 480,
      width: 486,
      height: 104,
      fontSize: "12pt",
      color: C.ink2,
      lineSpacing: 1.4,
    });
    addFooter(slide, "来源：reports/cost-benefit.json · product_planning；历史样本外模拟", 17);
    addNotes(slide, [
      "这一页按产品落地来讲：先看单账户能否覆盖成本，再看回撤是否可承受，最后决定停在哪一阶段。",
      "1–3 万未过 15% 成本线，且 3 万回撤 40.6%，只做纸面；5 万成本 7.39%、回撤 29.2%，进入 6 个月试点。",
      "10–30 万可做规模验证，100 万必须先过容量测试；15% 与 35% 是内部治理门槛，不是收益保证。",
    ], ["reports/cost-benefit.json", "v2/docs/reports/06-cost-benefit-evaluation.md"]);
  }

  // 18 Limitations
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 18, "16 / 局限与不足");
    addTitle(
      slide,
      "局限与不足",
      "结果能支持课程研究，但还不足以被称为稳定 Alpha 或实盘系统。",
    );
    const limitations = [
      ["幸存者偏差", "股票池取自抓取时点的存活股票，退市股缺失，绝对收益偏乐观。"],
      ["行业映射", "使用当前行业分类回填历史，早期分类可能有轻微前视偏差。"],
      ["文本研判", "最新截面覆盖 2.38%，历史报告全部标注材料不足，有利证据为 0，不能当成独立收益来源。"],
      ["执行模型", "未完整模拟涨跌停排队、停牌、盘中冲击和大资金容量，滑点为估算。"],
      ["长区间压力", "10 年弱化配置下排序组合年化 9.5% / 19.1%，等权基准 28.1%，不能宣称稳定 Alpha。"],
    ];
    limitations.forEach(([title, detail], index) => {
      const y = 184 + index * 80;
      const number = String(index + 1).padStart(2, "0");
      textbox(slide, {
        name: `Limitation number ${index + 1}`,
        text: number,
        left: 64,
        top: y + 4,
        width: 40,
        height: 28,
        fontSize: "10.5pt",
        bold: true,
        color: C.red,
      });
      textbox(slide, {
        name: `Limitation title ${index + 1}`,
        text: title,
        left: 112,
        top: y,
        width: 180,
        height: 30,
        fontSize: "15pt",
        bold: true,
        color: C.ink,
      });
      textbox(slide, {
        name: `Limitation detail ${index + 1}`,
        text: detail,
        left: 306,
        top: y,
        width: 900,
        height: 44,
        fontSize: "12pt",
        color: C.ink2,
        lineSpacing: 1.3,
      });
      if (index < limitations.length - 1) rule(slide, 112, y + 60, 1094, C.line, 1);
    });
    rect(slide, {
      name: "Limitations takeaway",
      left: 64,
      top: 596,
      width: 1152,
      height: 52,
      fill: C.redPale,
      line: "#EBC7C3",
    });
    textbox(slide, {
      name: "Limitations takeaway text",
      text: "这套工具的正确定位是研究、复盘与风险预算，不是自动下单系统",
      left: 88,
      top: 608,
      width: 1104,
      height: 28,
      fontSize: "15pt",
      bold: true,
      color: C.red,
      align: "center",
      valign: "middle",
    });
    addFooter(slide, "来源：v2/docs/final-model-validation.md、v2/docs/model-report.md", 18);
    addNotes(slide, [
      "局限页不要弱化，老师更看重能否说清楚边界。",
      "重点说幸存者偏差、AI 覆盖低、交易执行近似和 10 年压力测试没有跑赢等权。",
      "结论不是“不能做研究”，而是“不能把当前结果当成稳定 Alpha”。",
    ], ["v2/docs/final-model-validation.md", "v2/docs/model-report.md"]);
  }

  // 19 Engineering and close
  {
    const slide = presentation.slides.add();
    addBackground(slide);
    addTopBand(slide, 19, "17 / 工程验收与交接");
    addTitle(
      slide,
      "仓库、验收与交接",
      "公开数据、可编辑页面、可复现代码与明确的失败项，共同构成这次交付。",
    );
    addPanelHeading(slide, "仓库结构", 64, 178, 560);
    const tree = [
      "quantguard-research/",
      "├─ data_agent/          API、页面与采集任务",
      "├─ v2/research/         因子、模型、组合、风险",
      "├─ reports/             正式运行与回测 JSON",
      "├─ data/                原始快照与派生因子",
      "├─ v2/docs/             研究说明与 PPT 交接",
      "└─ v2/tests/            数据、模型、接口测试",
    ];
    textbox(slide, {
      name: "Repository tree",
      text: tree.join("\n"),
      left: 64,
      top: 222,
      width: 594,
      height: 256,
      fontSize: "11pt",
      color: C.ink2,
      lineSpacing: 1.52,
    });
    addPanelHeading(slide, "本次验收", 710, 178, 506);
    addKpis(slide, [
      { value: "0", label: "重复主键", color: C.teal },
      { value: "0", label: "非法价格", color: C.teal },
      { value: "75 / 76", label: "测试通过", color: C.ink },
    ], 220, 90);
    textbox(slide, {
      name: "Engineering note",
      text: "完整测试有 1 个既有日期敏感风险测试未通过，交付文档保留该失败项，不把它写成全部通过。\n\n验收项覆盖：覆盖率、CVaR 单调性、拒绝率、证据量、泄漏检查、IC 与校准。",
      left: 710,
      top: 358,
      width: 506,
      height: 114,
      fontSize: "11pt",
      color: C.muted,
      lineSpacing: 1.4,
    });
    rule(slide, 64, 512, 1152, C.line, 1);
    textbox(slide, {
      name: "Closing conclusion",
      text: "研究结论",
      left: 64,
      top: 540,
      width: 160,
      height: 28,
      fontSize: "11pt",
      bold: true,
      color: C.teal,
    });
    textbox(slide, {
      name: "Closing statement",
      text: "适合做个人研究、数据核查、组合复盘与风险预算；不适合直接当作实盘交易信号。",
      left: 64,
      top: 574,
      width: 880,
      height: 48,
      fontSize: "16pt",
      bold: true,
      color: C.ink,
      lineSpacing: 1.25,
    });
    textbox(slide, {
      name: "Closing question",
      text: "欢迎提问与交流",
      left: 936,
      top: 548,
      width: 280,
      height: 58,
      fontSize: "20pt",
      bold: true,
      color: C.gold,
      align: "right",
      valign: "middle",
    });
    textbox(slide, {
      name: "Repository link",
      text: "github.com/guzhi-maker/quantguard-research",
      left: 64,
      top: 632,
      width: 600,
      height: 26,
      fontSize: "9.5pt",
      color: C.muted,
    });
    addFooter(slide, "来源：v2/tests、reports/v2-final-run.json、v2/docs；仓库地址为项目交接地址", 19);
    addNotes(slide, [
      "工程页放最后，不把快照哈希当作视觉主角。",
      "明确说测试不是全绿，有一个既有的日期敏感风险测试失败；这比假装全部通过更可信。",
      "最后用一句话收束项目定位，然后把时间留给提问。",
    ], ["v2/tests", "reports/v2-final-run.json", "README.md"]);
  }

  // Export draft and inspect the structural layout without opening rendered images.
  const candidatePath = path.join(BUILD_DIR, "candidate.pptx");
  const pptx = await PresentationFile.exportPptx(presentation);
  await pptx.save(candidatePath);

  const inspection = [];
  for (let i = 0; i < presentation.slides.length; i += 1) {
    const slide = presentation.slides.getItem(i);
    const layout = await slide.export({ format: "layout" });
    const layoutPath = path.join(RENDER_DIR, `slide-${String(i + 1).padStart(2, "0")}.layout.json`);
    await fs.writeFile(layoutPath, await layout.text(), "utf8");
    const content = await presentation.inspect({
      select: `$.slides[${i}].elements[*]`,
      include: ["id", "kind", "name", "text", "position"],
    });
    inspection.push({ slide: i + 1, elements: content.records.length });
  }

  await fs.writeFile(
    path.join(BUILD_DIR, "deck-inspection.json"),
    JSON.stringify({ candidatePath, slideCount: presentation.slides.length, inspection }, null, 2),
    "utf8",
  );
  console.log(JSON.stringify({ candidatePath, slideCount: presentation.slides.length, inspection }, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
