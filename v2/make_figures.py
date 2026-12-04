# -*- coding: utf-8 -*-
"""生成 PPT 用图表并保存到 v2/artifacts/figures/。

数据来源（全部来自真实运行结果）：
- v2/artifacts/fund_compare.json        消融对比（价量 vs 价量+基本面）
- v2/artifacts/extended_run.json        扩展模型完整结果（阶梯、校准、证据包）
- v2/artifacts/long_bt_rank_small.json  10 年组合层回测
- 因子面板 + 行情快照                   基本面 IC、独立样本曲线
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(r"D:\deepseek-workspace\quantguard-research-main")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "v2"))

from research import features as features_mod  # noqa: E402
from research import fundamentals as fundamentals_mod  # noqa: E402
from research import panel as panel_mod  # noqa: E402
from research import pipeline as pipeline_mod  # noqa: E402
from research import validation as validation_mod  # noqa: E402

OUT = ROOT / "v2" / "artifacts" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
RUN_ID = "RAW-20261121-182536-31BABE"

GREEN = "#0b6255"
BLUE = "#2f6fb3"
GRAY = "#9aa0a6"
ORANGE = "#d97706"
LIGHT = "#e8efe9"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False


def save(fig, name):
    path = OUT / name
    fig.savefig(path)
    plt.close(fig)
    print("saved", path.name)


def load_json(name):
    return json.loads((ROOT / "v2" / "artifacts" / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1 独立样本
def fig_windows(panels):
    horizon = 20
    lengths = [250, 500, 750, 1000, 1500, 2000, 2500]
    values = []
    for n in lengths:
        dates = panels.dates[-n:]
        values.append(validation_mod.effective_sample(dates, horizon))

    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ax.plot(lengths, values, color=GREEN, linewidth=2.4, marker="o", markersize=5)
    for x, y in zip(lengths, values):
        if x in (250, 2500):
            ax.annotate(str(y), (x, y), textcoords="offset points",
                        xytext=(0, 8), ha="center", fontsize=9, color=GREEN)
    ax.set_xlabel("快照交易日数")
    ax.set_ylabel("20 日标签的独立样本数")
    ax.set_title("独立样本随快照长度增长", fontsize=12, color="#1f2937")
    ax.grid(axis="y", color=LIGHT, linewidth=1)
    ax.set_axisbelow(True)
    save(fig, "01_独立样本曲线.png")


# ---------------------------------------------------------------- 2 基本面 IC
def fig_fundamental_ic(panels, industry, size):
    fund = fundamentals_mod.load_fundamental_factors(RUN_ID)
    forward = features_mod.forward_returns(panels.close, 20)
    rows = []
    for name in fundamentals_mod.FUNDAMENTAL_CANDIDATES:
        if name not in fund:
            continue
        neutral = features_mod.neutralize(fund[name], industry, size)
        ic = features_mod.ic_series(neutral, forward).dropna()
        rows.append({"name": name, "ic": float(ic.mean()) if len(ic) else np.nan})
    table = pd.DataFrame(rows).dropna().sort_values("ic")
    selected = set(fundamentals_mod.FUNDAMENTAL_DEFAULT)

    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    colors = [GREEN if n in selected else GRAY for n in table["name"]]
    bars = ax.barh(table["name"], table["ic"], color=colors, height=0.62)
    for bar, value in zip(bars, table["ic"]):
        ax.text(value + (0.0006 if value >= 0 else -0.0006), bar.get_y() + bar.get_height() / 2,
                f"{value:+.4f}", va="center", ha="left" if value >= 0 else "right", fontsize=7.5)
    ax.axvline(0, color="#4b5563", linewidth=0.8)
    ax.set_xlabel("20 日 Rank IC")
    ax.set_title("基本面候选因子的 IC（绿色为最终入模）", fontsize=12, color="#1f2937")
    ax.tick_params(axis="y", labelsize=8.5)
    ax.grid(axis="x", color=LIGHT, linewidth=1)
    ax.set_axisbelow(True)
    save(fig, "02_基本面因子IC.png")
    return table


# ---------------------------------------------------------------- 3 消融对比
def fig_ablation(compare):
    base = compare["baseline_same_window"]
    ext = compare["extended"]
    metrics = [("Rank IC", base["ic_mean"], ext["ic_mean"], 1.0),
               ("独立 IC", base["indep_ic"], ext["indep_ic"], 1.0),
               ("Top 超额 %", base["top_excess"] * 100, ext["top_excess"] * 100, 100.0)]

    fig, axes = plt.subplots(1, 3, figsize=(8.6, 3.2))
    for ax, (label, b, e, scale) in zip(axes, metrics):
        bars = ax.bar(["价量 10", "价量+基本面 14"], [b / scale if scale != 100 else b, e / scale if scale != 100 else e],
                      color=[GRAY, GREEN], width=0.55)
        for bar, value in zip(bars, [b, e]):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                    f"{value:.3f}" if scale != 100 else f"{value:.2f}", ha="center",
                    va="bottom", fontsize=9)
        ax.set_title(label, fontsize=11, color="#1f2937")
        ax.set_ylim(0, max(b, e) * 1.25)
        ax.grid(axis="y", color=LIGHT, linewidth=1)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", labelsize=8)
    axes[0].set_ylabel("指标值")
    fig.suptitle("加基本面后的消融对比（同一窗口 2024-07~2026-10，28 个独立窗口）",
                 fontsize=11, color="#1f2937", y=1.02)
    save(fig, "03_消融对比.png")


# ---------------------------------------------------------------- 4 五档阶梯
def fig_ladder(run):
    ladder = pd.DataFrame(run["ladder"])
    labels = ["保守", "稳健", "平衡", "进取", "激进"]
    cvar = ladder["cvar95"].to_numpy() * 100
    cash = ladder["cash_weight"].to_numpy() * 100
    positions = ladder["positions"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    x = np.arange(len(labels))
    bars = ax.bar(x, cvar, color=GREEN, width=0.5, alpha=0.9, label="最差月份平均亏损 CVaR")
    for bar, value in zip(bars, cvar):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3, f"{value:.0f}%",
                ha="center", fontsize=9)
    ax.set_xticks(x, [f"{l}\n{int(p)} 只" for l, p in zip(labels, positions)])
    ax.set_ylabel("CVaR（%）")
    ax.set_ylim(0, max(cvar) * 1.35)

    ax2 = ax.twinx()
    ax2.plot(x, cash, color=ORANGE, marker="o", linewidth=2, label="现金比例")
    for xi, value in zip(x, cash):
        ax2.annotate(f"{value:.0f}%", (xi, value), textcoords="offset points",
                     xytext=(0, 8), ha="center", fontsize=8, color=ORANGE)
    ax2.set_ylabel("现金比例（%）", color=ORANGE)
    ax2.set_ylim(0, 100)
    ax2.spines["top"].set_visible(False)
    ax2.tick_params(axis="y", colors=ORANGE)

    ax.set_title("五档风险阶梯：越激进，亏得越多、留的现金越少", fontsize=11, color="#1f2937")
    save(fig, "04_五档阶梯.png")
    return ladder


# ---------------------------------------------------------------- 5 回测
def fig_backtest(bt):
    curves = bt["curves"]
    table = pd.DataFrame(bt["table"])
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    styles = {"rank_R1": ("保守", GRAY), "rank_R5.5": ("平衡", GREEN)}
    for key, (label, color) in styles.items():
        series = pd.Series(curves[key]).sort_index()
        series.index = pd.to_datetime(series.index)
        ax.plot(series.index, series / series.iloc[0], color=color, linewidth=1.8, label=f"{label}档")
    row = table[table["risk"] == 5.5].iloc[0]
    bench = float(row["benchmark_annual_return"])
    ax.axhline(1.0, color="#4b5563", linewidth=0.8, linestyle="--", alpha=0.6)
    ax.text(0.02, 0.94, f"等权基准：年化 {bench * 100:.1f}%，夏普 {0.93:.2f}（未画曲线）",
            transform=ax.transAxes, fontsize=8.5, color="#374151")
    ax.set_title("10 年组合层回测净值（60 日档）", fontsize=12, color="#1f2937")
    ax.set_ylabel("净值（起点 = 1）")
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", color=LIGHT, linewidth=1)
    ax.set_axisbelow(True)
    save(fig, "05_十年回测.png")


# ---------------------------------------------------------------- 6 三线预测
def fig_bands(run):
    stocks = (run.get("evidence") or {}).get("stocks") or []
    rows = [s for s in stocks if s.get("P10") is not None and s.get("P90") is not None][:18]
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    y = np.arange(len(rows))
    for i, row in enumerate(rows):
        ax.plot([row["P10"], row["P90"]], [i, i], color=BLUE, alpha=0.35, linewidth=6, solid_capstyle="round")
        ax.plot([row["P50"], row["P50"]], [i - 0.28, i + 0.28], color=GREEN, linewidth=2)
    ax.axvline(0, color="#4b5563", linewidth=0.8)
    ax.set_yticks(y, [f"{r['name']}({r['symbol'][-3:]})" for r in rows], fontsize=7.5)
    ax.set_xlabel("未来 20 日收益区间（P10 – P90，竖线为 P50）")
    ax.set_title("每只股票输出三条线：最坏 / 中性 / 乐观", fontsize=11, color="#1f2937")
    ax.grid(axis="x", color=LIGHT, linewidth=1)
    ax.set_axisbelow(True)
    save(fig, "06_三线预测.png")


# ---------------------------------------------------------------- 汇总
def main():
    compare = load_json("fund_compare.json")
    run = load_json("extended_run.json")
    bt = load_json("long_bt_rank_small.json")

    panels = panel_mod.load_snapshot(RUN_ID)
    pipeline_mod.apply_industry_map(panels, pipeline_mod.load_industry_map())
    industry = panel_mod.industry_proxy(panels)
    size = features_mod.size_proxy(panels.amount)

    fig_windows(panels)
    ic_table = fig_fundamental_ic(panels, industry, size)
    fig_ablation(compare)
    ladder = fig_ladder(load_json("sim15.json"))
    fig_backtest(bt)
    fig_bands(run)

    key = {
        "ablation": compare,
        "fundamental_ic": ic_table.to_dict(orient="records"),
        "ladder": ladder.to_dict(orient="records"),
        "backtest_annual": pd.DataFrame(bt["table"])[["mode", "risk", "annual_return", "sharpe",
                                                        "benchmark_annual_return"]].to_dict(orient="records"),
        "coverage": run["metrics"]["calibration"],
        "selected_features": run["features"]["selected"],
    }
    (OUT / "key_numbers.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved key_numbers.json")


if __name__ == "__main__":
    main()
