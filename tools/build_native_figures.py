"""Build native matplotlib figures from project results.

Each output is a normal chart: axes, data marks, labels and legends. No slide
headers, page footers or card layouts are used.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
from matplotlib.patches import FancyArrowPatch, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cost_charts as cc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "v2" / "docs" / "reports" / "ppt-data"
CHARTS = ROOT / "v2" / "presentation" / "quantguard-ppt" / "assets" / "charts"
PNG_DIR = CHARTS / "png"

INK = "#17211f"
MUTED = "#5f6b68"
GRID = "#dfe5e2"
TEAL = "#0f766e"
TEAL_LIGHT = "#78aaa3"
RED = "#bf3f38"
GOLD = "#c17a24"
BLUE = "#4d6f86"
GRAY = "#9aa6a2"

plt.rcParams.update(
    {
        "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
        "font.family": "sans-serif",
        "axes.unicode_minus": False,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "axes.titlecolor": INK,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.frameon": False,
        "legend.fontsize": 8.5,
    }
)

ISSUES: dict[str, list[str]] = {}


def style_axes(ax, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    if grid_axis:
        ax.grid(axis=grid_axis, linestyle="--", linewidth=0.7, color=GRID, alpha=0.85)
        ax.set_axisbelow(True)


def segment_intersects_box(start, end, box) -> bool:
    x0, y0 = float(start[0]), float(start[1])
    x1, y1 = float(end[0]), float(end[1])
    dx, dy = x1 - x0, y1 - y0
    lower, upper = 0.0, 1.0
    for p, q in (
        (-dx, x0 - box.x0),
        (dx, box.x1 - x0),
        (-dy, y0 - box.y0),
        (dy, box.y1 - y0),
    ):
        if abs(p) < 1e-12:
            if q < 0:
                return False
            continue
        ratio = q / p
        if p < 0:
            lower = max(lower, ratio)
        else:
            upper = min(upper, ratio)
        if lower > upper:
            return False
    return True


def legend_overlaps_data(ax, renderer) -> list[str]:
    legend = ax.get_legend()
    if legend is None:
        return []
    legend_box = legend.get_window_extent(renderer)
    issues = []
    for patch in ax.patches:
        box = patch.get_window_extent(renderer)
        overlap_x = min(box.x1, legend_box.x1) - max(box.x0, legend_box.x0)
        overlap_y = min(box.y1, legend_box.y1) - max(box.y0, legend_box.y0)
        if overlap_x > 3 and overlap_y > 3:
            issues.append("legend overlaps bar or patch")
            return issues
    for line in ax.lines:
        points = np.asarray(line.get_xydata(), dtype=float)
        if points.size == 0:
            continue
        points = points[np.isfinite(points).all(axis=1), :2]
        if points.size == 0:
            continue
        display = line.get_transform().transform(points)
        inside = (
            (display[:, 0] >= legend_box.x0)
            & (display[:, 0] <= legend_box.x1)
            & (display[:, 1] >= legend_box.y0)
            & (display[:, 1] <= legend_box.y1)
        )
        crosses = any(
            segment_intersects_box(start, end, legend_box)
            for start, end in zip(display[:-1], display[1:])
        )
        if inside.any() or crosses:
            issues.append("legend overlaps line data")
            return issues
    for collection in ax.collections:
        offsets = collection.get_offsets()
        if len(offsets) == 0:
            continue
        display = collection.get_offset_transform().transform(np.asarray(offsets))
        inside = (
            (display[:, 0] >= legend_box.x0)
            & (display[:, 0] <= legend_box.x1)
            & (display[:, 1] >= legend_box.y0)
            & (display[:, 1] <= legend_box.y1)
        )
        if inside.any():
            issues.append("legend overlaps scatter data")
            return issues
    return issues


def layout_issues(fig) -> list[str]:
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    items = []
    for ax in fig.axes:
        for text in ax.texts:
            if text.get_visible() and text.get_text().strip():
                items.append(text)
        for label in (*ax.get_xticklabels(), *ax.get_yticklabels()):
            if label.get_visible() and label.get_text().strip():
                items.append(label)
        legend = ax.get_legend()
        if legend is not None:
            items.extend(text for text in legend.get_texts() if text.get_text().strip())
        for text in (ax.title, ax.xaxis.label, ax.yaxis.label):
            if text.get_visible() and text.get_text().strip():
                items.append(text)
    for legend in fig.legends:
        items.extend(text for text in legend.get_texts() if text.get_text().strip())
    for text in fig.texts:
        if text.get_visible() and text.get_text().strip():
            items.append(text)

    boxes = []
    for text in items:
        boxes.append((text.get_text().strip(), text.get_window_extent(renderer)))

    problems = []
    for index, (left_text, left_box) in enumerate(boxes):
        for right_text, right_box in boxes[index + 1 :]:
            if not left_box.overlaps(right_box):
                continue
            overlap_x = min(left_box.x1, right_box.x1) - max(left_box.x0, right_box.x0)
            overlap_y = min(left_box.y1, right_box.y1) - max(left_box.y0, right_box.y0)
            if overlap_x > 3 and overlap_y > 3:
                problems.append(
                    f"overlap: {left_text[:18]!r} x {right_text[:18]!r} "
                    f"({overlap_x:.0f}x{overlap_y:.0f}px)"
                )
    for ax in fig.axes:
        problems.extend(legend_overlaps_data(ax, renderer))
    return problems


def save(fig, stem: str) -> None:
    if not getattr(fig, "_native_manual_layout", False):
        fig.tight_layout(pad=0.8)
    ISSUES[stem] = layout_issues(fig)
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        PNG_DIR / f"{stem}.png",
        format="png",
        dpi=220,
        bbox_inches="tight",
        pad_inches=0.08,
    )
    plt.close(fig)


def fig_workflow() -> None:
    stages = [
        ("公开数据采集", "行情 / 财务 / 行业"),
        ("清洗与因子", "对齐、去重、时点处理"),
        ("文本研判", "证据报告与 0/1 特征"),
        ("分位数建模", "LightGBM"),
        ("组合与风控", "排序、逆波动、风险预算"),
        ("网页与报告", "持仓、诊断、证据包"),
    ]
    fig, ax = plt.subplots(figsize=(11, 3.0))
    x = np.arange(len(stages))
    ax.plot(x, np.zeros(len(stages)), color=GRID, linewidth=2.5, zorder=1)
    ax.scatter(x, np.zeros(len(stages)), s=70, color=TEAL, zorder=3)
    for index, (name, detail) in enumerate(stages):
        y = 0.48 if index % 2 == 0 else -0.48
        ax.plot([index, index], [0, y - np.sign(y) * 0.12], color=GRID, linewidth=1)
        ax.text(index, y + 0.12, name, ha="center", va="bottom", fontsize=9.5, color=INK)
        ax.text(index, y - 0.13, detail, ha="center", va="top", fontsize=8, color=MUTED)
    ax.set_xlim(-0.45, len(stages) - 0.55)
    ax.set_ylim(-1.05, 1.05)
    ax.axis("off")
    ax.set_title("研究流水线", loc="left", pad=8)
    save(fig, "00_workflow")


def fig_data_slice() -> None:
    df = pd.read_csv(DATA / "daily_sample.csv", keep_default_na=False)
    for column in ("amount_yi", "turnover_pct"):
        df[column] = df[column].map(lambda value: f"{float(value):.2f}")
    for column in ("open", "high", "low", "close"):
        df[column] = df[column].map(lambda value: f"{float(value):,.2f}")
    show = df[
        [
            "date",
            "symbol",
            "name",
            "industry",
            "open",
            "high",
            "low",
            "close",
            "amount_yi",
            "turnover_pct",
        ]
    ]
    columns = ["日期", "代码", "名称", "行业", "开盘", "最高", "最低", "收盘", "成交额/亿", "换手率/%"]

    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.axis("off")
    table = ax.table(
        cellText=show.values.tolist(),
        colLabels=columns,
        cellLoc="center",
        colLoc="center",
        loc="center",
        colWidths=[0.105, 0.075, 0.085, 0.14, 0.085, 0.085, 0.085, 0.085, 0.105, 0.10],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8.5)
    table.scale(1.0, 1.45)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_linewidth(0.7)
        cell.set_facecolor("#f5f7f6" if row == 0 else "white")
        cell.set_text_props(color=INK, fontweight="bold" if row == 0 else "normal")
    ax.set_title("真实行情快照：表头与前 10 行", loc="left", pad=10)
    save(fig, "01_data_slice")


def fig_coverage() -> None:
    df = pd.read_csv(DATA / "data_coverage_by_year.csv")
    years = df["year"].astype(str)
    rows = df["rows"] / 1e4
    ready = df["factor_ready_ratio"] * 100

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))
    bars = ax1.bar(years, rows, color=BLUE, width=0.58)
    ax1.set_ylabel("样本行数（万）")
    ax1.set_title("年度样本行数", loc="left")
    ax1.set_ylim(0, rows.max() * 1.24)
    style_axes(ax1)
    for bar, value in zip(bars, rows):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            value + rows.max() * 0.025,
            f"{value:.1f}",
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
        )

    bars = ax2.bar(years, ready, color=TEAL, width=0.58)
    ax2.axhline(98, color=GOLD, linestyle="--", linewidth=1.1)
    ax2.text(len(df) - 0.45, 98.7, "98%", ha="right", va="bottom", fontsize=8, color=GOLD)
    ax2.set_ylim(60, 103)
    ax2.set_ylabel("因子就绪率（%）")
    ax2.set_title("因子就绪率", loc="left")
    style_axes(ax2)
    for bar, value in zip(bars, ready):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            value + 0.7,
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
        )
    save(fig, "02_data_coverage")


def fig_factor_map() -> None:
    df = pd.read_csv(DATA / "model_features.csv")
    df = df[df["group"] != "文本研判"].copy()
    group_order = ["量价与流动性", "价值", "质量", "成长", "风险中性"]
    palette = {
        "量价与流动性": BLUE,
        "价值": TEAL,
        "质量": TEAL_LIGHT,
        "成长": GOLD,
        "风险中性": "#8a6e4b",
    }
    df["group"] = pd.Categorical(df["group"], categories=group_order, ordered=True)
    df = df.sort_values(["group", "coverage"], ascending=[True, False]).reset_index(drop=True)
    coverage = df["coverage"] * 100

    fig, ax = plt.subplots(figsize=(8.5, 7.8))
    y = np.arange(len(df))[::-1]
    ax.barh(y, coverage, height=0.62, color=[palette[group] for group in df["group"]])
    ax.set_yticks(y)
    ax.set_yticklabels(df["label_cn"])
    ax.set_xlim(0, 108)
    ax.set_xlabel("覆盖率（%）")
    ax.set_title(f"{len(df)} 个行情与财务入模因子的覆盖率", loc="left")
    style_axes(ax, grid_axis="x")
    for yi, value in zip(y, coverage):
        label = f"{value:.3f}%" if value < 1 else f"{value:.1f}%"
        ax.text(value + 0.8, yi, label, va="center", fontsize=7.5, color=INK)
    handles = [
        Line2D([], [], marker="s", linestyle="", markersize=7, color=palette[group])
        for group in group_order
    ]
    counts = [int((df["group"] == group).sum()) for group in group_order]
    ax.legend(
        handles,
        [f"{group} ({count})" for group, count in zip(group_order, counts)],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.075),
        ncol=3,
        fontsize=7.5,
        columnspacing=1.4,
        handletextpad=0.5,
    )
    fig.subplots_adjust(left=0.28, right=0.97, top=0.96, bottom=0.17)
    fig._native_manual_layout = True
    save(fig, "03_factor_map")


def fig_ai_report() -> None:
    summary = pd.read_csv(DATA / "text_evidence_summary.csv").set_index("metric")["value"]
    reach = pd.read_csv(DATA / "ai_bias_reach.csv")
    reach["as_of"] = pd.to_datetime(reach["as_of"])

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(10.5, 4.1), gridspec_kw={"width_ratios": [0.8, 1.4]}
    )
    labels = ["证据不明确", "风险证据"]
    values = [int(summary["unclear_records"]), int(summary["risk_records"])]
    material_missing = int(summary.get("material_insufficient_records", 0))
    bars = ax1.bar(labels, values, color=[GRAY, RED], width=0.55)
    ax1.set_ylabel("报告数")
    ax1.set_title("文本研判方向分布", loc="left")
    ax1.set_ylim(0, max(values) * 1.26)
    style_axes(ax1)
    if material_missing:
        ax1.text(
            0.02,
            0.92,
            f"材料不足报告 {material_missing} 份",
            transform=ax1.transAxes,
            ha="left",
            va="top",
            fontsize=8.5,
            color=MUTED,
        )
    for bar, value in zip(bars, values):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            value + max(values) * 0.025,
            str(value),
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=INK,
        )

    ax2.plot(
        reach["as_of"],
        reach["covered_symbols"],
        color=BLUE,
        linewidth=1.8,
        marker="o",
        markersize=4,
    )
    ax2.fill_between(reach["as_of"], reach["covered_symbols"], 0, color=BLUE, alpha=0.10)
    ax2.set_ylabel("覆盖股票数")
    ax2.set_title("历史截面的文本研判覆盖", loc="left")
    ax2.set_ylim(0, reach["covered_symbols"].max() * 1.25)
    style_axes(ax2)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    last = reach.iloc[-1]
    ax2.annotate(
        f"{int(last['covered_symbols'])} 只",
        xy=(last["as_of"], last["covered_symbols"]),
        xytext=(-36, 16),
        textcoords="offset points",
        fontsize=8.5,
        color=MUTED,
        arrowprops={"arrowstyle": "-", "color": GRAY, "linewidth": 0.8},
    )
    save(fig, "04_ai_report")


def fig_label_protocol() -> None:
    fig, ax = plt.subplots(figsize=(10, 3.4))
    spans = [
        (0, 60, "#e4edf1", "训练"),
        (60, 20, "#f4eadb", "embargo"),
        (80, 40, "#e1eeea", "验证"),
    ]
    for x0, width, color, label in spans:
        ax.broken_barh([(x0, width)], (0.35, 0.3), facecolors=color, edgecolors="none")
        ax.text(x0 + width / 2, 0.50, label, ha="center", va="center", fontsize=10, color=INK)
    ax.annotate(
        "",
        xy=(40, 0.82),
        xytext=(60, 0.82),
        arrowprops={"arrowstyle": "<->", "color": GOLD, "linewidth": 1.2},
    )
    ax.text(50, 0.87, "20 日标签跨度", ha="center", va="bottom", fontsize=8.5, color=GOLD)
    ax.annotate(
        "",
        xy=(60, 0.22),
        xytext=(80, 0.22),
        arrowprops={"arrowstyle": "<->", "color": MUTED, "linewidth": 1.1},
    )
    ax.text(70, 0.14, "20 日 embargo", ha="center", va="top", fontsize=8.5, color=MUTED)
    ax.set_xlim(0, 120)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("交易日")
    ax.set_yticks([])
    ax.set_title("时间切分与标签隔离", loc="left")
    for side in ("left", "right", "top"):
        ax.spines[side].set_visible(False)
    save(fig, "05_label_protocol")


def fig_history() -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.0))

    labels = ["交易日", "理论独立窗口", "实际非重叠 IC"]
    values = [1045, 47, 26]
    colors = [BLUE, GOLD, RED]
    positions = [2, 1, 0]
    ax1.barh(positions, values, height=0.5, color=colors)
    ax1.set_yticks(positions, labels)
    ax1.set_xscale("log")
    ax1.set_xlim(10, 3000)
    ax1.set_xlabel("数量（对数刻度）")
    ax1.set_title("样本量与有效独立样本", loc="left")
    style_axes(ax1, grid_axis="x")
    for y, value in zip(positions, values):
        ax1.text(value * 1.12, y, f"{value:,}", va="center", fontsize=8.5, color=INK)

    names = ["正式研究快照", "长历史压力测试"]
    days = [1045, 2500]
    bars = ax2.barh([1, 0], days, height=0.45, color=[TEAL, GRAY])
    ax2.set_yticks([1, 0], names)
    ax2.set_xlim(0, 2900)
    ax2.set_xlabel("交易日")
    ax2.set_title("正式样本与压力测试样本", loc="left")
    style_axes(ax2, grid_axis="x")
    for bar, value in zip(bars, days):
        ax2.text(
            value + 50,
            bar.get_y() + bar.get_height() / 2,
            f"{value:,}",
            va="center",
            fontsize=8.5,
            color=INK,
        )
    save(fig, "06_history_windows")


def fig_variable_selection() -> None:
    pairs = [
        ("数据清洗", "去重、非法价格检查、前复权"),
        ("缺失值处理", "覆盖率门槛；树模型处理缺失"),
        ("特征工程", "动量、波动、流动性、估值、质量"),
        ("变量选择", "经济含义分组，再看覆盖率和稳定性"),
        ("模型训练", "LightGBM 分位数 P10 / P50 / P90"),
        ("模型评估", "Rank IC、IC IR、胜率、区间覆盖率"),
        ("时间序列验证", "三折 walk-forward，20 日 embargo"),
    ]
    fig, ax = plt.subplots(figsize=(10, 5.0))
    ax.axis("off")
    table = ax.table(
        cellText=[[left, right] for left, right in pairs],
        colLabels=["课程环节", "项目实现"],
        cellLoc="left",
        colLoc="left",
        loc="center",
        colWidths=[0.22, 0.70],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.0, 1.8)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_linewidth(0.7)
        cell.set_facecolor("#f5f7f6" if row == 0 else "white")
        cell.set_text_props(color=INK, fontweight="bold" if row == 0 else "normal")
    ax.set_title("数据挖掘与机器学习流程对应", loc="left", pad=10)
    save(fig, "07_variable_selection")


def fig_model_formula() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 4.1))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")

    def block(x, title, detail, color):
        ax.add_patch(
            Rectangle(
                (x, 2.35),
                1.55,
                1.1,
                facecolor="white",
                edgecolor=color,
                linewidth=1.2,
            )
        )
        ax.text(
            x + 0.775,
            3.10,
            title,
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=color,
        )
        ax.text(
            x + 0.775,
            2.70,
            detail,
            ha="center",
            va="center",
            fontsize=7.8,
            color=MUTED,
            linespacing=1.35,
        )

    blocks = [
        (0.15, "26 个特征", "量价 · 价值 · 质量\n成长 · 风险 · AI", BLUE),
        (2.05, "LightGBM", "P10 / P50 / P90", TEAL),
        (3.95, "稳健合成", "0.35·P50 + 0.65·均值", TEAL),
        (5.85, "风格中性化", "Beta / 市值 / 行业", GOLD),
        (7.75, "AI 偏置", "±1.5%", RED),
    ]
    for item in blocks:
        block(*item)
    for x0 in (1.70, 3.60, 5.50, 7.40):
        ax.add_patch(
            FancyArrowPatch(
                (x0, 2.90),
                (x0 + 0.34, 2.90),
                arrowstyle="-|>",
                mutation_scale=11,
                color=GRAY,
                linewidth=1.1,
            )
        )

    ax.text(
        5.0,
        1.55,
        r"score$_i$ = Residual$_{Beta,Size,Industry}$(0.35·P50$_i$ + 0.65·μ$_i$)"
        r" + 1.5%·1[positive] - 1.5%·1[negative]",
        ha="center",
        va="center",
        fontsize=10,
        color=INK,
    )
    ax.text(
        5.0,
        1.02,
        r"μ$_i$ = (P10$_i$ + P50$_i$ + P90$_i$) / 3",
        ha="center",
        va="center",
        fontsize=9,
        color=MUTED,
    )
    ax.text(
        5.0,
        0.53,
        r"分位数损失：min$_f$ Σ ρ$_τ$(y$_i$ - f(x$_i$)),  τ ∈ {0.1, 0.5, 0.9}",
        ha="center",
        va="center",
        fontsize=9,
        color=MUTED,
    )
    ax.set_title("模型结构与得分公式", loc="left", pad=8)
    save(fig, "08_model_formula")


def fig_validation() -> None:
    run = cc.load("v2-final-run.json")
    metrics = run["metrics"]
    series = pd.Series(metrics["top_series"])
    series.index = pd.to_datetime(series.index)
    series = series.sort_index()
    rolling = series.rolling(20, min_periods=5).mean() * 100
    raw = metrics["calibration"]["raw_coverage"]
    aci = metrics["calibration"]["holdout_coverage"]

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.8, 1.0]}
    )
    ax1.plot(
        series.index,
        series * 100,
        color=BLUE,
        linewidth=0.6,
        alpha=0.35,
        label="逐日 Top 组超额",
    )
    ax1.plot(rolling.index, rolling, color=TEAL, linewidth=1.8, label="20 日均值")
    ax1.axhline(0, color=GRAY, linewidth=0.8)
    ax1.set_ylabel("相对基准超额（%）")
    ax1.set_title("Top 分组超额收益", loc="left")
    style_axes(ax1)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=4))

    labels = ["P10 突破率", "P90 突破率"]
    raw_values = [raw["p10_breach"] * 100, raw["p90_breach"] * 100]
    aci_values = [aci["p10_breach"] * 100, aci["p90_breach"] * 100]
    x = np.arange(len(labels))
    width = 0.34
    ax2.bar(x - width / 2, raw_values, width, color=RED, label="校准前")
    ax2.bar(x + width / 2, aci_values, width, color=TEAL, label="校准后")
    ax2.axhline(10, color=GOLD, linestyle="--", linewidth=1.1)
    ax2.text(-0.42, 10.45, "名义 10%", color=GOLD, fontsize=8, ha="left", va="bottom")
    ax2.set_xticks(x, labels)
    ax2.set_ylim(0, 18)
    ax2.set_ylabel("实际突破率（%）")
    ax2.set_title("区间覆盖率校准", loc="left")
    style_axes(ax2)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    for positions, values in (
        (x - width / 2, raw_values),
        (x + width / 2, aci_values),
    ):
        for xi, value in zip(positions, values):
            ax2.text(
                xi,
                value + 0.35,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color=INK,
            )
    fig.subplots_adjust(left=0.09, right=0.98, top=0.91, bottom=0.24, wspace=0.24)
    fig._native_manual_layout = True
    save(fig, "09_validation")


def fig_portfolio_choice() -> None:
    payload = cc.load("v2-final-backtest-modes-neutral-50k.json")
    rows = payload["table"]
    risks = [5.5, 10.0]

    def value(mode, risk, field):
        for row in rows:
            if row["mode"] == mode and abs(float(row["risk"]) - risk) < 1e-9:
                return float(row[field])
        raise KeyError((mode, risk, field))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.1))
    x = np.arange(len(risks))
    width = 0.34
    configurations = [
        ("optimize", "CVaR 线性规划", RED),
        ("rank", "排序 + 逆波动", TEAL),
    ]
    for mode, label, color in configurations:
        annual = [value(mode, risk, "annual_return") * 100 for risk in risks]
        sharpe = [value(mode, risk, "sharpe") for risk in risks]
        offset = -width / 2 if mode == "optimize" else width / 2
        bars = ax1.bar(x + offset, annual, width, color=color, label=label)
        ax2.bar(x + offset, sharpe, width, color=color, label=label)
        for bar, metric in zip(bars, annual):
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                metric + 1.0 if metric >= 0 else metric - 1.0,
                f"{metric:.1f}%",
                ha="center",
                va="bottom" if metric >= 0 else "top",
                fontsize=8,
                color=INK,
            )
        for xi, metric in zip(x + offset, sharpe):
            ax2.text(
                xi,
                metric + 0.04 if metric >= 0 else metric - 0.04,
                f"{metric:.2f}",
                ha="center",
                va="bottom" if metric >= 0 else "top",
                fontsize=8,
                color=INK,
            )

    for ax, title in ((ax1, "年化收益"), (ax2, "Sharpe")):
        ax.axhline(0, color=GRAY, linewidth=0.8)
        ax.set_xticks(x, [f"风险档 {risk:g}" for risk in risks])
        ax.set_title(title, loc="left")
        style_axes(ax)
    ax1.set_ylabel("年化收益（%）")
    ax2.set_ylabel("Sharpe")
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.01),
        ncol=2,
        frameon=False,
    )
    fig.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.20, wspace=0.22)
    fig._native_manual_layout = True
    save(fig, "09b_portfolio_choice")


def fig_risk_ladder() -> None:
    df = pd.read_csv(DATA / "risk_ladder.csv")
    labels = [f"{risk:g}\n{tier}" for risk, tier in zip(df["risk"], df["tier"])]
    x = np.arange(len(df))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))
    annual = df["annual_return"] * 100
    bars = ax1.bar(x, annual, color=[BLUE, TEAL_LIGHT, TEAL, GOLD], width=0.55)
    benchmark = df["benchmark_annual_return"].iloc[0] * 100
    ax1.axhline(benchmark, color=GRAY, linestyle="--", linewidth=1.0)
    ax1.text(
        len(df) - 0.5,
        benchmark + 1.0,
        f"等权基准 {benchmark:.1f}%",
        ha="right",
        va="bottom",
        fontsize=8,
        color=MUTED,
    )
    ax1.set_xticks(x, labels)
    ax1.set_ylim(0, annual.max() * 1.24)
    ax1.set_ylabel("年化收益（%）")
    ax1.set_title("风险档位年化收益", loc="left")
    style_axes(ax1)
    for bar, value in zip(bars, annual):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            value + 1.0,
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
        )

    drawdown = df["max_drawdown"] * 100
    ax2.bar(x, drawdown, color=RED, width=0.55)
    ax2.set_xticks(x, labels)
    ax2.set_ylim(drawdown.min() * 1.25, 0)
    ax2.set_ylabel("最大回撤（%）")
    ax2.set_title("风险档位最大回撤", loc="left")
    style_axes(ax2)
    for xi, value in zip(x, drawdown):
        ax2.text(
            xi,
            value - 0.7,
            f"{value:.1f}%",
            ha="center",
            va="top",
            fontsize=8,
            color=INK,
        )
    save(fig, "10_risk_ladder")


def fig_equity() -> None:
    curve = pd.read_csv(DATA / "equity_curve_daily.csv", parse_dates=["date"])
    yearly = pd.read_csv(DATA / "yearly_returns.csv", keep_default_na=False)
    equity = curve["net_value"] * 50_000
    drawdown = (equity / equity.cummax() - 1) * 100

    fig = plt.figure(figsize=(10.5, 6.6))
    grid = fig.add_gridspec(2, 2, height_ratios=[1.2, 0.9], hspace=0.42, wspace=0.24)

    ax1 = fig.add_subplot(grid[0, :])
    ax1.plot(curve["date"], equity, color=TEAL, linewidth=1.7)
    ax1.set_ylabel("账户权益（元）")
    ax1.set_title("5 万元账户净值（扣费后）", loc="left")
    style_axes(ax1)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax1.tick_params(axis="x", labelsize=8)
    ax1.set_ylim(equity.min() * 0.94, equity.max() * 1.10)
    ax1.annotate(
        f"期末 {equity.iloc[-1]:,.0f} 元",
        xy=(curve["date"].iloc[-1], equity.iloc[-1]),
        xytext=(-84, 10),
        textcoords="offset points",
        fontsize=8,
        color=TEAL,
    )

    ax2 = fig.add_subplot(grid[1, 0])
    ax2.fill_between(curve["date"], drawdown, 0, color=RED, alpha=0.18)
    ax2.plot(curve["date"], drawdown, color=RED, linewidth=0.9)
    ax2.set_ylabel("回撤（%）")
    ax2.set_title("回撤", loc="left")
    style_axes(ax2)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.set_ylim(drawdown.min() * 1.15, 2)
    worst_index = int(drawdown.idxmin())
    ax2.annotate(
        f"{drawdown.iloc[worst_index]:.1f}%",
        xy=(curve["date"].iloc[worst_index], drawdown.iloc[worst_index]),
        xytext=(12, 12),
        textcoords="offset points",
        fontsize=8,
        color=RED,
        arrowprops={"arrowstyle": "-", "color": RED, "linewidth": 0.7},
    )

    ax3 = fig.add_subplot(grid[1, 1])
    colors = [TEAL if value > 0 else RED for value in yearly["return"]]
    bars = ax3.bar(yearly["year"], yearly["return"], color=colors, width=0.55)
    ax3.axhline(0, color=GRAY, linewidth=0.8)
    ax3.set_ylabel("年度收益（%）")
    ax3.set_title("逐年收益", loc="left")
    style_axes(ax3)
    ax3.set_ylim(min(0, yearly["return"].min() * 1.25), yearly["return"].max() * 1.22)
    for bar, value in zip(bars, yearly["return"]):
        ax3.text(
            bar.get_x() + bar.get_width() / 2,
            value + 1.5 if value >= 0 else value - 1.5,
            f"{value:.1f}%",
            ha="center",
            va="bottom" if value >= 0 else "top",
            fontsize=8,
            color=INK,
        )
    fig.subplots_adjust(left=0.10, right=0.98, top=0.92, bottom=0.10, hspace=0.42, wspace=0.24)
    fig._native_manual_layout = True
    save(fig, "11_equity_curve")


def fig_stress() -> None:
    df = pd.read_csv(DATA / "long_horizon_stress_test.csv")
    x = np.arange(len(df))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))

    bars = ax1.bar(x, df["annual_return"], color=[BLUE, TEAL, GRAY], width=0.55)
    ax1.set_xticks(x, df["strategy"])
    ax1.set_ylim(0, df["annual_return"].max() * 1.22)
    ax1.set_ylabel("年化收益（%）")
    ax1.set_title("十年压力测试：年化收益", loc="left")
    style_axes(ax1)
    for bar, row in zip(bars, df.itertuples()):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            row.annual_return + 0.7,
            f"{row.annual_return:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
        )
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            1.0,
            f"Sharpe {row.sharpe:.2f}",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color="white",
        )

    ax2.bar(x, df["max_drawdown"], color=RED, width=0.55)
    ax2.set_xticks(x, df["strategy"])
    ax2.set_ylim(df["max_drawdown"].min() * 1.25, 0)
    ax2.set_ylabel("最大回撤（%）")
    ax2.set_title("十年压力测试：最大回撤", loc="left")
    style_axes(ax2)
    for xi, value in zip(x, df["max_drawdown"]):
        ax2.text(
            xi,
            value - 1.0,
            f"{value:.1f}%",
            ha="center",
            va="top",
            fontsize=8,
            color=INK,
        )
    save(fig, "13_stress_test")


def fig_repo_map() -> None:
    entries = [
        "data/                 raw snapshots, derived factors",
        "data_agent/           crawler, AI report service, frontend",
        "v2/research/          features, scoring, backtest, portfolio",
        "v2/presentation/      chart build and presentation assets",
        "tools/                cost probes, exports and plotting",
        "reports/              model, backtest and cost results",
        "tests/                data, factor, model and API checks",
    ]
    fig, ax = plt.subplots(figsize=(9.5, 4.3))
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, len(entries) + 0.2)
    for index, entry in enumerate(entries):
        y = len(entries) - index - 0.45
        ax.text(0.02, y, entry, family="Consolas", fontsize=9, color=INK, va="center")
    ax.set_title("Repository layout", loc="left", pad=10)
    save(fig, "14_repo_map")


ALL = [
    ("00", fig_workflow),
    ("01", fig_data_slice),
    ("02", fig_coverage),
    ("03", fig_factor_map),
    ("04", fig_ai_report),
    ("05", fig_label_protocol),
    ("06", fig_history),
    ("07", fig_variable_selection),
    ("08", fig_model_formula),
    ("09", fig_validation),
    ("09b", fig_portfolio_choice),
    ("10", fig_risk_ladder),
    ("11", fig_equity),
    ("13", fig_stress),
    ("14", fig_repo_map),
]


def fig_cost_tradeoff(cost: dict) -> None:
    scenarios = cost["product_planning"]["scenarios"]
    labels = [
        f"{item['capital_cny'] / 10000:g} 万 · {item['avg_positions']:.0f} 只 · {item['stage'].split()[0]}"
        for item in scenarios
    ]
    gross = np.array([item["annual_gross_excess_cny"] for item in scenarios])
    total_cost = np.array([item["annual_total_cost_cny"] for item in scenarios])
    net = np.array([item["annual_net_excess_cny"] for item in scenarios])
    cost_share = np.array([item["cost_share_of_gross_excess_pct"] for item in scenarios])
    drawdown = np.abs(np.array([item["max_drawdown_pct"] for item in scenarios]))
    y = np.arange(len(scenarios))[::-1]

    fig, (ax1, ax2) = plt.subplots(
        1, 2,
        figsize=(12, 5.4),
        gridspec_kw={"width_ratios": [1.25, 1.0]},
    )
    ax1.barh(
        y,
        gross,
        height=0.60,
        color=TEAL_LIGHT,
        label="年度毛超额收益",
    )
    ax1.barh(
        y,
        total_cost,
        height=0.28,
        color=RED,
        label="年度直接成本",
    )
    ax1.set_yticks(y, labels)
    ax1.set_xscale("log")
    ax1.set_xlim(100, max(gross) * 2.2)
    ax1.xaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"{value / 10000:g}万" if value >= 10000 else f"{value:g}")
    )
    ax1.set_xlabel("年度金额（元，对数刻度）")
    ax1.set_title("收益规模与直接成本", loc="left")
    style_axes(ax1, grid_axis="x")
    for index, (gross_value, net_value, ratio) in enumerate(
        zip(gross, net, [item["benefit_cost_ratio"] for item in scenarios])
    ):
        net_text = f"{net_value / 10000:.2f}万" if net_value >= 10000 else f"{net_value:,.0f}元"
        ax1.text(
            gross_value * 1.08,
            y[index],
            f"净超额 {net_text} · 收益成本比 {ratio:.1f}×",
            va="center",
            fontsize=7.8,
            color=INK,
        )

    ax2.barh(
        y + 0.17,
        cost_share,
        height=0.32,
        color=RED,
        label="成本占毛超额收益",
    )
    ax2.barh(
        y - 0.17,
        drawdown,
        height=0.32,
        color=BLUE,
        label="历史最大回撤",
    )
    ax2.axvline(15, color=RED, linestyle=(0, (4, 3)), linewidth=1.1, label="成本门槛 15%")
    ax2.axvline(35, color=BLUE, linestyle=(0, (4, 3)), linewidth=1.1, label="回撤参考 35%")
    ax2.set_yticks(y, [])
    ax2.set_xlim(0, 46)
    ax2.set_xlabel("百分比（%）")
    ax2.set_title("成本承载与风险约束", loc="left")
    style_axes(ax2, grid_axis="x")
    for index, (share, mdd) in enumerate(zip(cost_share, drawdown)):
        ax2.text(share + 0.7, y[index] + 0.17, f"{share:.1f}%", va="center", fontsize=7.8, color=RED)
        ax2.text(mdd + 0.7, y[index] - 0.17, f"{mdd:.1f}%", va="center", fontsize=7.8, color=BLUE)

    handles1, legend1 = ax1.get_legend_handles_labels()
    handles2, legend2 = ax2.get_legend_handles_labels()
    fig.legend(
        handles1 + handles2,
        legend1 + legend2,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.015),
        ncol=4,
        frameon=False,
    )
    fig.suptitle("单户产品经济性：规模、成本覆盖与风险约束", x=0.075, y=0.965, ha="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(
        0.075,
        0.905,
        "15% 成本覆盖线与 35% 回撤为内部上线门槛，不是收益保证；未货币化人工与设备折旧。",
        fontsize=8.5,
        color=MUTED,
    )
    fig.subplots_adjust(left=0.135, right=0.98, top=0.83, bottom=0.24, wspace=0.30)
    fig._native_manual_layout = True
    save(fig, "12_cost_tradeoff")


def fig_cost_sensitivity(sensitivity: dict) -> None:
    rows = sensitivity["scenarios"]
    names = {
        "base": "基准成本模型",
        "slippage_0": "零滑点",
        "slippage_2x": "滑点翻倍（千 2）",
        "no_commission": "零佣金 + 免最低 5 元",
        "no_lots": "关闭整手（连续权重）",
        "capital_1m": "100 万账户（9 只）",
    }
    labels = [names.get(row["key"], row["key"]) for row in rows]
    returns = [row["annual_return_pct"] for row in rows]
    fees = [row["fees_cny"] for row in rows]
    colors = [
        RED if row["key"] == "capital_1m" else TEAL if row["key"] == "base" else BLUE
        for row in rows
    ]
    y = np.arange(len(rows))[::-1]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.6), sharey=True)
    ax1.barh(y, returns, height=0.55, color=colors)
    ax1.set_yticks(y, labels)
    ax1.set_xlim(0, max(returns) * 1.20)
    ax1.set_xlabel("年化收益（%，历史模拟）")
    ax1.set_title("成本假设敏感性：收益", loc="left")
    style_axes(ax1, grid_axis="x")
    for yi, value in zip(y, returns):
        ax1.text(value + 0.5, yi, f"{value:.2f}%", va="center", fontsize=8, color=INK)

    ax2.barh(y, fees, height=0.55, color=colors)
    ax2.set_yticks(y, [])
    ax2.set_xlim(0, max(fees) * 1.25)
    ax2.set_xlabel("累计交易费用（元，3.78 年）")
    ax2.set_title("成本假设敏感性：费用", loc="left")
    style_axes(ax2, grid_axis="x")
    for yi, value in zip(y, fees):
        ax2.text(
            value + max(fees) * 0.012,
            yi,
            f"{value:,.2f}",
            va="center",
            fontsize=8,
            color=INK,
        )
    save(fig, "12b_cost_sensitivity")


def cost_figures() -> None:
    fig_cost_tradeoff(cc.load("cost-benefit.json"))
    fig_cost_sensitivity(cc.load("cost-sensitivity.json"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="comma-separated filename prefixes")
    args = parser.parse_args()
    wanted = [item.strip() for item in args.only.split(",") if item.strip()]

    for prefix, func in ALL:
        if wanted and not any(prefix.startswith(item) for item in wanted):
            continue
        func()
    if not wanted or any(item in ("12", "cost") for item in wanted):
        cost_figures()

    total = 0
    print("\nlayout check")
    for stem in sorted(ISSUES):
        problems = ISSUES[stem]
        total += len(problems)
        print(f"  {stem:26s} {'OK' if not problems else f'{len(problems)} issue(s)'}")
        for problem in problems[:8]:
            print(f"      - {problem}")
    print(f"\n{len(ISSUES)} figures, {total} layout issue(s)")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
