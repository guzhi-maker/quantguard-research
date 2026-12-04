# -*- coding: utf-8 -*-
"""Native matplotlib versions of the report overview figures."""

from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import chart_style as cs

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "v2" / "docs" / "reports" / "ppt-data"
ARTIFACTS = ROOT / "v2" / "artifacts"
SAMPLES = ARTIFACTS / "samples"
OUT = ARTIFACTS / "figures" / "roadshow"

cs.configure()
ISSUES: dict[str, list[str]] = {}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))




def fig_scale() -> None:
    df = pd.read_csv(DATA / "data_coverage_by_year.csv")
    years = df["year"].astype(str)
    rows = df["rows"] / 1e4
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    bars = ax.bar(years, rows, color=cs.BLUE, width=0.58)
    ax.set_ylabel("样本行数（万）")
    ax.set_title("年度数据规模", loc="left")
    ax.set_ylim(0, rows.max() * 1.24)
    cs.style_axes(ax)
    for bar, value in zip(bars, rows):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + rows.max() * 0.025,
            f"{value:.1f}",
            ha="center",
            va="bottom",
            fontsize=8,
            color=cs.INK,
        )
    cs.save(fig, OUT / "01_规模与速度.png", ISSUES)


def fig_coverage() -> None:
    run = load_json(ARTIFACTS / "extended_run.json")
    calibration = run["metrics"]["calibration"]
    raw = calibration["raw_coverage"]
    calibrated = calibration["holdout_coverage"]
    labels = ["P10 跌破率", "P90 突破率"]
    before = [raw["p10_breach"] * 100, raw["p90_breach"] * 100]
    after = [calibrated["p10_breach"] * 100, calibrated["p90_breach"] * 100]
    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    bars1 = ax.bar(x - width / 2, before, width, color=cs.RED, label="校准前")
    bars2 = ax.bar(x + width / 2, after, width, color=cs.TEAL, label="校准后")
    ax.axhline(10, color=cs.GOLD, linestyle="--", linewidth=1.1, label="名义 10%")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, max(before + after) * 1.28)
    ax.set_ylabel("实际比例（%）")
    ax.set_title("预测区间覆盖率", loc="left")
    cs.style_axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.20), ncol=3)
    for bars, values in ((bars1, before), (bars2, after)):
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value + 0.25,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color=cs.INK,
            )
    fig.subplots_adjust(left=0.10, right=0.97, top=0.90, bottom=0.25)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "02_区间可靠性.png", ISSUES)


def fig_ladder() -> None:
    run = load_json(ARTIFACTS / "extended_run.json")
    ladder = pd.DataFrame(run["ladder"])
    x = np.arange(len(ladder))
    cvar = ladder["cvar95"] * 100
    cash = ladder["cash_weight"] * 100

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 4.2))
    bars = ax1.bar(x, cvar, color=cs.TEAL, width=0.55)
    ax1.set_xticks(x, ladder["label"])
    ax1.set_ylabel("CVaR（%）")
    ax1.set_title("最差月份平均亏损", loc="left")
    ax1.set_ylim(0, cvar.max() * 1.26)
    cs.style_axes(ax1)
    for bar, value in zip(bars, cvar):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            value + 0.6,
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=cs.INK,
        )

    ax2.bar(x, cash, color=cs.GOLD, width=0.55)
    ax2.set_xticks(x, ladder["label"])
    ax2.set_ylabel("现金比例（%）")
    ax2.set_title("目标现金权重", loc="left")
    ax2.set_ylim(0, max(cash.max() * 1.26, 10))
    cs.style_axes(ax2)
    for xi, value in zip(x, cash):
        ax2.text(xi, value + 1.5, f"{value:.1f}%", ha="center", va="bottom", fontsize=8, color=cs.INK)
    cs.save(fig, OUT / "03_风险阶梯.png", ISSUES)


def fig_portfolio() -> None:
    run = load_json(ARTIFACTS / "extended_run.json")
    stocks = {row["symbol"]: row for row in run["evidence"]["stocks"]}
    rows = [row for row in run["selected"]["rows"][:10] if row["symbol"] in stocks][::-1]
    y = np.arange(len(rows))
    weights = np.array([row["weight"] * 100 for row in rows])

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(10.2, 5.0),
        sharey=True,
        gridspec_kw={"width_ratios": [1.0, 1.45], "wspace": 0.20},
    )
    bars = ax1.barh(y, weights, color=cs.TEAL, height=0.58)
    ax1.set_yticks(y, [f"{row['name']}  {row['symbol']}" for row in rows])
    ax1.set_xlabel("目标权重（%）")
    ax1.set_title("组合权重", loc="left")
    ax1.set_xlim(0, weights.max() * 1.35)
    cs.style_axes(ax1, grid_axis="x")
    for bar, value in zip(bars, weights):
        ax1.text(value + 0.12, bar.get_y() + bar.get_height() / 2, f"{value:.1f}", va="center", fontsize=8, color=cs.INK)

    for yi, row in zip(y, rows):
        stock = stocks[row["symbol"]]
        low, mid, high = stock["P10"] * 100, stock["P50"] * 100, stock["P90"] * 100
        ax2.plot([low, high], [yi, yi], color=cs.BLUE, alpha=0.45, linewidth=5, solid_capstyle="round")
        ax2.plot([mid], [yi], marker="o", color=cs.TEAL, markersize=5)
    ax2.axvline(0, color=cs.GRAY, linewidth=0.8)
    ax2.set_xlabel("未来 20 日收益（%）：P10-P90，圆点为 P50")
    ax2.set_title("收益区间", loc="left")
    cs.style_axes(ax2, grid_axis="x")
    fig.subplots_adjust(left=0.22, right=0.98, top=0.92, bottom=0.15, wspace=0.20)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "04_推荐组合.png", ISSUES)


def fig_gain() -> None:
    compare = load_json(ARTIFACTS / "fund_compare.json")
    base = compare["baseline_same_window"]
    extended = compare["extended"]
    metrics = [
        ("Rank IC", base["ic_mean"], extended["ic_mean"]),
        ("独立 IC", base["indep_ic"], extended["indep_ic"]),
        ("IC IR", base["ic_ir"], extended["ic_ir"]),
    ]
    labels = [row[0] for row in metrics]
    gains = [(row[2] / row[1] - 1) * 100 for row in metrics]
    x = np.arange(len(metrics))

    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    bars = ax.bar(x, gains, color=cs.TEAL, width=0.52)
    ax.axhline(0, color=cs.GRAY, linewidth=0.8)
    ax.set_xticks(x, labels)
    ax.set_ylabel("相对价量模型的提升（%）")
    ax.set_title("加入基本面因子后的指标变化", loc="left")
    ax.set_ylim(0, max(gains) * 1.30)
    cs.style_axes(ax)
    for bar, value, row in zip(bars, gains, metrics):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + max(gains) * 0.025,
            f"+{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=cs.INK,
        )
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            max(gains) * 1.08,
            f"{row[1]:.3f} → {row[2]:.3f}",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=cs.MUTED,
        )
    cs.save(fig, OUT / "05_基本面增益.png", ISSUES)


def fig_backtest() -> None:
    payload = load_json(SAMPLES / "long_bt_rank_small.json")
    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(9.2, 5.8),
        sharex=True,
        gridspec_kw={"height_ratios": [2.2, 1.0], "hspace": 0.18},
    )
    for key, label, color in (
        ("rank_R1", "保守档", cs.GRAY),
        ("rank_R5.5", "平衡档", cs.TEAL),
    ):
        series = pd.Series(payload["curves"][key], dtype=float).sort_index()
        series.index = pd.to_datetime(series.index)
        nav = series / series.iloc[0]
        ax1.plot(nav.index, nav, color=color, linewidth=1.6, label=label)
        drawdown = (nav / nav.cummax() - 1) * 100
        ax2.fill_between(drawdown.index, drawdown, 0, color=color, alpha=0.22)
        ax2.plot(drawdown.index, drawdown, color=color, linewidth=0.8)
    ax1.set_ylabel("净值（起点 = 1）")
    ax1.set_yticks(np.arange(1, np.ceil(ax1.get_ylim()[1]) + 1, 2))
    ax1.set_title("十年组合层回测", loc="left")
    cs.style_axes(ax1)
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.01),
        ncol=2,
        frameon=False,
    )
    ax2.set_ylabel("回撤（%）")
    cs.style_axes(ax2)
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.subplots_adjust(left=0.10, right=0.98, top=0.93, bottom=0.20, hspace=0.30)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "06_十年回测.png", ISSUES)


def fig_constraints() -> None:
    run = load_json(ARTIFACTS / "extended_run.json")
    risk = run["preference"]["risk"]
    rows = run["selected"]["rows"]
    summary = run["selected"]["summary"]
    weights = pd.Series({row["symbol"]: row["weight"] for row in rows})
    industries = {}
    for row in rows:
        industries[row["industry"]] = industries.get(row["industry"], 0) + row["weight"]
    max_industry = max(industries.values())

    labels = ["CVaR", "波动率", "现金下限", "持仓数", "单票上限", "行业上限"]
    actual = [
        summary["cvar95"],
        summary["volatility"],
        summary["cash_weight"],
        summary["positions"],
        weights.max(),
        max_industry,
    ]
    limits = [
        risk["cvar95"],
        risk["vol"],
        risk["cash_floor"],
        risk["positions"],
        risk["single_cap"],
        risk["industry_cap"],
    ]
    utilization = np.array([a / b * 100 for a, b in zip(actual, limits)])
    y = np.arange(len(labels))[::-1]

    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    colors = [cs.RED if value > 100.5 else cs.TEAL for value in utilization]
    ax.barh(y, utilization, color=colors, height=0.56)
    ax.axvline(100, color=cs.GOLD, linestyle="--", linewidth=1.1)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, max(125, utilization.max() * 1.22))
    ax.set_xlabel("实际值 / 约束值（%）")
    ax.set_title("组合约束使用率", loc="left")
    cs.style_axes(ax, grid_axis="x")
    for yi, value, a, b in zip(y, utilization, actual, limits):
        shown = f"{a:.2f}%" if b < 1 else f"{int(a)} / {int(b)}"
        ax.text(value + 2, yi, f"{value:.1f}%  ({shown})", va="center", fontsize=8, color=cs.INK)
    cs.save(fig, OUT / "07_组合体检.png", ISSUES)


def fig_flow() -> None:
    summary = pd.read_csv(
        DATA / "cost_summary.csv", encoding="utf-8-sig", keep_default_na=False
    )
    items = ["全量快照采集", "模型完整训练", "回测（分数缓存）"]
    summary = summary[summary["item"].isin(items)].copy()
    summary["item"] = pd.Categorical(summary["item"], categories=items, ordered=True)
    summary = summary.sort_values("item")

    def to_minutes(value: str, unit: str) -> float:
        text = str(value).strip()
        if unit == "s":
            return float(text.removesuffix("秒")) / 60
        match = re.fullmatch(r"(\d+)分(\d+)秒", text)
        if match:
            return int(match.group(1)) + int(match.group(2)) / 60
        return float(text.removesuffix("分钟").removesuffix("分"))

    table = pd.DataFrame(
        {
            "item": summary["item"].astype(str).tolist(),
            "minutes": [
                to_minutes(value, unit)
                for value, unit in zip(summary["value"], summary["unit"])
            ],
        }
    )
    if len(table) != len(items):
        raise ValueError(f"cost_summary.csv is missing timing rows: {items}")
    starts = np.r_[0, table["minutes"].cumsum().to_numpy()[:-1]]
    y = np.arange(len(table))[::-1]

    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    colors = [cs.BLUE, cs.TEAL, cs.GOLD]
    ax.barh(y, table["minutes"], left=starts, color=colors, height=0.52)
    ax.set_yticks(y, table["item"])
    ax.set_xlabel("累计运行时间（分钟）")
    ax.set_title("全流程实测耗时", loc="left")
    ax.set_xlim(0, table["minutes"].sum() * 1.12)
    cs.style_axes(ax, grid_axis="x")
    for yi, start, duration in zip(y, starts, table["minutes"]):
        ax.text(
            start + duration + table["minutes"].sum() * 0.01,
            yi,
            f"{duration:.2f} 分钟",
            va="center",
            fontsize=8,
            color=cs.INK,
        )
    cs.save(fig, OUT / "08_端到端流程.png", ISSUES)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_scale()
    fig_coverage()
    fig_ladder()
    fig_portfolio()
    fig_gain()
    fig_backtest()
    fig_constraints()
    fig_flow()
    return cs.print_check(ISSUES)


if __name__ == "__main__":
    raise SystemExit(main())
