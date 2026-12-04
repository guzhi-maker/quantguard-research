/* v2 组合研究页逻辑：只调用 /api/v2/*，不依赖 app.js。 */
(function () {
  "use strict";

  const $ = (selector) => document.querySelector(selector);

  const CHECK_LABELS = {
    ic_ok: "信号 IC",
    coverage_ok: "区间覆盖率",
    calibration_ok: "校准",
    cvar_monotonic: "CVaR 单调",
    reject_rate_ok: "拒单率",
    evidence_size_ok: "证据包大小",
    leakage_free: "无数据泄漏",
    meta_auc_ok: "元模型 AUC",
  };

  const STATUS_TEXT = {
    queued: "排队中",
    running: "分析中",
    done: "已完成",
    failed: "失败",
  };

  const SERIES_COLORS = {
    "rank_R5.5": "#6b7e77",
    "rank_R7": "#a8671a",
    "rank_R8.5": "#0b6255",
    "rank_R10": "#386a83",
  };

  const state = { jobId: null, timer: null, result: null, running: false };

  function fmtInt(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    return Number(value).toLocaleString("zh-CN");
  }

  function fmtPct(value, digits) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    return (Number(value) * 100).toFixed(digits === undefined ? 2 : digits) + "%";
  }

  function esc(text) {
    return String(text === null || text === undefined ? "" : text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function riskLabel(value) {
    const points = [[1, "保守"], [3.25, "稳健"], [5.5, "平衡"], [7.75, "进取"], [10, "激进"]];
    let best = points[0];
    for (const point of points) {
      if (Math.abs(point[0] - value) < Math.abs(best[0] - value)) best = point;
    }
    return best[1];
  }

  async function api(path, options) {
    const response = await fetch(path, options);
    let data = {};
    try {
      data = await response.json();
    } catch (error) {
      data = {};
    }
    if (!response.ok) {
      throw new Error(data.error || "请求失败：" + response.status);
    }
    return data;
  }

  function showError(message) {
    const box = $("#v2Error");
    box.textContent = message;
    box.hidden = false;
  }

  function hideError() {
    $("#v2Error").hidden = true;
  }

  function setRunning(running) {
    state.running = running;
    $("#v2Run").disabled = running;
    $("#v2Run").textContent = running ? "分析中…" : "开始分析";
    $("#v2Dot").classList.toggle("busy", running);
    $("#v2Status").textContent = running ? "任务运行中" : "就绪";
  }

  async function loadSnapshots() {
    const select = $("#v2Snapshot");
    const hint = $("#v2SnapshotHint");
    try {
      const data = await api("/api/v2/snapshots");
      select.innerHTML = "";
      if (!data.items.length) {
        select.innerHTML = '<option value="">没有可用快照，请先在数据台采集</option>';
        hint.textContent = "需要先采集至少一份快照";
        return;
      }
      for (const snap of data.items) {
        const option = document.createElement("option");
        option.value = snap.run_id;
        option.textContent =
          snap.run_id +
          " · " +
          snap.symbols +
          " 只 · " +
          fmtInt(snap.rows) +
          " 行 · " +
          snap.date_min +
          " ~ " +
          snap.date_max;
        select.appendChild(option);
      }
      select.value = data.items[0].run_id;
      hint.textContent = "共 " + data.items.length + " 份快照，默认选最新";
    } catch (error) {
      hint.textContent = "快照读取失败：" + error.message;
    }
  }

  async function loadValidation() {

    const section = $("#v2Validation");
    try {
      const data = await api("/api/v2/validation");
      if (!data.available || !(data.table || []).length) {
        section.hidden = true;
        return;
      }
      const coverage = data.coverage || {};
      const backtest = data.backtest || {};
      $("#v2ValidationMeta").textContent =
        (backtest.start || coverage.start || "—") + " ~ " + (backtest.end || coverage.end || "—") +
        " · " + fmtInt(coverage.dates) + " 次调仓 · " + fmtInt(coverage.refits) + " 次滚动重训";
      renderHero(data);
      renderEquityChart(data.curve || {}, data.table || []);
      renderRiskChart(data.table || []);
      renderSignalMetrics(data.research || {});
      renderSentimentChart((data.research || {}).sentiment_history || {});
      renderMethodFacts(data);
      renderValidationTable(data.table || []);
      section.hidden = false;
    } catch (error) {
      section.hidden = true;
    }
  }

  function renderStatus(job) {
    const pill = $("#v2Pill");
    pill.textContent = STATUS_TEXT[job.status] || job.status;
    pill.className = "v2-pill " + (job.status === "failed" ? "failed" : job.status === "done" ? "done" : "");
    $("#v2Stage").textContent = job.stage || "等待开始";
    const elapsed = job.elapsed_seconds;
    $("#v2Elapsed").textContent =
      elapsed === null || elapsed === undefined ? "" : "已用 " + Math.round(elapsed) + " 秒";
  }

  async function submit(event) {
    event.preventDefault();
    if (state.running) return;
    hideError();
    $("#v2Result").hidden = true;
    $("#v2JobBar").hidden = false;

    const payload = {
      run_id: $("#v2Snapshot").value,
      risk: Number($("#v2Risk").value),
      horizon: Number($("#v2Horizon").value),
      capital: Number($("#v2Capital").value),
      seeds: Number($("#v2Seeds").value),
      positions: Number($("#v2Positions").value),
      holdings: $("#v2Holdings").value.trim(),
      with_report: $("#v2Report").checked,
    };

    try {
      setRunning(true);
      const job = await api("/api/v2/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.jobId = job.job_id;
      $("#v2Pill").textContent = "排队中";
      $("#v2Stage").textContent = "等待调度";
      poll();
    } catch (error) {
      showError(error.message);
      setRunning(false);
    }
  }

  function poll() {
    clearTimeout(state.timer);
    state.timer = setTimeout(async () => {
      try {
        const job = await api("/api/v2/jobs/" + encodeURIComponent(state.jobId));
        renderStatus(job);
        if (job.status === "done") {
          state.result = job.result;
          render(job.result);
          setRunning(false);
          return;
        }
        if (job.status === "failed") {
          showError(job.error || "分析失败");
          setRunning(false);
          return;
        }
        poll();
      } catch (error) {
        showError(error.message);
        setRunning(false);
      }
    }, 2500);
  }

  function card(label, value, sub) {
    return (
      '<div class="v2-card"><span class="label">' +
      esc(label) +
      '</span><span class="value">' +
      esc(value) +
      "</span>" +
      (sub ? '<span class="sub">' + esc(sub) + "</span>" : "") +
      "</div>"
    );
  }

  function renderOverview(payload) {
    const panel = payload.panel || {};
    const model = payload.model || {};
    const metrics = payload.metrics || {};
    const rankIc = metrics.rank_ic || {};
    const top = metrics.top_bucket || {};
    const calibration = (metrics.calibration && metrics.calibration.holdout_coverage) || {};

    const items = [
      card("数据快照", panel.run_id || "—", panel.symbols + " 只 · " + fmtInt(panel.rows) + " 行"),
      card("数据区间", (panel.start || "—") + " ~ " + panel.end, "行业 " + (panel.industries || "—") + " 个"),
      card("模型", model.version || "—", "训练 " + fmtInt(model.train_rows) + " 行"),
      card("Rank IC", Number(rankIc.ic_mean || 0).toFixed(4), "IR " + Number(rankIc.ic_ir || 0).toFixed(2) + " · 胜率 " + fmtPct(rankIc.ic_win_rate, 1)),
      card("Top 组超额", fmtPct(top.top_excess), (top.dates || 0) + " 个交易日"),
      card("校准后覆盖", fmtPct(calibration.p10_breach, 1) + " / " + fmtPct(calibration.p90_breach, 1), "名义 10% / 10%"),
      card("有效独立样本", fmtInt(metrics.effective_sample), metrics.validation_mode === "holdout" ? "单次留出" : "滚动前推"),
    ];
    $("#v2Overview").innerHTML = items.join("");
  }

  function renderChecks(payload) {
    const acceptance = payload.acceptance || {};
    const chips = Object.keys(CHECK_LABELS).map((key) => {
      const value = acceptance[key];
      let cls = "skip";
      let mark = "—";
      if (value === true) {
        cls = "ok";
        mark = "✓";
      } else if (value === false) {
        cls = "bad";
        mark = "✗";
      }
      return '<span class="v2-check-item ' + cls + '">' + mark + " " + esc(CHECK_LABELS[key]) + "</span>";
    });
    $("#v2Checks").innerHTML = chips.join("");
    const warnings = payload.warnings || [];
    $("#v2Warnings").textContent = warnings.length ? "提示：" + warnings.join("；") : "没有额外提示。";
  }

  function renderLadder(payload) {
    const rows = (payload.ladder || [])
      .map((row) => {
        return (
          "<tr><td class=\"strong\">" +
          esc(row.label) +
          "</td><td>" +
          fmtPct(row.cvar95, 1) +
          "</td><td>" +
          fmtPct(row.expected_return, 2) +
          "</td><td>" +
          fmtPct(row.volatility, 1) +
          "</td><td>" +
          fmtPct(row.gross_exposure, 1) +
          "</td><td>" +
          fmtInt(row.positions) +
          "</td><td>" +
          fmtPct(row.cash_weight, 1) +
          "</td><td>" +
          fmtPct(row.cost_estimate, 2) +
          "</td></tr>"
        );
      })
      .join("");
    $("#v2Ladder").innerHTML =
      "<thead><tr><th>档位</th><th>CVaR</th><th>预期/月</th><th>波动</th><th>仓位</th><th>持仓</th><th>现金</th><th>成本</th></tr></thead><tbody>" +
      rows +
      "</tbody>";
  }

  function fmtMoney(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    return "¥" + Number(value).toLocaleString("zh-CN", { maximumFractionDigits: 2 });
  }

  function sentimentLabel(verdict) {
    if (verdict === "positive") return "有利证据占优";
    if (verdict === "negative") return "风险证据占优";
    return "证据不明确";
  }

  function renderSelected(payload) {
    const selected = payload.selected || {};
    const summary = selected.summary || {};
    const execution = payload.execution || {};
    const sentiment = payload.sentiment || {};
    const sentimentBySymbol = {};
    for (const item of sentiment.rows || []) sentimentBySymbol[item.symbol] = item;
    $("#v2SelectedTitle").textContent = "推荐组合 · " + (selected.label || "");

    $("#v2SelectedSummary").innerHTML = [
      card("目标持仓", fmtInt(summary.positions), "现金 " + fmtPct(selected.cash_weight, 1)),
      card("预期收益/月", fmtPct(summary.expected_return), "扣费后"),
      card("CVaR", fmtPct(summary.cvar95, 1), "最差 5% 月份"),
      card("Top3 权重", fmtPct(summary.top3_weight, 1), "HHI " + Number(summary.hhi || 0).toFixed(3)),
      card("可执行持仓", fmtInt(execution.positions), "实际现金 " + fmtMoney(execution.cash)),
    ].join("");

    const rows = (selected.rows || []).slice().sort((a, b) => a.rank - b.rank);
    const body = rows
      .map((row) => {
        const item = sentimentBySymbol[row.symbol] || {};
        return (
          "<tr><td>" + row.rank +
          "</td><td>" + esc(row.symbol) +
          "</td><td>" + esc(row.name || "—") +
          "</td><td>" + esc(row.industry || "—") +
          "</td><td>" + fmtPct(row.weight, 2) +
          "</td><td>" + fmtPct(row.exec_weight, 2) +
          "</td><td>" + fmtInt(row.lots) +
          "</td><td>" + fmtMoney(row.value) +
          "</td><td>" + fmtMoney(row.fee) +
          "</td><td><span class=\"v2-verdict " + esc(item.verdict || "neutral") +
          "\">" + esc(sentimentLabel(item.verdict)) + (item.indicator === 1 ? " · 1" : " · 0") + "</span></td>"
        );
      })
      .join("");
    $("#v2Selected").innerHTML =
      "<thead><tr><th>#</th><th>代码</th><th>名称</th><th>行业</th><th>建议权重</th><th>可执行权重</th><th>手数</th><th>金额</th><th>费用</th><th>文本研判</th></tr></thead><tbody>" +
      body +
      "</tbody>";

    $("#v2Execution").innerHTML = [
      card("本金", fmtMoney(execution.capital), "按 100 股整手"),
      card("成交金额", fmtMoney(execution.invested), fmtPct((execution.invested || 0) / Math.max(1, execution.capital || 1), 1)),
      card("剩余现金", fmtMoney(execution.cash), fmtPct(execution.cash_weight, 1)),
      card("买入费用", fmtMoney(execution.fees_total), "佣金 + 过户 + 滑点"),
    ].join("");

    const lotBody = rows
      .map((row) =>
        "<tr><td>" + row.rank + "</td><td>" + esc(row.symbol) + "</td><td>" +
        fmtPct(row.weight, 2) + "</td><td>" + fmtPct(row.exec_weight, 2) + "</td><td>" +
        fmtInt(row.lots) + " 手</td><td>" + fmtMoney(row.value) + "</td><td>" + fmtMoney(row.fee) + "</td></tr>"
      )
      .join("");
    $("#v2SelectedLots").innerHTML =
      "<thead><tr><th>#</th><th>代码</th><th>建议权重</th><th>可执行权重</th><th>手数</th><th>金额</th><th>费用</th></tr></thead><tbody>" + lotBody + "</tbody>";
  }

  function renderPartial(payload) {
    const section = $("#v2PartialSection");
    const rows = ((payload.selected || {}).rows || []).slice();
    if (rows.length < 6) {
      section.hidden = true;
      return;
    }
    section.hidden = false;
    rows.sort((a, b) => b.weight - a.weight);
    const gross = rows.reduce((sum, row) => sum + row.weight, 0);
    const targets = [5, 8, 10].filter((n) => n < rows.length);
    targets.push(rows.length);

    const body = targets
      .map((n) => {
        const top = rows.slice(0, n);
        const rawSum = top.reduce((sum, row) => sum + row.weight, 0);
        const scale = rawSum > 0 ? gross / rawSum : 0;
        const expected = top.reduce((sum, row) => sum + row.weight * scale * row.expected, 0);
        const topWeight = (top[0].weight || 0) * scale;
        const label = n === rows.length ? "全部 " + n + " 只" : "前 " + n + " 只";
        return (
          "<tr><td>" +
          label +
          "</td><td>" +
          fmtPct(gross, 1) +
          "</td><td>" +
          fmtPct(1 - gross, 1) +
          "</td><td>" +
          fmtPct(topWeight, 1) +
          "</td><td>" +
          fmtPct(expected, 2) +
          "</td><td>" +
          (n === rows.length ? "原方案" : "×" + scale.toFixed(2)) +
          "</td></tr>"
        );
      })
      .join("");
    $("#v2Partial").innerHTML =
      "<thead><tr><th>取法</th><th>买入占比</th><th>现金</th><th>单票最高</th><th>预期/20日</th><th>权重放大</th></tr></thead><tbody>" +
      body +
      "</tbody>";
  }

  function renderDiagnosis(payload) {
    const diagnosis = payload.diagnosis || {};
    $("#v2DiagHeadline").textContent = diagnosis.headline || "";
    const items = (diagnosis.items || [])
      .map((item) => {
        const status = item.status === "red" ? "red" : item.status === "yellow" ? "yellow" : "green";
        return (
          '<div class="v2-dim ' +
          status +
          '"><h3>' +
          esc(item.label) +
          '<span class="status ' +
          status +
          '">' +
          esc(item.status_label) +
          "</span></h3><p>" +
          esc(item.evidence) +
          "</p><p>动作：" +
          esc(item.action) +
          "</p></div>"
        );
      })
      .join("");
    $("#v2Diagnosis").innerHTML =
      items || '<p class="v2-hint">空仓模式：未提供持仓，只给出目标组合与建仓计划。</p>';
  }

  function renderAdvice(payload) {
    const advice = payload.advice || {};
    const actions = advice.actions || [];
    $("#v2AdviceMeta").textContent =
      "预算 " +
      (advice.budget === undefined ? "—" : advice.budget) +
      " 条 · 安全类 " +
      (advice.safety_count || 0) +
      " 条（不占预算）· 优化类 " +
      (advice.optimization_count || 0) +
      " 条 · 折叠 " +
      (advice.folded_count || 0) +
      " 条";
    if (!actions.length) {
      $("#v2Advice").innerHTML =
        '<tbody><tr><td colspan="7">当前没有需要调整的持仓。</td></tr></tbody>';
      return;
    }
    const body = actions
      .map((item) => {
        return (
          "<tr><td>" +
          esc(item.symbol) +
          "</td><td>" +
          esc(item.name || "—") +
          "</td><td>" +
          esc(item.action) +
          "</td><td>" +
          fmtPct(item.delta, 2) +
          "</td><td>" +
          esc(item.kind) +
          "</td><td>" +
          fmtPct(item.improvement, 2) +
          " / " +
          fmtPct(item.cost, 2) +
          "</td><td>" +
          esc(item.reason || "") +
          "</td></tr>"
        );
      })
      .join("");
    $("#v2Advice").innerHTML =
      "<thead><tr><th>代码</th><th>名称</th><th>动作</th><th>变动</th><th>类型</th><th>改善/成本</th><th>原因</th></tr></thead><tbody>" +
      body +
      "</tbody>";
  }

  function renderSentiment(payload) {
    const sentiment = payload.sentiment || {};
    const history = sentiment.history || {};
    const records = history.records || sentiment.records || 0;
    $("#v2SentimentMeta").textContent = records
      ? "首次调用生成研究报告，第二次按固定证据规则判定；模型特征为 " +
        ((sentiment.training_features || []).join(" / ") || "llm_positive / llm_negative") +
        "，最终偏置 " + (sentiment.bias_bp || 0) + " bp。有利证据加分，风险证据减分，证据不明确不加分。"
      : "当前快照还没有文本研判记录。先运行研判命令生成报告和证据分类。";
    $("#v2SentimentSummary").innerHTML = [
      card("研判记录", fmtInt(records), (history.symbols || 0) + " 只 · " + (history.dates || 0) + " 个日期"),
      card("特征覆盖", fmtPct(history.feature_coverage, 2), "有利 / 风险证据 " + fmtPct(history.positive_rate, 2) + " / " + fmtPct(history.negative_rate, 2)),
      card("本截面：有利 / 风险", fmtInt(sentiment.positive_count) + " / " + fmtInt(sentiment.negative_count), "证据不明确 " + fmtInt(sentiment.neutral_count)),
      card("最终偏置", (sentiment.bias_bp >= 0 ? "+" : "") + fmtInt(sentiment.bias_bp) + " bp", sentiment.applied ? "已应用" : "本次未触发"),
    ].join("");

    const rows = sentiment.rows || [];
    if (!rows.length) {
      $("#v2Sentiment").innerHTML = '<tbody><tr><td colspan="9">没有可展示的股票级文本研判记录。</td></tr></tbody>';
      return;
    }
    const body = rows
      .map((row) =>
        "<tr><td>" + esc(row.symbol) + "</td><td>" + esc(row.name || "—") + "</td>" +
        "<td><span class=\"v2-verdict " + esc(row.verdict) + "\">" + esc(sentimentLabel(row.verdict)) + "</span></td>" +
        "<td>" + (row.verdict === "positive" ? "1" : "0") + "</td><td>" + (row.verdict === "negative" ? "1" : "0") + "</td>" +
        "<td>" + Number(row.confidence || 0).toFixed(2) + "</td>" +
        "<td>" + esc(row.as_of || "—") + "</td><td>" + esc(row.reason || "—") + "</td>" +
        "<td><details class=\"v2-report\"><summary>查看</summary><p>" + esc(row.report || "—") + "</p></details></td></tr>"
      )
      .join("");
    $("#v2Sentiment").innerHTML =
      "<thead><tr><th>代码</th><th>名称</th><th>研判结果</th><th>有利证据 0/1</th><th>风险证据 0/1</th><th>置信度</th><th>报告日</th><th>判定理由</th><th>研究报告</th></tr></thead><tbody>" + body + "</tbody>";
  }

  function renderStyle(payload) {
    const style = payload.style || {};
    const neutral = (payload.evidence || {}).data_quality || {};
    const report = neutral.style_neutral || {};
    $("#v2Style").innerHTML = [
      card("Beta 加权", style.beta_weighted, "全池中位 " + (style.beta_universe_median ?? "—")),
      card("对数市值", style.ln_size_weighted, "全池中位 " + (style.ln_size_universe_median ?? "—")),
      card("中性化处理", report.applied ? "已启用" : "未触发", "排序相关 " + (report.rank_correlation ?? "—")),
      card("风格换名", fmtInt(report.changed_names), "排名变化超过 10 个百分点"),
    ].join("");
  }

  function renderEvidence(payload) {
    const size = payload.evidence_size || {};
    const report = payload.report;
    $("#v2Evidence").innerHTML = [
      card("证据包", fmtInt(size.tokens) + " token", "上限 " + fmtInt(size.limit)),
      card("快照截止", payload.as_of || "—", "生成时间 " + new Date().toLocaleString("zh-CN")),
      card("警告", String((payload.warnings || []).length), "见上方验收区"),
    ].join("");

    const box = $("#v2ReportText");
    if (!report) {
      box.textContent = "未生成 AI 简报（勾选后需要 DeepSeek 密钥；无密钥会回退模板）。";
    } else if (report.text) {
      box.textContent = report.text;
    } else if (report.error) {
      box.textContent = "AI 简报生成失败：" + report.error;
    } else {
      box.textContent = "AI 简报已完成。";
    }
  }

  function render(payload) {
    if (!payload) return;
    state.result = payload;
    renderOverview(payload);
    renderChecks(payload);
    renderLadder(payload);
    renderSelected(payload);
    renderSentiment(payload);
    renderPartial(payload);
    renderDiagnosis(payload);
    renderAdvice(payload);
    renderStyle(payload);
    renderEvidence(payload);
    $("#v2Result").hidden = false;
  }

  function download() {
    if (!state.result) return;
    const blob = new Blob([JSON.stringify(state.result, null, 2)], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "v2-result-" + (state.result.run_id || "run") + ".json";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  }

  function bind() {
    refreshPositionOptions();
    $("#v2Capital").addEventListener("input", refreshPositionOptions);
    $("#v2Form").addEventListener("submit", submit);
    $("#v2Risk").addEventListener("input", (event) => {
      const value = Number(event.target.value);
      $("#v2RiskValue").textContent = value.toFixed(1);
      $("#v2RiskLabel").textContent = riskLabel(value);
    });
    $("#v2Download").addEventListener("click", download);
  }

  bind();
  loadSnapshots();
  loadValidation();
  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function monthLabel(date) {
    return String(date || "").slice(0, 7).replace("-", ".");
  }

  function svgText(x, y, text, options) {
    const opts = options || {};
    return (
      '<text x="' + x + '" y="' + y + '" text-anchor="' + (opts.anchor || "start") +
      '" dominant-baseline="' + (opts.baseline || "middle") + '" fill="' + (opts.fill || "#66736f") +
      '" font-size="' + (opts.size || 10.5) + '" font-weight="' + (opts.weight || 400) + '">' +
      esc(text) + "</text>"
    );
  }

  function maxAffordablePositions(capital) {
    const value = Number(capital);
    if (!Number.isFinite(value) || value <= 0) return 10;
    return Math.max(3, Math.min(50, Math.floor(value / 5000)));
  }

  function refreshPositionOptions() {
    const select = $("#v2Positions");
    const capital = Number($("#v2Capital").value || 0);
    const cap = maxAffordablePositions(capital);
    const candidates = cap >= 6 ? [6, 8, 10, 15, 20, 25, 30, 50] : [3];
    const available = candidates.filter((count) => count <= cap);
    const previous = select.value || "0";
    select.innerHTML = '<option value="0">自动 · 风险与整手约束</option>';
    for (const count of available) {
      const option = document.createElement("option");
      option.value = String(count);
      option.textContent = count + " 只";
      select.appendChild(option);
    }
    select.value = available.map(String).includes(previous) ? previous : "0";
    $("#v2PositionsHint").textContent =
      "当前资金最多 " + cap + " 只；按每只至少约 ¥5,000 估算整手空间";
  }

  function renderHero(data) {
    const rows = data.table || [];
    const research = data.research || {};
    const metrics = research.metrics || {};
    const rankIc = metrics.rank_ic || {};
    const history = research.sentiment_history || {};
    const panel = research.panel || {};
    const coverage = data.coverage || {};
    const best = rows.reduce((current, row) =>
      Number(row.annual_return) > Number(current.annual_return) ? row : current, rows[0] || {});
    const fact = (label, value, sub) =>
      '<div class="v2-fact"><span>' + esc(label) + '</span><strong>' + esc(value) +
      '</strong><small>' + esc(sub) + '</small></div>';
    $("#v2HeroFacts").innerHTML = [
      fact("最优年化", fmtPct(best.annual_return), "R" + Number(best.risk || 0).toFixed(1) + " · " + (best.tier || "—")),
      fact("年化超额", fmtPct(best.excess_annual_return), "基准 " + fmtPct(best.benchmark_annual_return)),
      fact("Sharpe", Number(best.sharpe || 0).toFixed(2), "波动 " + fmtPct(best.annual_volatility)),
      fact("最大回撤", fmtPct(best.max_drawdown), "成本拖累 " + fmtPct(best.cost_drag_annual)),
      fact("Rank IC", Number(rankIc.ic_mean || 0).toFixed(4), "ICIR " + Number(rankIc.ic_ir || 0).toFixed(2)),
      fact("文本研判记录", fmtInt(history.records), (history.symbols || 0) + " 只 · " + (history.dates || 0) + " 个截面"),
    ].join("");
    $("#v2DatasetHeadline").textContent = research.run_id || "—";
    $("#v2DatasetMeta").textContent = [
      fmtInt(panel.symbols || 0) + " 只股票",
      fmtInt(panel.rows || coverage.rows || 0) + " 行行情",
      fmtInt(panel.dates || 0) + " 个交易日",
      (panel.start || coverage.start || "—") + " ~ " + (panel.end || coverage.end || "—"),
    ].join(" · ");
  }

  function renderEquityChart(curve, table) {
    const host = $("#v2EquityChart");
    const dates = (curve || {}).dates || [];
    const byKey = new Map((table || []).map((row) => ["rank_R" + String(Number(row.risk)), row]));
    const series = ((curve || {}).series || []).map((item, index) => {
      const row = byKey.get(item.key) || {};
      return {
        ...item,
        label: row.risk ? "R" + Number(row.risk).toFixed(1) + " " + (row.tier || "") : item.key,
        color: SERIES_COLORS[item.key] || ["#0b6255", "#a8671a", "#386a83", "#8a6254"][index % 4],
      };
    }).filter((item) => (item.values || []).some((value) => Number.isFinite(value)));
    if (!dates.length || !series.length) {
      host.innerHTML = '<div class="v2-fact-empty">没有可展示的净值曲线。</div>';
      return;
    }
    const allValues = series.flatMap((item) => item.values).filter((value) => Number.isFinite(value));
    const minValue = Math.min(1, ...allValues);
    const maxValue = Math.max(1, ...allValues);
    const pad = Math.max(0.015, (maxValue - minValue) * 0.1);
    const yMin = Math.max(0, Math.floor((minValue - pad) * 100) / 100);
    const yMax = Math.ceil((maxValue + pad) * 100) / 100;
    const width = 760;
    const height = 330;
    const left = 48;
    const right = 12;
    const top = 16;
    const bottom = 36;
    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;
    const xAt = (index) => left + (dates.length === 1 ? 0 : index / (dates.length - 1)) * plotWidth;
    const yAt = (value) => top + (yMax - value) / Math.max(0.001, yMax - yMin) * plotHeight;
    const grid = [];
    for (let tick = 0; tick <= 4; tick += 1) {
      const value = yMax - (yMax - yMin) * tick / 4;
      const y = yAt(value);
      grid.push('<line x1="' + left + '" y1="' + y + '" x2="' + (width - right) +
        '" y2="' + y + '" stroke="#e4e8e3" stroke-width="1"></line>');
      grid.push(svgText(left - 8, y, value.toFixed(2), { anchor: "end", size: 10 }));
    }
    const xTicks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => Math.round((dates.length - 1) * ratio));
    const xLabels = [...new Set(xTicks)].map((index) =>
      svgText(xAt(index), height - 15, monthLabel(dates[index]), {
        anchor: index === 0 ? "start" : index === dates.length - 1 ? "end" : "middle",
        size: 10,
      })).join("");
    const paths = series.map((item) => {
      const path = item.values.map((value, index) =>
        (index === 0 ? "M" : "L") + xAt(index).toFixed(2) + " " + yAt(value).toFixed(2)).join(" ");
      const last = item.values[item.values.length - 1];
      return '<path d="' + path + '" fill="none" stroke="' + item.color +
        '" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></path>' +
        '<circle cx="' + xAt(dates.length - 1) + '" cy="' + yAt(last) + '" r="3" fill="' + item.color + '"></circle>';
    }).join("");
    const focusDots = series.map(() =>
      '<circle class="v2-focus" r="3.5" fill="#fff" stroke-width="2" opacity="0"></circle>').join("");
    host.innerHTML =
      '<svg viewBox="0 0 ' + width + ' ' + height + '" role="img" aria-label="四档风险组合滚动样本外净值曲线">' +
      '<title>四档风险组合滚动样本外净值曲线</title>' + grid.join("") +
      '<line x1="' + left + '" y1="' + yAt(1) + '" x2="' + (width - right) +
      '" y2="' + yAt(1) + '" stroke="#aebbb5" stroke-dasharray="4 4"></line>' +
      paths + xLabels +
      '<line class="v2-guide" x1="0" y1="' + top + '" x2="0" y2="' + (height - bottom) +
      '" stroke="#6f817a" stroke-width="1" stroke-dasharray="3 3" opacity="0"></line>' +
      '<g class="v2-focus-dots">' + focusDots + '</g>' +
      '<rect x="' + left + '" y="' + top + '" width="' + plotWidth + '" height="' + plotHeight +
      '" fill="transparent"></rect></svg><div class="v2-chart-tooltip" hidden></div>';
    $("#v2EquityLegend").innerHTML = series.map((item) => {
      const last = item.values[item.values.length - 1];
      return '<span style="--series-color:' + item.color + '"><i></i>' + esc(item.label) +
        ' <b>' + fmtPct(Number(last) - 1, 1) + '</b></span>';
    }).join("");
    const svg = host.querySelector("svg");
    const tooltip = host.querySelector(".v2-chart-tooltip");
    const guide = host.querySelector(".v2-guide");
    const dots = [...host.querySelectorAll(".v2-focus")];
    const reset = () => {
      tooltip.hidden = true;
      guide.setAttribute("opacity", "0");
      dots.forEach((dot) => dot.setAttribute("opacity", "0"));
    };
    svg.addEventListener("pointermove", (event) => {
      const rect = svg.getBoundingClientRect();
      const viewX = (event.clientX - rect.left) / Math.max(1, rect.width) * width;
      const index = clamp(Math.round((viewX - left) / plotWidth * (dates.length - 1)), 0, dates.length - 1);
      const x = xAt(index);
      guide.setAttribute("x1", x);
      guide.setAttribute("x2", x);
      guide.setAttribute("opacity", "0.8");
      series.forEach((item, itemIndex) => {
        const dot = dots[itemIndex];
        dot.setAttribute("cx", x);
        dot.setAttribute("cy", yAt(item.values[index]));
        dot.setAttribute("stroke", item.color);
        dot.setAttribute("opacity", "1");
      });
      tooltip.innerHTML = '<strong>' + esc(dates[index]) + '</strong>' + series.map((item) =>
        '<span>' + esc(item.label) + '<b>' + Number(item.values[index]).toFixed(3) + '</b></span>').join("");
      const hostRect = host.getBoundingClientRect();
      const localX = event.clientX - hostRect.left;
      tooltip.style.left = clamp(localX + 12, 4, Math.max(4, hostRect.width - 196)) + "px";
      tooltip.style.top = "16px";
      tooltip.hidden = false;
    });
    svg.addEventListener("pointerleave", reset);
    $("#v2CurveRange").textContent = monthLabel(dates[0]) + " - " + monthLabel(dates[dates.length - 1]);
  }

  function renderRiskChart(table) {
    const host = $("#v2RiskChart");
    const rows = table || [];
    if (!rows.length) {
      host.innerHTML = '<div class="v2-fact-empty">没有回测结果。</div>';
      return;
    }
    const width = 620;
    const height = 286;
    const left = 104;
    const right = 42;
    const top = 18;
    const bottom = 28;
    const plotWidth = width - left - right;
    const rowHeight = (height - top - bottom) / rows.length;
    const maxValue = Math.max(0.1, Math.ceil(Math.max(...rows.map((row) => Number(row.annual_return) || 0)) * 10) / 10);
    const scale = plotWidth / maxValue;
    const grid = [];
    for (let value = 0; value <= maxValue + 0.001; value += 0.1) {
      const x = left + value * scale;
      grid.push('<line x1="' + x + '" y1="' + top + '" x2="' + x + '" y2="' + (height - bottom) +
        '" stroke="#e8ece7" stroke-width="1"></line>');
      grid.push(svgText(x, height - 13, (value * 100).toFixed(0) + "%", { anchor: "middle", size: 9.5 }));
    }
    const bars = rows.map((row, index) => {
      const y = top + index * rowHeight;
      const annual = Number(row.annual_return) || 0;
      const excess = Number(row.excess_annual_return) || 0;
      const label = "R" + Number(row.risk).toFixed(1) + " " + (row.tier || "");
      return svgText(left - 8, y + rowHeight * 0.47, label, { anchor: "end", size: 10.5, fill: "#1d2926", weight: 600 }) +
        '<rect x="' + left + '" y="' + (y + 8) + '" width="' + annual * scale + '" height="10" fill="#0b6255"></rect>' +
        '<rect x="' + left + '" y="' + (y + 24) + '" width="' + excess * scale + '" height="7" fill="#a8671a"></rect>' +
        svgText(left + annual * scale + 5, y + 13, fmtPct(annual, 1), { size: 9.5, fill: "#1d2926", weight: 600 }) +
        svgText(left + excess * scale + 5, y + 27.5, fmtPct(excess, 1), { size: 9.5 });
    }).join("");
    host.innerHTML = '<svg viewBox="0 0 ' + width + ' ' + height + '" role="img" aria-label="四档风险配置的年化收益与超额收益">' +
      '<title>四档风险配置的年化收益与超额收益</title>' + grid.join("") + bars + '</svg>';
  }

  function renderSignalMetrics(research) {
    const metrics = (research || {}).metrics || {};
    const rankIc = metrics.rank_ic || {};
    const independent = metrics.independent_ic || {};
    const calibration = metrics.calibration || {};
    const adjusted = calibration.holdout_coverage || metrics.coverage || {};
    const items = [
      { label: "Rank IC", actual: rankIc.ic_mean, display: Number(rankIc.ic_mean || 0).toFixed(4), target: 0.05, max: 0.12 },
      { label: "ICIR", actual: rankIc.ic_ir, display: Number(rankIc.ic_ir || 0).toFixed(2), target: 1, max: 2.2 },
      { label: "IC 胜率", actual: rankIc.ic_win_rate, display: fmtPct(rankIc.ic_win_rate, 1), target: 0.55, max: 1 },
      { label: "P10 突破", actual: adjusted.p10_breach, display: fmtPct(adjusted.p10_breach, 1), target: 0.1, max: 0.2 },
      { label: "P90 突破", actual: adjusted.p90_breach, display: fmtPct(adjusted.p90_breach, 1), target: 0.1, max: 0.2 },
    ];
    $("#v2SignalMeta").textContent = fmtInt(rankIc.samples) + " 个截面 · 独立样本 " + fmtInt(independent.samples);
    $("#v2SignalMetrics").innerHTML = items.map((item) => {
      const width = clamp(Number(item.actual || 0) / item.max * 100, 0, 100);
      const target = clamp(item.target / item.max * 100, 0, 100);
      return '<div class="v2-signal-row" title="参考值 ' + item.target + '"><span>' + esc(item.label) +
        '</span><div class="v2-signal-track"><i style="width:' + width + '%"></i><em style="left:' + target + '%"></em></div><b>' + esc(item.display) + '</b></div>';
    }).join("");
  }

  function renderSentimentChart(history) {
    const host = $("#v2SentimentChart");
    const data = history || {};
    const verdicts = data.verdicts || {};
    const positive = Number(verdicts.positive || 0);
    const neutral = Number(verdicts.neutral || 0);
    const negative = Number(verdicts.negative || 0);
    const total = Number(data.records || 0) || positive + neutral + negative;
    $("#v2SentimentChartMeta").textContent = (data.dates || 0) + " 个截面";
    if (!total) {
      host.innerHTML = '<div class="v2-fact-empty">当前快照没有文本研判记录。</div>';
      return;
    }
    const parts = [
      { label: "有利证据", count: positive, color: "#0b6255" },
      { label: "证据不明确", count: neutral, color: "#93a19b" },
      { label: "风险证据", count: negative, color: "#a5413c" },
    ];
    const missing = Number(data.material_insufficient_records || 0);
    const evidenceNote = positive === 0
      ? (missing > 0
        ? "历史记录中有 " + fmtInt(missing) + " 份报告明确标注材料不足；缺少可追溯公告与新闻时，价格走势不能单独构成有利证据。"
        : "有利证据为 0：固定规则未识别到两类独立的有利证据。")
      : "报告生成与证据判定分两次调用，模型只使用 0/1 指示变量，不将措辞或价格走势直接当作积极判断。";
    host.innerHTML = '<div class="v2-sentiment-total"><strong>' + fmtInt(total) + '</strong><span>条分类记录</span></div>' +
      '<div class="v2-sentiment-bar" role="img" aria-label="文本研判方向分布">' + parts.map((part) =>
        '<i style="width:' + (part.count / total * 100).toFixed(2) + '%;background:' + part.color + '" title="' + part.label + ' ' + part.count + ' 条"></i>').join("") + '</div>' +
      '<div class="v2-sentiment-legend">' + parts.map((part) =>
        '<span><i style="background:' + part.color + '"></i>' + part.label + '<b>' + fmtInt(part.count) + ' · ' + fmtPct(part.count / total, 1) + '</b></span>').join("") + '</div>' +
      '<p class="v2-sentiment-note">' + esc(evidenceNote) + '</p>';
  }

  function renderMethodFacts(data) {
    const research = data.research || {};
    const panel = research.panel || {};
    const model = research.model || {};
    const coverage = data.coverage || {};
    const rows = [
      ["原始快照", fmtInt(panel.symbols) + " 只股票 / " + fmtInt(panel.dates) + " 个交易日"],
      ["行情面板", fmtInt(panel.rows) + " 行日线数据"],
      ["样本外检验", fmtInt(coverage.rows) + " 行 / " + fmtInt(coverage.dates) + " 次调仓"],
      ["滚动重训", fmtInt(coverage.refits) + " 次，避免使用未来数据"],
      ["模型", (model.version || "—") + " / " + fmtInt(model.selected_features) + " 个特征"],
      ["文本研判特征", "llm_positive / llm_negative"],
    ];
    $("#v2MethodFacts").innerHTML = rows.map((row) =>
      '<div class="v2-method-row"><span>' + esc(row[0]) + '</span><b>' + esc(row[1]) + '</b></div>').join("");
  }

  function renderValidationTable(table) {
    const body = (table || []).map((row) =>
      "<tr><td>" + esc(row.tier) + "</td><td>" + Number(row.risk).toFixed(1) +
      "</td><td>" + fmtPct(row.annual_return) + "</td><td>" + fmtPct(row.annual_volatility) +
      "</td><td>" + Number(row.sharpe || 0).toFixed(2) + "</td><td>" + fmtPct(row.max_drawdown) +
      "</td><td>" + fmtPct(row.excess_annual_return) + "</td><td>" + fmtPct(row.cost_drag_annual) +
      "</td><td>" + (row.lot_aware ? "整手" : "连续权重") + "</td></tr>");
    $("#v2ValidationTable").innerHTML =
      "<thead><tr><th>档位</th><th>风险</th><th>年化</th><th>年化波动</th><th>Sharpe</th><th>最大回撤</th><th>超额年化</th><th>成本拖累</th><th>成交口径</th></tr></thead><tbody>" +
      body.join("") + "</tbody>";
  }
})();

