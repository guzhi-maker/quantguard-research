"""用 matplotlib 出成本收益图。

读取 reports/cost-benefit.json 与 reports/cost-sensitivity.json，生成：
  v2/presentation/quantguard-ppt/assets/charts/12_cost_tradeoff.svg / png/12_cost_tradeoff.png
  v2/presentation/quantguard-ppt/assets/charts/12b_cost_sensitivity.svg / png/12b_cost_sensitivity.png

图表尺寸固定 16:9（figsize 16x9 @ 100 dpi = 1600x900），可直接放进 PPT。
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
CHARTS = ROOT / "v2" / "presentation" / "quantguard-ppt" / "assets" / "charts"
PNG_DIR = CHARTS / "png"

INK = "#17211F"
MUTED = "#5B6663"
GRID = "#D8DFDB"
TEAL = "#0F766E"
RED = "#C2413A"
GOLD = "#C47A22"
BLUE = "#4E6E81"
GRAY = "#9AA6A2"

plt.rcParams.update(
    {
        "font.sans-serif": ["Microsoft YaHei"],
        "font.family": "sans-serif",
        "axes.unicode_minus": False,
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "axes.titlepad": 12,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "axes.labelsize": 10.5,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "grid.alpha": 0.9,
        "legend.frameon": False,
        "legend.fontsize": 9.5,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    }
)


def load(name: str) -> dict:
    text = (REPORTS / name).read_text(encoding="utf-8")
    import re

    text = re.sub(r"([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])", r"\1null", text)
    return json.loads(text)


def tidy(ax, axis: str = "x") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(True, axis=axis, linestyle="--", linewidth=0.8, color=GRID, alpha=0.9)
    ax.set_axisbelow(True)


def save(fig, stem: str) -> None:
    fig.savefig(CHARTS / f"{stem}.svg", format="svg", dpi=100)
    fig.savefig(PNG_DIR / f"{stem}.png", format="png", dpi=100)
    plt.close(fig)


def fig_cost_tradeoff(cost: dict) -> None:
    api = cost["api"]
    trading = cost["trading"]
    ratios = cost["ratios"]
    fees = pd.DataFrame(cost["fee_rows"])
    fees["date"] = pd.to_datetime(fees["date"])

    fig = plt.figure(figsize=(16, 9), dpi=100)
    gs = fig.add_gridspec(
        2, 2, width_ratios=[1.0, 1.55], height_ratios=[0.16, 1.0],
        left=0.125, right=0.938, top=0.90, bottom=0.115,
        wspace=0.28, hspace=0.62,
    )
    head = fig.add_subplot(gs[0, :])
    head.axis("off")
    head.text(0, 0.62, "成本结构与累计交易费用", fontsize=23, fontweight="bold", color=INK)
    head.text(
        0, -0.05,
        "全部为实测记录或实测 token 外推；收益为 5 万本金的历史样本外模拟",
        fontsize=11.5, color=MUTED,
    )

    # (a) 成本构成，对数横轴
    ax1 = fig.add_subplot(gs[1, 0])
    labels = ["单份 AI 报告", "248 份 AI 报告", "交易成本（3.78年）"]
    values = [api["per_report_peak_cny"], api["cost_peak_cny"], trading["fees_cny"]]
    shares = [
        values[0] / (values[0] + values[1] + values[2]) * 100,
        values[1] / (values[0] + values[1] + values[2]) * 100,
        values[2] / (values[0] + values[1] + values[2]) * 100,
    ]
    colors = [GOLD, GOLD, RED]
    ys = [2, 1, 0]
    ax1.barh(ys, values, height=0.52, color=colors, edgecolor="white", linewidth=0.8)
    ax1.set_yticks(ys)
    ax1.set_yticklabels(labels)
    ax1.set_xscale("log")
    ax1.set_xlim(0.003, 20000)
    ax1.set_xlabel("人民币（对数刻度）")
    ax1.set_title("(a) 直接成本构成", loc="left")
    tidy(ax1)
    for y, value, share in zip(ys, values, shares):
        label = f"{value:,.4g} 元  ·  {('<0.001' if share < 0.001 else f'{share:.3f}')}%"
        if value > 1000:
            ax1.text(value * 0.92, y, label, va="center", ha="right", fontsize=9.5,
                     color="white", fontweight="bold")
        else:
            ax1.text(value * 1.25, y, label, va="center", ha="left", fontsize=9.5, color=INK)
    ax1.text(
        0.98, 0.06,
        f"交易成本是 API 的 {ratios['trading_to_api_multiple']:,.0f} 倍",
        transform=ax1.transAxes, ha="right", fontsize=9.5, color=RED,
    )

    # (b) 逐期交易费用与累计
    ax2 = fig.add_subplot(gs[1, 1])
    ax2.bar(
        fees["date"], fees["fee_cny"], width=18, color=BLUE, alpha=0.55,
        linewidth=0, label="单次调仓费用（元）",
    )
    ax2.set_ylabel("单次调仓费用（元）")
    ax2.set_title("(b) 46 次月度调仓的费用与累计", loc="left")
    ax2.set_ylim(0, max(fees["fee_cny"].max() * 1.45, 1))
    tidy(ax2, axis="y")
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    ax3 = ax2.twinx()
    ax3.plot(
        fees["date"], fees["fee_cny"].cumsum(), color=RED, linewidth=2.2,
        label="累计费用（元）",
    )
    ax3.set_ylabel("累计费用（元）", color=RED)
    ax3.tick_params(axis="x", labelbottom=False, bottom=False)
    ax3.tick_params(axis="y", colors=RED)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_color(RED)
    ax3.spines["right"].set_alpha(0.35)
    ax3.set_ylim(0, trading["fees_cny"] * 1.18)
    ax3.annotate(
        f"累计 {trading['fees_cny']:,.2f} 元\n年均 {trading['annual_fee_cny']:,.2f} 元",
        xy=(fees["date"].iloc[-1], trading["fees_cny"]),
        xytext=(-150, -68), textcoords="offset points",
        fontsize=9.5, color=RED,
        arrowprops=dict(arrowstyle="-", color=RED, linewidth=0.9),
    )

    handles1, labels1 = ax2.get_legend_handles_labels()
    handles2, labels2 = ax3.get_legend_handles_labels()
    ax2.legend(handles1 + handles2, labels1 + labels2, loc="upper left", ncol=2)

    fig.text(
        0.125, 0.048,
        f"账户口径：净利润 {trading['net_profit']:,.0f} 元，净利润/总成本 {ratios['net_profit_to_total_cost']:.2f} 倍；"
        f"API 占超额利润 {ratios['api_share_of_excess_profit'] * 100:.4f}%",
        fontsize=9.5, color=MUTED,
    )
    fig.text(
        0.965, 0.048, "数据：reports/cost-benefit.json", fontsize=9, color=GRAY, ha="right",
    )
    save(fig, "12_cost_tradeoff")


def fig_cost_sensitivity(sens: dict) -> None:
    rows = sens["scenarios"]
    names = {
        "base": "基准成本模型",
        "slippage_0": "零滑点",
        "slippage_2x": "滑点翻倍（千 2）",
        "no_commission": "零佣金 + 免最低 5 元",
        "no_lots": "关闭整手（连续权重）",
        "capital_1m": "100 万账户（9 只）",
    }
    labels = [names.get(r["key"], r["key"]) for r in rows]
    returns = [r["annual_return_pct"] for r in rows]
    fees = [r["fees_cny"] for r in rows]
    benchmark = 14.76

    fig = plt.figure(figsize=(16, 9), dpi=100)
    gs = fig.add_gridspec(
        2, 2, height_ratios=[0.16, 1.0], left=0.20, right=0.965,
        top=0.90, bottom=0.215, hspace=0.10, wspace=0.42,
    )
    head = fig.add_subplot(gs[0, :])
    head.axis("off")
    head.text(0, 0.62, "成本假设敏感性：六组真实回测", fontsize=23, fontweight="bold", color=INK)
    head.text(
        0, -0.05,
        "同一份分数缓存、同一回测代码，每行只改一项；8.5 档、5 万本金、历史模拟",
        fontsize=11.5, color=MUTED,
    )

    colors = [
        RED if r["key"] == "capital_1m" else (TEAL if r["key"] == "base" else BLUE)
        for r in rows
    ]
    ypos = list(range(len(rows)))[::-1]

    ax1 = fig.add_subplot(gs[1, 0])
    ax1.barh(ypos, returns, height=0.55, color=colors, edgecolor="white", linewidth=0.8)
    ax1.axvline(benchmark, color=GOLD, linestyle="--", linewidth=1.6)
    ax1.text(
        benchmark + 0.6, len(rows) - 0.62,
        f"等权基准 {benchmark}%", color=GOLD, fontsize=9.5, va="top",
    )
    ax1.set_yticks(ypos)
    ax1.set_yticklabels(labels)
    ax1.set_xlim(0, 52)
    ax1.set_xticks([0, 10, 20, 30, 40, 50])
    ax1.set_xlabel("年化收益（%，历史模拟）")
    ax1.set_title("(a) 年化收益", loc="left")
    tidy(ax1)
    for y, value in zip(ypos, returns):
        ax1.text(value + 0.8, y, f"{value:.2f}%", va="center", fontsize=9.5, color=INK)

    ax2 = fig.add_subplot(gs[1, 1])
    ax2.barh(ypos, fees, height=0.55, color=colors, edgecolor="white", linewidth=0.8)
    ax2.set_yticks(ypos)
    ax2.set_yticklabels([])
    ax2.set_xlim(0, max(fees) * 1.32)
    ax2.set_xticks([0, 20000, 40000, 60000])
    ax2.set_xlabel("累计交易费用（元，3.78 年）")
    ax2.set_title("(b) 累计交易费用", loc="left")
    tidy(ax2)
    for y, value in zip(ypos, fees):
        text = f"{value:,.2f}" if value >= 100 else f"{value:,.4f}"
        ax2.text(value + max(fees) * 0.015, y, text, va="center", fontsize=9.5, color=INK)

    band = (
        "成本假设推不翻结论：滑点从零到翻倍，年化 43.06%–45.89%，均高于等权基准 14.76%。\n"
        "真正敏感的是持仓数：8 只 43.68%，恢复默认 9 只后 25.21%。"
    )
    fig.text(0.20, 0.052, band, fontsize=10.5, color=INK, linespacing=1.6, va="bottom")
    fig.text(
        0.965, 0.055, "数据：reports/cost-sensitivity.json", fontsize=9, color=GRAY, ha="right",
    )
    save(fig, "12b_cost_sensitivity")


def main() -> int:
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig_cost_tradeoff(load("cost-benefit.json"))
    fig_cost_sensitivity(load("cost-sensitivity.json"))
    print(f"written: {CHARTS / '12_cost_tradeoff.svg'}")
    print(f"written: {CHARTS / '12b_cost_sensitivity.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
