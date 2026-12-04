# -*- coding: utf-8 -*-
"""路演风格图表：只讲"做出了什么、效果如何"，不解释模型内部原理。

输出：v2/artifacts/figures/roadshow/
数据：快照、扩展模型结果、10 年回测、诊断（用推荐组合当持仓现场计算）。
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
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(r"D:\deepseek-workspace\quantguard-research-main")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "v2"))

from research import diagnosis as diagnosis_mod  # noqa: E402
from research import panel as panel_mod  # noqa: E402
from research import portfolio as portfolio_mod  # noqa: E402
from research import preferences as preferences_mod  # noqa: E402

OUT = ROOT / "v2" / "artifacts" / "figures" / "roadshow"
OUT.mkdir(parents=True, exist_ok=True)
RUN_ID = "RAW-20261121-182536-31BABE"

INK = "#16202a"
GREEN = "#0b5d4a"
GREEN2 = "#1a8a70"
AMBER = "#d97b29"
RED = "#c0392b"
YELLOW = "#e0a526"
GRAY = "#9aa3af"
LIGHT = "#e9ede7"
WHITE = "#ffffff"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 200
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["savefig.facecolor"] = WHITE


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("saved", name, flush=True)


def load(name):
    return json.loads((ROOT / "v2" / "artifacts" / name).read_text(encoding="utf-8"))


def style_axes(ax, grid_axis="y"):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c9d1cc")
    ax.tick_params(colors="#5b6673", labelsize=9)
    if grid_axis:
        ax.grid(axis=grid_axis, color=LIGHT, linewidth=1)
        ax.set_axisbelow(True)


# ---------------------------------------------------------------- 1 规模与速度
def fig_scale(panels):
    cards = [
        ("205 万行", "十年行情数据", "997 只 × 3481 个交易日"),
        ("6 分钟", "采集一次全量", "公开接口，失败可重采"),
        ("12 分钟", "一次完整分析", "特征 → 训练 → 校准 → 组合"),
        ("5 秒", "输出可下单清单", "15 只 + 权重 + 整手股数"),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(12.4, 3.0))
    for ax, (big, title, sub) in zip(axes, cards):
        ax.set_axis_off()
        ax.add_patch(
            FancyBboxPatch((0.03, 0.06), 0.94, 0.88, boxstyle="round,pad=0.02,rounding_size=0.06",
                           linewidth=0, facecolor="#f4f7f3", transform=ax.transAxes, zorder=0)
        )
        ax.text(0.5, 0.66, big, ha="center", va="center", fontsize=26, color=GREEN,
                fontweight="bold", transform=ax.transAxes)
        ax.text(0.5, 0.40, title, ha="center", va="center", fontsize=12, color=INK,
                transform=ax.transAxes)
        ax.text(0.5, 0.22, sub, ha="center", va="center", fontsize=8.5, color="#6b7580",
                transform=ax.transAxes)
    fig.suptitle("从原始行情到一个能下单的组合，全流程 20 分钟内跑完", fontsize=13, color=INK, y=1.04)
    save(fig, "01_规模与速度.png")


# ---------------------------------------------------------------- 2 区间可靠性
def fig_coverage(run):
    cal = run["metrics"]["calibration"]
    raw = cal["raw_coverage"]
    after = cal["holdout_coverage"]
    groups = ["跌破下界 P10", "突破上界 P90"]
    before_vals = [raw["p10_breach"] * 100, raw["p90_breach"] * 100]
    after_vals = [after["p10_breach"] * 100, after["p90_breach"] * 100]

    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    x = np.arange(len(groups))
    width = 0.32
    bars1 = ax.bar(x - width / 2, before_vals, width, color=GRAY, label="校准前")
    bars2 = ax.bar(x + width / 2, after_vals, width, color=GREEN, label="校准后")
    for bars, values in ((bars1, before_vals), (bars2, after_vals)):
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.25,
                    f"{value:.1f}%", ha="center", fontsize=11, color=INK)
    ax.axhline(10, color=AMBER, linestyle="--", linewidth=1.4)
    ax.text(1.35, 10.35, "承诺值 10%", color=AMBER, fontsize=10, ha="right")
    ax.set_xticks(x, groups, fontsize=11)
    ax.set_ylabel("实际发生比例（%）")
    ax.set_ylim(0, max(before_vals) * 1.35)
    style_axes(ax)
    ax.legend(frameon=False, fontsize=10, loc="upper left")
    ax.set_title("它说 10% 就真是 10%：区间校准把误差压到 0.3 个百分点以内",
                 fontsize=12.5, color=INK, pad=12)
    save(fig, "02_区间可靠性.png")


# ---------------------------------------------------------------- 3 风险阶梯
def fig_ladder(run):
    ladder = pd.DataFrame(run["ladder"])
    tiers = preferences_mod.RISK_TIERS
    labels = ["保守", "稳健", "平衡", "进取", "激进"]
    fig, axes = plt.subplots(1, 5, figsize=(12.6, 3.4), sharey=False)
    for ax, label, tier, (_, row) in zip(axes, labels, tiers, ladder.iterrows()):
        ax.set_axis_off()
        ax.add_patch(
            FancyBboxPatch((0.04, 0.04), 0.92, 0.92, boxstyle="round,pad=0.02,rounding_size=0.08",
                           linewidth=0, facecolor="#f4f7f3", transform=ax.transAxes)
        )
        ax.text(0.5, 0.84, label, ha="center", va="center", fontsize=15, color=INK,
                fontweight="bold", transform=ax.transAxes)
        ax.text(0.5, 0.60, f"{row['cvar95'] * 100:.0f}%", ha="center", va="center",
                fontsize=25, color=GREEN, fontweight="bold", transform=ax.transAxes)
        ax.text(0.5, 0.44, "最差月份平均亏", ha="center", va="center", fontsize=8.5,
                color="#6b7580", transform=ax.transAxes)
        ax.text(0.5, 0.26, f"{int(row['positions'])} 只", ha="center", va="center",
                fontsize=12, color=INK, transform=ax.transAxes)
        ax.text(0.5, 0.13, f"现金下限 {tier['cash_floor'] * 100:.0f}%", ha="center", va="center",
                fontsize=8, color="#6b7580", transform=ax.transAxes)
    fig.suptitle("五档风险阶梯：先定「能亏多少」，系统再决定买几只、留多少现金",
                 fontsize=12.5, color=INK, y=1.05)
    save(fig, "03_风险阶梯.png")


# ---------------------------------------------------------------- 4 推荐组合
def fig_portfolio(run):
    rows = run["selected"]["rows"]
    stocks = {s["symbol"]: s for s in (run.get("evidence") or {}).get("stocks", [])}
    frame = pd.DataFrame(rows)
    frame = frame[frame["symbol"].isin(stocks)].head(10).iloc[::-1]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.6), sharey=True,
                                   gridspec_kw={"width_ratios": [1.0, 1.35], "wspace": 0.08})
    y = np.arange(len(frame))
    weights = frame["weight"].to_numpy() * 100
    ax1.barh(y, weights, color=GREEN, height=0.6)
    for yi, value in zip(y, weights):
        ax1.text(value + 0.12, yi, f"{value:.1f}%", va="center", fontsize=8.5, color=INK)
    ax1.set_yticks(y, [f"{r['name']}  {r['symbol']}" for _, r in frame.iterrows()], fontsize=9)
    ax1.set_xlabel("建议权重（%）")
    ax1.set_xlim(0, max(weights) * 1.35)
    style_axes(ax1, grid_axis="x")

    for yi, (_, row) in zip(y, frame.iterrows()):
        item = stocks[row["symbol"]]
        low, mid, high = item["P10"] * 100, item["P50"] * 100, item["P90"] * 100
        ax2.plot([low, high], [yi, yi], color="#9db8ab", linewidth=6, solid_capstyle="round", zorder=1)
        ax2.plot([mid], [yi], marker="o", color=GREEN, markersize=6, zorder=2)
    ax2.axvline(0, color="#b9c2bc", linewidth=0.9)
    ax2.set_xlabel("未来 20 日收益区间：横条 P10–P90，圆点 P50（%）")
    style_axes(ax2, grid_axis="x")
    ax1.set_title("买什么、买多少", fontsize=11.5, color=INK, loc="left")
    ax2.set_title("可能赚多少、最坏亏多少", fontsize=11.5, color=INK, loc="left")
    fig.suptitle("一次分析的输出：10 只股票 + 权重 + 收益区间", fontsize=12.5, color=INK, y=1.02)
    save(fig, "04_推荐组合.png")


# ---------------------------------------------------------------- 5 基本面增益
def fig_gain(compare):
    base = compare["baseline_same_window"]
    ext = compare["extended"]
    metrics = [
        ("排序能力 Rank IC", base["ic_mean"], ext["ic_mean"]),
        ("独立 IC", base["indep_ic"], ext["indep_ic"]),
        ("IC 信息比", base["ic_ir"], ext["ic_ir"]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.6))
    for ax, (label, b, e) in zip(axes, metrics):
        bars = ax.bar(["价量", "价量+基本面"], [b, e], color=[GRAY, GREEN], width=0.52)
        for bar, value in zip(bars, [b, e]):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{value:.3f}",
                    ha="center", va="bottom", fontsize=11, color=INK)
        gain = e / b - 1
        ax.text(0.5, 0.92, f"+{gain * 100:.0f}%", transform=ax.transAxes, ha="center",
                fontsize=15, color=AMBER, fontweight="bold")
        ax.set_title(label, fontsize=11, color=INK)
        ax.set_ylim(0, max(b, e) * 1.35)
        style_axes(ax)
        ax.tick_params(axis="x", labelsize=9)
    fig.suptitle("加入 4 个基本面因子后，同一窗口下排序能力提升 6%–11%",
                 fontsize=12.5, color=INK, y=1.04)
    save(fig, "05_基本面增益.png")


# ---------------------------------------------------------------- 6 十年回测
def fig_backtest(bt):
    curves = bt["curves"]
    table = pd.DataFrame(bt["table"])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.6, 5.6), sharex=True,
                                   gridspec_kw={"height_ratios": [2.2, 1.0], "hspace": 0.08})
    styles = {"rank_R1": ("保守档", GRAY), "rank_R5.5": ("平衡档", GREEN)}
    for key, (label, color) in styles.items():
        series = pd.Series(curves[key]).sort_index()
        series.index = pd.to_datetime(series.index)
        nav = series / series.iloc[0]
        ax1.plot(nav.index, nav, color=color, linewidth=1.6, label=label)
        drawdown = nav / nav.cummax() - 1
        ax2.fill_between(drawdown.index, drawdown * 100, 0, color=color, alpha=0.25, linewidth=0)
    ax1.set_ylabel("净值（起点 = 1）")
    ax1.legend(frameon=False, fontsize=9, loc="upper left")
    style_axes(ax1)
    ax2.set_ylabel("回撤（%）")
    style_axes(ax2)
    row = table[table["risk"] == 5.5].iloc[0]
    ax1.text(0.02, 0.06,
             f"平衡档：年化 {row['annual_return'] * 100:.1f}%，最大回撤 {row['max_drawdown'] * 100:.0f}%\n"
             f"保守档：回撤明显更小，收益相应更低\n"
             f"等权基准：年化 {row['benchmark_annual_return'] * 100:.1f}%，夏普 0.93",
             transform=ax1.transAxes, fontsize=8.5, color="#4b5563", va="bottom")
    ax1.set_title("10 年组合层回测：档位越保守，回撤越小", fontsize=12.5, color=INK, pad=10)
    save(fig, "06_十年回测.png")


# ---------------------------------------------------------------- 7 组合体检
def fig_diagnosis(panels, run):
    rows = run["selected"]["rows"]
    holdings = pd.Series({r["symbol"]: r["weight"] for r in rows})
    expected = pd.Series({r["symbol"]: r["expected"] for r in rows})
    industry = panel_mod.industry_proxy(panels)
    returns = panels.close.pct_change(fill_method=None)
    scenarios = portfolio_mod.monthly_scenarios(returns)
    preference = preferences_mod.resolve(5.5, 2)
    report = diagnosis_mod.diagnose(
        holdings, preference, target=holdings, scenarios=scenarios,
        industries=industry, names=panels.meta["name"], expected=expected,
    )
    items = report.get("items") or []
    if not items:
        return None

    color_map = {"green": GREEN, "yellow": YELLOW, "red": RED}
    label_map = {"green": "正常", "yellow": "留意", "red": "需要处理"}
    fig, ax = plt.subplots(figsize=(11.2, 4.4))
    ax.set_axis_off()
    ax.set_xlim(0, 2.3)
    ax.set_ylim(0, len(items) + 0.4)
    for index, item in enumerate(items):
        y = len(items) - index
        color = color_map.get(item["status"], GRAY)
        ax.add_patch(plt.Rectangle((0.0, y - 0.36), 0.01, 0.72, color=color, linewidth=0))
        ax.text(0.035, y, item["label"], va="center", fontsize=11.5, color=INK, fontweight="bold")
        evidence = item["evidence"]
        if len(evidence) > 46:
            evidence = evidence[:45] + "…"
        ax.text(0.42, y, evidence, va="center", fontsize=9, color="#4b5563")
        ax.text(2.26, y, label_map.get(item["status"], ""), va="center", ha="right",
                fontsize=10, color=color, fontweight="bold")
    ax.set_title("组合体检：六个维度一次看完，红灯项直接给处理建议",
                 fontsize=12.5, color=INK, pad=12)
    save(fig, "07_组合体检.png")
    return report


# ---------------------------------------------------------------- 8 端到端流程
def fig_flow():
    steps = [
        ("采集", "6 分钟", "997 只 × 3481 天"),
        ("特征", "3 分钟", "41 个候选 → 14 个"),
        ("训练", "9 分钟", "3 分位 × 3 种子"),
        ("校准", "<1 分钟", "区间可信度 10.2%"),
        ("组合", "<1 分钟", "五档 / 整手 / 限额"),
        ("网页", "点一下", "清单 + 诊断 + 简报"),
    ]
    fig, ax = plt.subplots(figsize=(13.0, 2.6))
    ax.set_axis_off()
    ax.set_xlim(0, len(steps) * 2)
    ax.set_ylim(0, 1)
    for index, (name, time, detail) in enumerate(steps):
        x = index * 2
        ax.add_patch(
            FancyBboxPatch((x + 0.12, 0.18), 1.46, 0.64, boxstyle="round,pad=0.02,rounding_size=0.08",
                           linewidth=0, facecolor="#f4f7f3")
        )
        ax.text(x + 0.85, 0.62, name, ha="center", va="center", fontsize=12.5, color=INK,
                fontweight="bold")
        ax.text(x + 0.85, 0.42, time, ha="center", va="center", fontsize=14, color=GREEN,
                fontweight="bold")
        ax.text(x + 0.85, 0.28, detail, ha="center", va="center", fontsize=7.8, color="#6b7580")
        if index < len(steps) - 1:
            ax.annotate("", xy=(x + 2.02, 0.5), xytext=(x + 1.62, 0.5),
                        arrowprops=dict(arrowstyle="-|>", color="#a9b6ad", linewidth=1.4))
    ax.set_title("一条链路：从公开数据到可下单清单，中间不需要人工干预",
                 fontsize=12.5, color=INK, pad=6)
    save(fig, "08_端到端流程.png")


def main():
    compare = load("fund_compare.json")
    run = load("extended_run.json")
    bt = load("long_bt_rank_small.json")
    panels = panel_mod.load_snapshot(RUN_ID)

    fig_scale(panels)
    fig_coverage(run)
    fig_ladder(load("sim15.json"))
    fig_portfolio(run)
    fig_gain(compare)
    fig_backtest(bt)
    fig_diagnosis(panels, run)
    fig_flow()
    print("done")


if __name__ == "__main__":
    main()
