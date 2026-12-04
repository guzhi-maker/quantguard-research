# -*- coding: utf-8 -*-
"""Native matplotlib versions of the technical report figures."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import chart_style as cs

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "v2" / "artifacts"
SAMPLES = ARTIFACTS / "samples"
OUT = ARTIFACTS / "figures"

cs.configure()
ISSUES: dict[str, list[str]] = {}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fig_windows() -> None:
    lengths = np.array([250, 500, 750, 1000, 1500, 2000, 2500])
    windows = np.maximum(0, (lengths - 100) // 20)
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.plot(lengths, windows, color=cs.TEAL, marker="o", linewidth=1.8)
    ax.set_xlabel("快照交易日数")
    ax.set_ylabel("理论非重叠窗口数")
    ax.set_title("快照长度与独立标签窗口", loc="left")
    cs.style_axes(ax)
    for x, y in zip(lengths, windows):
        ax.text(x, y + 2, f"{int(y)}", ha="center", va="bottom", fontsize=8, color=cs.INK)
    cs.save(fig, OUT / "01_独立样本曲线.png", ISSUES)


def fig_fundamental_ic() -> None:
    key = load_json(OUT / "key_numbers.json")
    table = pd.DataFrame(key["fundamental_ic"]).dropna().sort_values("ic")
    selected = set(load_json(ARTIFACTS / "extended_run.json")["features"]["selected"])
    colors = [cs.TEAL if name in selected else cs.GRAY for name in table["name"]]

    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    bars = ax.barh(table["name"], table["ic"], color=colors, height=0.64)
    ax.axvline(0, color=cs.GRAY, linewidth=0.8)
    ax.set_xlabel("20 日 Rank IC")
    ax.set_title("基本面候选因子的 Rank IC", loc="left")
    cs.style_axes(ax, grid_axis="x")
    for bar, value in zip(bars, table["ic"]):
        ax.text(
            max(value, 0) + 0.0008,
            bar.get_y() + bar.get_height() / 2,
            f"{value:+.4f}",
            va="center",
            ha="left",
            fontsize=7.5,
            color=cs.INK,
        )
    cs.save(fig, OUT / "02_基本面因子IC.png", ISSUES)


def fig_ablation() -> None:
    compare = load_json(ARTIFACTS / "fund_compare.json")
    baseline = compare["baseline_same_window"]
    extended = compare["extended"]
    metrics = [
        ("Rank IC", baseline["ic_mean"], extended["ic_mean"], ".3f"),
        ("独立 IC", baseline["indep_ic"], extended["indep_ic"], ".3f"),
        ("IC IR", baseline["ic_ir"], extended["ic_ir"], ".2f"),
        ("Top 超额（%）", baseline["top_excess"] * 100, extended["top_excess"] * 100, ".2f"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(8.4, 5.4))
    for ax, (label, left, right, fmt) in zip(axes.flat, metrics):
        bars = ax.bar(["价量", "价量+基本面"], [left, right], color=[cs.GRAY, cs.TEAL], width=0.55)
        ax.set_title(label, loc="left", fontsize=10.5)
        ax.set_ylim(0, max(left, right) * 1.28)
        cs.style_axes(ax)
        for bar, value in zip(bars, [left, right]):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                format(value, fmt),
                ha="center",
                va="bottom",
                fontsize=8,
                color=cs.INK,
            )
    fig.tight_layout(pad=1.1)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "03_消融对比.png", ISSUES)


def fig_ladder() -> None:
    key = load_json(OUT / "key_numbers.json")
    ladder = pd.DataFrame(key["ladder"])
    x = np.arange(len(ladder))
    cvar = ladder["cvar95"].to_numpy() * 100
    cash = ladder["cash_weight"].to_numpy() * 100

    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    bars = ax.bar(x, cvar, color=cs.TEAL, width=0.52, label="CVaR（%）")
    ax.set_xticks(x, [f"{row.label}\n{int(row.positions)} 只" for row in ladder.itertuples()])
    ax.set_ylabel("最差月份平均亏损（%）")
    ax.set_ylim(0, max(cvar.max(), cash.max()) * 1.25)
    ax.set_title("风险档位：CVaR 与现金比例", loc="left")
    cs.style_axes(ax)
    for bar, value in zip(bars, cvar):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + 0.6,
            f"{value:.0f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=cs.INK,
        )

    ax2 = ax.twinx()
    ax2.plot(x, cash, color=cs.GOLD, marker="o", linewidth=1.8, label="现金比例（%）")
    ax2.set_ylabel("现金比例（%）", color=cs.GOLD)
    ax2.set_ylim(0, 100)
    ax2.tick_params(axis="y", colors=cs.GOLD)
    ax2.spines["top"].set_visible(False)
    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    fig.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.01),
        ncol=2,
        frameon=False,
    )
    fig.subplots_adjust(left=0.10, right=0.96, top=0.88, bottom=0.23)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "04_五档阶梯.png", ISSUES)


def fig_backtest() -> None:
    payload = load_json(SAMPLES / "long_bt_rank_small.json")
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    for key, label, color in (
        ("rank_R1", "保守档", cs.GRAY),
        ("rank_R5.5", "平衡档", cs.TEAL),
    ):
        series = pd.Series(payload["curves"][key], dtype=float).sort_index()
        series.index = pd.to_datetime(series.index)
        ax.plot(series.index, series / series.iloc[0], color=color, linewidth=1.7, label=label)
    ax.axhline(1.0, color=cs.GRAY, linestyle="--", linewidth=0.8)
    ax.set_ylabel("净值（起点 = 1）")
    ax.set_title("十年组合层回测净值", loc="left")
    cs.style_axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.subplots_adjust(left=0.10, right=0.97, top=0.90, bottom=0.22)
    fig._native_manual_layout = True
    cs.save(fig, OUT / "05_十年回测.png", ISSUES)


def fig_prediction_bands() -> None:
    run = load_json(ARTIFACTS / "extended_run.json")
    rows = [row for row in run["evidence"]["stocks"] if row.get("P90") is not None]
    fig, ax = plt.subplots(figsize=(8.4, 6.4))
    y = np.arange(len(rows))
    for index, row in enumerate(rows):
        low, mid, high = row["P10"] * 100, row["P50"] * 100, row["P90"] * 100
        ax.plot([low, high], [index, index], color=cs.BLUE, alpha=0.45, linewidth=5, solid_capstyle="round")
        ax.plot([mid], [index], marker="o", color=cs.TEAL, markersize=5)
    ax.axvline(0, color=cs.GRAY, linewidth=0.8)
    ax.set_yticks(y, [f"{row['name']}  {row['symbol']}" for row in rows])
    ax.set_xlabel("未来 20 日收益区间（%）：横条 P10-P90，圆点 P50")
    ax.set_title("个股收益分位数预测", loc="left")
    cs.style_axes(ax, grid_axis="x")
    cs.save(fig, OUT / "06_三线预测.png", ISSUES)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_windows()
    fig_fundamental_ic()
    fig_ablation()
    fig_ladder()
    fig_backtest()
    fig_prediction_bands()
    return cs.print_check(ISSUES)


if __name__ == "__main__":
    raise SystemExit(main())
