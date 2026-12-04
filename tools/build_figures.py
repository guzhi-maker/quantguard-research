"""用 matplotlib 生成全部 PPT 图表，并自带错位检查。

用法：
    python tools/build_figures.py            # 出全部图 + 错位检查
    python tools/build_figures.py --only 09  # 只出某几张（按文件名前缀匹配）

每个图在保存前都会做一次版面检查：文字互相重叠、文字越出画布都会打印出来。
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
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cost_charts as cc  # noqa: E402  复用配色、坐标轴样式与保存函数

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "v2" / "docs" / "reports" / "ppt-data"
REPORTS = ROOT / "reports"

INK = cc.INK
MUTED = cc.MUTED
GRID = cc.GRID
TEAL = cc.TEAL
RED = cc.RED
GOLD = cc.GOLD
BLUE = cc.BLUE
GRAY = cc.GRAY

ISSUES: dict[str, list[str]] = {}
_ORIG_SAVE = cc.save  # 在替换前保存，避免递归


# --------------------------------------------------------------------------- #
# 公共版式
# --------------------------------------------------------------------------- #
def head(fig, title: str, subtitle: str = "") -> None:
    fig.text(0.055, 0.945, title, fontsize=21, fontweight="bold", color=INK)
    if subtitle:
        fig.text(0.055, 0.905, subtitle, fontsize=11, color=MUTED)
    fig.add_artist(Line2D([0.055, 0.955], [0.878, 0.878], color=GRID, linewidth=1.2))


def foot(fig, source: str) -> None:
    fig.add_artist(Line2D([0.055, 0.955], [0.055, 0.055], color=GRID, linewidth=0.9))
    fig.text(0.055, 0.028, source, fontsize=8.5, color=GRAY)


def layout_issues(fig) -> list[str]:
    """找出文字重叠、文字越界。返回可读的问题列表。"""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()

    items: list[tuple[str, object]] = []
    for ax in fig.axes:
        for text in ax.texts:
            if text.get_text().strip() and text.get_visible():
                items.append(("text", text))
        if ax.axison:
            # 只统计落在视野内的刻度，视野外的刻度不会真正绘制
            for axis, limits in (
                (ax.xaxis, sorted(ax.get_xlim())),
                (ax.yaxis, sorted(ax.get_ylim())),
            ):
                positions = list(axis.get_ticklocs())
                labels = list(axis.get_ticklabels())
                low, high = limits
                for position, label in zip(positions, labels):
                    if not (low - 1e-9 <= position <= high + 1e-9):
                        continue
                    if label.get_text().strip() and label.get_visible():
                        items.append(("tick", label))
        if ax.get_title(loc="left"):
            items.append(("title", ax.title))
        for label in (ax.xaxis.label, ax.yaxis.label):
            if label.get_text().strip():
                items.append(("axis", label))
    for text in fig.texts:
        if text.get_text().strip() and text.get_visible():
            items.append(("figtext", text))

    boxes = []
    for kind, obj in items:
        try:
            bbox = obj.get_window_extent(renderer)
        except Exception:  # pragma: no cover - 极端情况下跳过
            continue
        boxes.append((kind, obj.get_text().strip(), bbox))

    problems: list[str] = []
    for kind, text, bbox in boxes:
        if bbox.x0 < -1 or bbox.y0 < -1 or bbox.x1 > width + 1 or bbox.y1 > height + 1:
            problems.append(f"越界: {text[:22]!r} x[{bbox.x0:.0f},{bbox.x1:.0f}] y[{bbox.y0:.0f},{bbox.y1:.0f}]")

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            ka, ta, ba = boxes[i]
            kb, tb, bb = boxes[j]
            if not ba.overlaps(bb):
                continue
            ix = min(ba.x1, bb.x1) - max(ba.x0, bb.x0)
            iy = min(ba.y1, bb.y1) - max(ba.y0, bb.y0)
            if ix > 3 and iy > 3:
                problems.append(f"重叠: {ta[:16]!r} × {tb[:16]!r} ({ix:.0f}×{iy:.0f}px)")
    return problems


def save(fig, stem: str) -> None:
    ISSUES[stem] = layout_issues(fig)
    _ORIG_SAVE(fig, stem)


def gs_axes(fig, rows=1, cols=1, **kwargs):
    grid = fig.add_gridspec(rows, cols, **kwargs)
    return grid


# --------------------------------------------------------------------------- #
# 00 工作流
# --------------------------------------------------------------------------- #
def fig_workflow() -> None:
    stages = [
        ("01", "公开数据采集", "2,983 只股票\n日线 · 财务 · 行业"),
        ("02", "清洗与因子", "41 个候选字段\n26 个进入模型"),
        ("03", "AI 研究报告", "报告 + 三分类\n0/1 情绪特征"),
        ("04", "时间序列建模", "LightGBM 分位数\nwalk-forward"),
        ("05", "组合与风险", "排序 · 逆波动\n风险预算 · 整手"),
        ("06", "网页交付", "报告 · 图表\n持仓建议与证据"),
    ]
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "从真实快照到可复核的研究结论", "数据、因子、模型、组合和报告都保留中间文件，任何一步都能单独检查")
    ax = fig.add_axes([0.05, 0.13, 0.90, 0.70])
    ax.set_xlim(0, 3.0)
    ax.set_ylim(0, 2.0)
    ax.axis("off")

    box_w, box_h = 0.84, 0.72
    for index, (number, title, detail) in enumerate(stages):
        row, col = divmod(index, 3)
        x = 0.06 + col * (box_w + 0.09)
        y = 1.10 - row * (box_h + 0.26)
        last = index == 5
        ax.add_patch(
            FancyBboxPatch(
                (x, y), box_w, box_h,
                boxstyle="round,pad=0.012,rounding_size=0.03",
                facecolor="#F5E9D7" if last else "white",
                edgecolor="#E7C99E" if last else GRID,
                linewidth=1.4,
            )
        )
        ax.text(x + 0.05, y + box_h - 0.10, number, fontsize=13, fontweight="bold",
                color=GOLD if last else TEAL, va="center")
        ax.text(x + 0.05, y + box_h - 0.30, title, fontsize=15, fontweight="bold",
                color=INK, va="center")
        ax.text(x + 0.05, y + 0.14, detail, fontsize=10, color=MUTED, va="bottom",
                linespacing=1.6)
        if col < 2:
            ax.add_patch(
                FancyArrowPatch(
                    (x + box_w + 0.012, y + box_h / 2),
                    (x + box_w + 0.078, y + box_h / 2),
                    arrowstyle="-|>", mutation_scale=14, color=cc.COLORS["teal2"]
                    if hasattr(cc, "COLORS") else "#5EAAA3", linewidth=1.6,
                )
            )
    fig.text(
        0.055, 0.095,
        "原始快照 → 因子面板 → 预测分数 → 风险阶梯 → 研究报告：每一步都落地成文件，网页只读同一套快照与模型版本。",
        fontsize=10.5, color=MUTED,
    )
    foot(fig, "来源：项目目录、reports/v2-final-run.json、v2/docs/final-model-validation.md")
    save(fig, "00_workflow")


# --------------------------------------------------------------------------- #
# 01 数据切片
# --------------------------------------------------------------------------- #
def fig_data_slice() -> None:
    df = pd.read_csv(DATA / "daily_sample.csv", keep_default_na=False)
    df["amount_yi"] = df["amount_yi"].map(lambda v: f"{float(v):.2f}")
    df["turnover_pct"] = df["turnover_pct"].map(lambda v: f"{float(v):.2f}")
    for col in ("open", "high", "low", "close"):
        df[col] = df[col].map(lambda v: f"{float(v):,.2f}")
    show = df[["date", "symbol", "name", "industry", "open", "high", "low", "close",
               "amount_yi", "turnover_pct"]]
    columns = ["日期", "代码", "名称", "行业", "开盘", "最高", "最低", "收盘", "成交额(亿)", "换手率(%)"]

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "真实快照的每日行情切片",
         f"快照 {len(df)} 只抽样股票 · 前复权价格 · 单位：元；成交额已由元换算为亿元")
    ax = fig.add_axes([0.04, 0.12, 0.92, 0.71])
    ax.axis("off")
    table = ax.table(
        cellText=show.values.tolist(),
        colLabels=columns,
        cellLoc="center",
        colLoc="center",
        loc="center",
        colWidths=[0.105, 0.075, 0.085, 0.135, 0.085, 0.085, 0.085, 0.085, 0.105, 0.095],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.5)
    table.scale(1.0, 1.55)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_linewidth(0.8)
        if row == 0:
            cell.set_facecolor(TEAL)
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("white" if row % 2 else "#F3F6F4")
            cell.set_text_props(color=INK)
    foot(fig, "来源：v2/docs/reports/ppt-data/daily_sample.csv（真实快照抽样）")
    save(fig, "01_data_slice")


# --------------------------------------------------------------------------- #
# 02 年度数据覆盖
# --------------------------------------------------------------------------- #
def fig_coverage() -> None:
    df = pd.read_csv(DATA / "data_coverage_by_year.csv")
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "数据覆盖逐年提升，2024 年后稳定在 98% 以上",
         "行数看样本规模，因子就绪率看可用性；2022 年因子就绪率低是因为财报 TTM 需要更早的历史")
    grid = fig.add_gridspec(1, 2, left=0.075, right=0.965, top=0.80, bottom=0.16, wspace=0.28)

    ax1 = fig.add_subplot(grid[0, 0])
    ax1.bar(df["year"].astype(str), df["rows"] / 1e4, color=BLUE, width=0.58)
    ax1.set_ylabel("样本行数（万）")
    ax1.set_title("(a) 每年可用行数", loc="left")
    cc.tidy(ax1, axis="y")
    ax1.set_ylim(0, df["rows"].max() / 1e4 * 1.28)
    for x, value in zip(range(len(df)), df["rows"] / 1e4):
        ax1.text(x, value + df["rows"].max() / 1e4 * 0.03, f"{value:.1f}",
                 ha="center", fontsize=9.5, color=INK)

    ax2 = fig.add_subplot(grid[0, 1])
    ratio = df["factor_ready_ratio"] * 100
    ax2.bar(df["year"].astype(str), ratio, color=TEAL, width=0.58)
    ax2.set_ylim(60, 104)
    ax2.set_ylabel("因子就绪率（%）")
    ax2.set_title("(b) 因子就绪率", loc="left")
    cc.tidy(ax2, axis="y")
    for x, value in zip(range(len(df)), ratio):
        ax2.text(x, value + 1.0, f"{value:.1f}%", ha="center", fontsize=9.5, color=INK)
    ax2.axhline(98, color=GOLD, linestyle="--", linewidth=1.2)
    ax2.text(len(df) - 0.45, 98.6, "98%", color=GOLD, fontsize=9, ha="right")

    foot(fig, "来源：v2/docs/reports/ppt-data/data_coverage_by_year.csv")
    save(fig, "02_data_coverage")


# --------------------------------------------------------------------------- #
# 03 因子覆盖
# --------------------------------------------------------------------------- #
def fig_factor_map() -> None:
    df = pd.read_csv(DATA / "model_features.csv")
    group_order = ["量价与流动性", "价值", "质量", "成长", "风险中性", "AI 情绪"]
    palette = {
        "量价与流动性": BLUE,
        "价值": TEAL,
        "质量": "#5EAAA3",
        "成长": GOLD,
        "风险中性": "#8A6E4B",
        "AI 情绪": RED,
    }
    df["group"] = pd.Categorical(df["group"], categories=group_order, ordered=True)
    df = df.sort_values(["group", "coverage"], ascending=[True, False]).reset_index(drop=True)
    coverage = df["coverage"] * 100

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "26 个因子分成六组，覆盖率先看再看稳定性",
         "前五组来自行情与财务，最后一组来自 AI 报告；AI 覆盖率极低，图上按真实值绘制")
    ax = fig.add_axes([0.235, 0.14, 0.555, 0.70])
    y = np.arange(len(df))[::-1]
    colors = [palette[g] for g in df["group"]]
    ax.barh(y, coverage, height=0.62, color=colors)
    ax.set_yticks(y)
    ax.set_yticklabels(df["label_cn"], fontsize=8.6)
    ax.set_xlim(0, 118)
    ax.set_xlabel("覆盖率（%）")
    ax.set_title("(a) 逐因子覆盖率", loc="left")
    cc.tidy(ax, axis="x")
    for yi, value, key in zip(y, coverage, df["feature"]):
        if value < 1:
            ax.text(max(value, 0.2) + 1.5, yi, f"{value:.3f}%", va="center",
                    fontsize=8.5, color=RED)
        else:
            ax.text(value + 1.5, yi, f"{value:.1f}%", va="center", fontsize=8.5, color=MUTED)

    handles = [Line2D([], [], marker="s", linestyle="", markersize=9, color=palette[g]) for g in group_order]
    ax.legend(handles, [f"{g}（{int((df['group'] == g).sum())}）" for g in group_order],
              loc="lower right", fontsize=9, handletextpad=0.5, labelspacing=0.5)

    summary = (
        df.groupby("group", observed=True)["coverage"]
        .median()
        .reindex(group_order)
        * 100
    )
    text_lines = ["组内覆盖率中位数"]
    for g, value in summary.items():
        text_lines.append(f"{g}：{value:.2f}%" if value >= 1 else f"{g}：{value:.3f}%")
    fig.text(0.815, 0.72, "\n".join(text_lines), fontsize=9.5, color=INK, va="top",
             linespacing=1.9)

    foot(fig, "来源：v2/docs/reports/ppt-data/model_features.csv（26 个入模特征）")
    save(fig, "03_factor_map")


# --------------------------------------------------------------------------- #
# 04 AI 报告
# --------------------------------------------------------------------------- #
def fig_ai_report() -> None:
    senti = pd.read_csv(DATA / "ai_sentiment_summary.csv")
    senti = senti.set_index("metric")["value"]
    reach = pd.read_csv(DATA / "ai_bias_reach.csv")
    reach["as_of"] = pd.to_datetime(reach["as_of"])

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "AI 报告只做辅助判断：覆盖低、正例为零",
         f"{int(senti['report_records'])} 份历史报告 · {int(senti['covered_symbols'])} 只股票 · "
         f"{int(senti['cross_sections'])} 个截面；三分类结果作为 0/1 特征进入模型")
    grid = fig.add_gridspec(1, 2, left=0.075, right=0.965, top=0.80, bottom=0.16,
                            wspace=0.30, width_ratios=[1.0, 1.45])

    ax1 = fig.add_subplot(grid[0, 0])
    labels = ["积极", "中性", "消极"]
    values = [senti["positive_records"], senti["neutral_records"], senti["negative_records"]]
    bars = ax1.bar(labels, values, color=[TEAL, GRAY, RED], width=0.55)
    ax1.set_ylabel("记录数")
    ax1.set_title("(a) 三分类结果分布", loc="left")
    ax1.set_ylim(0, max(values) * 1.35)
    cc.tidy(ax1, axis="y")
    for bar, value in zip(bars, values):
        ax1.text(bar.get_x() + bar.get_width() / 2, value + max(values) * 0.04,
                 f"{int(value)}", ha="center", fontsize=11, fontweight="bold", color=INK)

    ax2 = fig.add_subplot(grid[0, 1])
    ax2.plot(reach["as_of"], reach["covered_symbols"], marker="o", color=BLUE, linewidth=2)
    ax2.set_title("(b) 各截面 AI 覆盖股票数", loc="left")
    ax2.set_ylabel("覆盖股票数")
    cc.tidy(ax2, axis="y")
    ax2.set_ylim(0, reach["covered_symbols"].max() * 1.30)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    last = reach.iloc[-1]
    ax2.annotate(
        f"{int(last['covered_symbols'])} 只\n占全市场 {last['covered_symbols'] / 2983 * 100:.2f}%",
        xy=(last["as_of"], last["covered_symbols"]),
        xytext=(-70, 26), textcoords="offset points", fontsize=9, color=MUTED,
        arrowprops=dict(arrowstyle="-", color=GRAY, linewidth=0.8),
    )

    fig.text(0.075, 0.105,
             f"最新截面覆盖率 {senti['latest_coverage'] * 100:.2f}%；历史非零覆盖约 {senti['historic_nonzero_coverage'] * 100:.2f}%，"
             "因此 AI 只作为偏置项，不作为独立收益来源。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：v2/docs/reports/ppt-data/ai_sentiment_summary.csv、ai_bias_reach.csv")
    save(fig, "04_ai_report")


# --------------------------------------------------------------------------- #
# 05 标签协议
# --------------------------------------------------------------------------- #
def fig_label_protocol() -> None:
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "先定义 20 日行业相对收益，再训练模型",
         "标签 = 未来 20 个交易日收益 − 同期行业中位数；训练只用标签完成日之前的数据")
    grid = fig.add_gridspec(1, 2, left=0.07, right=0.965, top=0.80, bottom=0.16,
                            width_ratios=[1.75, 1.0], wspace=0.16)

    ax = fig.add_subplot(grid[0, 0])
    ax.set_xlim(0, 130)
    ax.set_ylim(0, 4.6)
    ax.set_yticks([])
    ax.set_xlabel("交易日")
    ax.set_title("(a) 训练 / 隔离 / 验证的时间切分", loc="left")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)

    spans = [(0, 60, "#E8EFF3", "训练"),
             (60, 80, "#F5E9D7", "embargo 20 日"),
             (80, 120, "#E5F1EE", "验证")]
    for x0, x1, color, label in spans:
        ax.add_patch(Rectangle((x0, 1.4), x1 - x0, 2.0, facecolor=color, edgecolor="none"))
        ax.text((x0 + x1) / 2, 2.4, label, ha="center", va="center", fontsize=12,
                color=INK, fontweight="bold")

    ax.annotate("", xy=(60, 4.5), xytext=(40, 4.5),
                arrowprops=dict(arrowstyle="<->", color=GOLD, linewidth=1.6))
    ax.text(50, 3.85, "标签跨度 20 日", ha="center", fontsize=10, color=GOLD)
    ax.annotate("", xy=(80, 1.7), xytext=(60, 1.7),
                arrowprops=dict(arrowstyle="<->", color="#8A6E4B", linewidth=1.6))
    ax.text(70, 1.0, "禁用区间，避免标签重叠", ha="center", fontsize=10, color="#8A6E4B")
    ax.axvline(60, color=GRAY, linestyle=":", linewidth=1.1)
    ax.axvline(80, color=GRAY, linestyle=":", linewidth=1.1)

    ax2 = fig.add_subplot(grid[0, 1])
    ax2.axis("off")
    rules = [
        ("01", "不做随机打乱", "时间序列必须按日期切分，\n否则同一段行情的标签会\n同时出现在训练和验证里。"),
        ("02", "留出 20 日 embargo", "训练集与验证集之间空出\n20 个交易日，等价于\n一个完整的标签跨度。"),
        ("03", "财务按公告日进入", "ann_date 之前看不到\n这份财报，TTM 口径也\n按公告日滚动。"),
    ]
    for index, (number, title, detail) in enumerate(rules):
        y = 0.86 - index * 0.30
        ax2.text(0.02, y, number, fontsize=12, fontweight="bold", color=TEAL, va="top")
        ax2.text(0.13, y, title, fontsize=12, fontweight="bold", color=INK, va="top")
        ax2.text(0.13, y - 0.055, detail, fontsize=9.5, color=MUTED, va="top", linespacing=1.7)

    foot(fig, "来源：v2/research/pipeline.py、v2/docs/final-model-validation.md")
    save(fig, "05_label_protocol")


# --------------------------------------------------------------------------- #
# 06 历史窗口
# --------------------------------------------------------------------------- #
def fig_history() -> None:
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "更长的历史提供独立窗口，也暴露失效区间",
         "样本量看行数，统计功效看独立窗口：20 日标签下，1,045 个交易日只对应约 47 个理论独立窗口")
    grid = fig.add_gridspec(1, 2, left=0.10, right=0.965, top=0.80, bottom=0.17,
                            wspace=0.35, width_ratios=[1.15, 1.0])

    ax = fig.add_subplot(grid[0, 0])
    labels = ["交易日", "理论独立窗口", "实际非重叠 IC"]
    values = [1045, 47, 26]
    colors = [BLUE, GOLD, RED]
    ypos = [2, 1, 0]
    ax.barh(ypos, values, height=0.5, color=colors)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels)
    ax.set_xscale("log")
    ax.set_xlim(10, 4000)
    ax.set_xlabel("数量（对数刻度）")
    ax.set_title("(a) 样本量与有效样本", loc="left")
    cc.tidy(ax, axis="x")
    for y, value in zip(ypos, values):
        ax.text(value * 1.15, y, f"{value:,}", va="center", fontsize=10, color=INK)
    ax.text(0.98, 0.06, "行数比独立窗口多 40 倍", transform=ax.transAxes,
            ha="right", fontsize=9.5, color=MUTED)

    ax2 = fig.add_subplot(grid[0, 1])
    names = ["正式研究快照", "长历史压力测试"]
    days = [1045, 2500]
    ax2.barh([1, 0], days, height=0.45, color=[TEAL, GRAY])
    ax2.set_yticks([1, 0])
    ax2.set_yticklabels(names)
    ax2.set_xlabel("交易日（约）")
    ax2.set_title("(b) 两套快照各管什么", loc="left")
    ax2.set_xlim(0, 3100)
    cc.tidy(ax2, axis="x")
    for y, value in zip([1, 0], days):
        ax2.text(value + 60, y, f"{value:,}", va="center", fontsize=10, color=INK)
    ax2.text(0.98, 0.12,
             "压力测试只用于检验方法\n是否失效，不参与正式结论",
             transform=ax2.transAxes, ha="right", va="bottom", fontsize=9.5, color=MUTED)

    foot(fig, "来源：reports/v2-final-backtest-lots-50k.json、reports/v2-final-run.json")
    save(fig, "06_history_windows")


# --------------------------------------------------------------------------- #
# 07 变量选择
# --------------------------------------------------------------------------- #
def fig_variable_selection() -> None:
    pairs = [
        ("数据清洗", "去重、非法价格检查\n前复权、按公告日对齐"),
        ("缺失值处理", "覆盖率门槛\n树模型原生处理缺失"),
        ("特征工程", "动量、波动、流动性\n估值、质量、成长"),
        ("变量选择", "先按经济含义分组\n再看覆盖率与稳定性"),
        ("模型训练", "LightGBM 分位数\nP10 / P50 / P90"),
        ("模型评估", "Rank IC、IC IR、胜率\n区间覆盖率"),
        ("时间序列验证", "三折 walk-forward\n20 日 embargo"),
    ]
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "课程方法与本项目做法的对应关系",
         "每一步都能在仓库里找到对应文件；变量选择不用逐步回归，也不每次重新聚类")
    ax = fig.add_axes([0.05, 0.15, 0.90, 0.66])
    ax.axis("off")
    table = ax.table(
        cellText=[[a, b] for a, b in pairs],
        colLabels=["课程内容", "本项目做法"],
        cellLoc="left",
        colLoc="left",
        loc="center",
        colWidths=[0.22, 0.70],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10.5)
    table.scale(1.0, 2.05)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_linewidth(0.8)
        cell.set_text_props(color=INK, va="center")
        if row == 0:
            cell.set_facecolor(TEAL)
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("white" if row % 2 else "#F3F6F4")

    fig.text(0.05, 0.105,
             "为什么固定 26 个特征白名单：因子少、相关性高，逐步回归容易在样本内挑出偶然关系；"
             "重新聚类会让因子含义随窗口漂移，答辩时无法解释。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：v2/docs/reports/05-final-ppt-handoff.md、v2/docs/reports/ppt-data/model_features.csv")
    save(fig, "07_variable_selection")


# --------------------------------------------------------------------------- #
# 08 模型与得分公式
# --------------------------------------------------------------------------- #
def fig_model_formula() -> None:
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "LightGBM 分位数回归 → 稳健合成 → 中性化 → AI 偏置",
         "26 个特征、2,597,004 行训练数据、三折 walk-forward；标签为未来 20 日行业相对收益")
    ax = fig.add_axes([0.05, 0.13, 0.90, 0.71])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")

    def box(x, y, w, h, title, detail, color=TEAL, fill="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                                    boxstyle="round,pad=0.02,rounding_size=0.08",
                                    facecolor=fill, edgecolor=color, linewidth=1.4))
        ax.text(x + w / 2, y + h - 0.32, title, ha="center", va="center",
                fontsize=11.5, fontweight="bold", color=color)
        ax.text(x + w / 2, y + 0.30, detail, ha="center", va="center",
                fontsize=9.2, color=MUTED, linespacing=1.5)

    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                     mutation_scale=13, color=GRAY, linewidth=1.4))

    box(0.10, 2.35, 1.55, 1.25, "26 个特征", "量价 · 价值 · 质量\n成长 · 风险 · AI", color=BLUE)
    box(2.05, 2.35, 2.10, 1.25, "LightGBM", "三输出分位数\nP10 / P50 / P90")
    box(4.60, 2.35, 1.95, 1.25, "稳健合成", "0.35·P50\n+ 0.65·μ")
    box(7.00, 2.35, 1.55, 1.25, "风格中性化", "Beta / 市值\n/ 行业残差", color=GOLD)
    box(8.95, 2.35, 0.95, 1.25, "AI 偏置", "±1.5%", color=RED, fill="#FBEEEC")

    for x0, x1 in ((1.65, 2.05), (4.15, 4.60), (6.55, 7.00), (8.55, 8.95)):
        arrow(x0, 2.97, x1, 2.97)

    ax.text(5.0, 1.45, "score$_i$ = Residual$_{Beta,Size,Industry}$( 0.35·P50$_i$ + 0.65·μ$_i$ )"
                       " + 1.5%·1[positive] − 1.5%·1[negative]",
            ha="center", va="center", fontsize=12.5, color=INK)
    ax.text(5.0, 0.95, "其中 μ$_i$ = (P10$_i$ + P50$_i$ + P90$_i$) / 3",
            ha="center", va="center", fontsize=10.5, color=MUTED)

    ax.text(5.0, 0.45, "分位数损失：min$_f$ Σ ρ$_τ$(y$_i$ − f(x$_i$)),  τ ∈ {0.1, 0.5, 0.9}",
            ha="center", va="center", fontsize=11, color=MUTED)
    foot(fig, "来源：reports/v2-final-run.json（model 段）、v2/docs/final-model-validation.md")
    save(fig, "08_model_formula")


# --------------------------------------------------------------------------- #
# 09 信号验证与校准
# --------------------------------------------------------------------------- #
def fig_validation() -> None:
    run = cc.load("v2-final-run.json")
    metrics = run["metrics"]
    series = pd.Series(metrics["top_series"])
    series.index = pd.to_datetime(series.index)
    series = series.sort_index()
    rolling = series.rolling(20, min_periods=5).mean() * 100

    raw = metrics["calibration"]["raw_coverage"]
    aci = metrics["calibration"]["holdout_coverage"]

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "信号有信息，但强度有限；区间偏窄，用 ACI 校准",
         f"Rank IC {metrics['rank_ic']['ic_mean']:.4f} · IC IR {metrics['rank_ic']['ic_ir']:.2f} · "
         f"胜率 {metrics['rank_ic']['ic_win_rate'] * 100:.2f}%；非重叠 IC 仅 {metrics['independent_ic']['dates']} 个日期")
    grid = fig.add_gridspec(1, 2, left=0.075, right=0.965, top=0.80, bottom=0.17,
                            wspace=0.24, width_ratios=[1.75, 1.0])

    ax = fig.add_subplot(grid[0, 0])
    ax.plot(series.index, series.values * 100, color=BLUE, linewidth=0.7, alpha=0.45,
            label="逐日 Top 组超额")
    ax.plot(rolling.index, rolling.values, color=TEAL, linewidth=2.0, label="20 日均值")
    ax.axhline(0, color=GRAY, linewidth=0.9)
    ax.set_ylabel("相对基准超额（%）")
    ax.set_title("(a) Top 分组的逐日超额与 20 日均值", loc="left")
    cc.tidy(ax, axis="y")
    ax.legend(loc="upper left", ncol=2)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))

    ax2 = fig.add_subplot(grid[0, 1])
    labels = ["P10 突破率", "P90 突破率"]
    raw_vals = [raw["p10_breach"] * 100, raw["p90_breach"] * 100]
    aci_vals = [aci["p10_breach"] * 100, aci["p90_breach"] * 100]
    x = np.arange(len(labels))
    width = 0.34
    ax2.bar(x - width / 2 - 0.01, raw_vals, width, color=RED, label="校准前")
    ax2.bar(x + width / 2 + 0.01, aci_vals, width, color=TEAL, label="ACI 校准后")
    ax2.axhline(10, color=GOLD, linestyle="--", linewidth=1.3)
    ax2.text(-0.45, 9.4, "名义 10%", color=GOLD, fontsize=9, ha="left", va="top")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylim(0, 18)
    ax2.set_ylabel("实际突破率（%）")
    ax2.set_title("(b) 区间校准", loc="left")
    cc.tidy(ax2, axis="y")
    ax2.legend(loc="upper right", ncol=1)
    for xi, value in zip(x - width / 2 - 0.01, raw_vals):
        ax2.text(xi, value + 0.4, f"{value:.2f}", ha="center", fontsize=9, color=INK)
    for xi, value in zip(x + width / 2 + 0.01, aci_vals):
        ax2.text(xi, value + 0.4, f"{value:.2f}", ha="center", fontsize=9, color=INK)

    foot(fig, "来源：reports/v2-final-run.json（metrics.rank_ic / calibration）")
    save(fig, "09_validation")


# --------------------------------------------------------------------------- #
# 09b 组合方法选择
# --------------------------------------------------------------------------- #
def fig_portfolio_choice() -> None:
    payload = cc.load("v2-final-backtest-modes-neutral-50k.json")
    rows = payload["table"]
    modes = ["optimize", "rank"]
    risks = [5.5, 10.0]

    def value(mode, risk, field):
        for row in rows:
            if row["mode"] == mode and abs(float(row["risk"]) - risk) < 1e-9:
                return float(row[field])
        raise KeyError((mode, risk, field))

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "同样输入下，CVaR 线性规划不如排序 + 逆波动",
         "同一份分数缓存、同一个 5 万账户；优化器把估计误差放大，部分参数组合还会留过多现金")
    grid = fig.add_gridspec(1, 2, left=0.08, right=0.965, top=0.80, bottom=0.18,
                            wspace=0.24)

    ax = fig.add_subplot(grid[0, 0])
    x = np.arange(len(risks))
    width = 0.34
    opt = [value("optimize", r, "annual_return") * 100 for r in risks]
    rnk = [value("rank", r, "annual_return") * 100 for r in risks]
    ax.bar(x - width / 2 - 0.01, opt, width, color=RED, label="CVaR 线性规划")
    ax.bar(x + width / 2 + 0.01, rnk, width, color=TEAL, label="排序 + 逆波动")
    ax.axhline(0, color=GRAY, linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([f"风险档 {r:g}" for r in risks])
    ax.set_ylabel("年化收益（%）")
    ax.set_title("(a) 年化收益", loc="left")
    cc.tidy(ax, axis="y")
    ax.legend(loc="lower left")
    for xi, v in zip(x - width / 2 - 0.01, opt):
        ax.text(xi, v - 1.6, f"{v:.1f}%", ha="center", fontsize=9.5, color=RED, va="top")
    for xi, v in zip(x + width / 2 + 0.01, rnk):
        ax.text(xi, v + 0.8, f"{v:.1f}%", ha="center", fontsize=9.5, color=TEAL)

    ax2 = fig.add_subplot(grid[0, 1])
    opt_s = [value("optimize", r, "sharpe") for r in risks]
    rnk_s = [value("rank", r, "sharpe") for r in risks]
    ax2.bar(x - width / 2 - 0.01, opt_s, width, color=RED, label="CVaR 线性规划")
    ax2.bar(x + width / 2 + 0.01, rnk_s, width, color=TEAL, label="排序 + 逆波动")
    ax2.axhline(0, color=GRAY, linewidth=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"风险档 {r:g}" for r in risks])
    ax2.set_ylabel("Sharpe")
    ax2.set_title("(b) Sharpe", loc="left")
    ax2.set_ylim(min(opt_s) * 1.45, max(rnk_s) * 1.35)
    cc.tidy(ax2, axis="y")
    ax2.legend(loc="upper left")
    for xi, v in zip(x - width / 2 - 0.01, opt_s):
        ax2.text(xi, v - 0.06, f"{v:.2f}", ha="center", fontsize=9.5, color=RED, va="top")
    for xi, v in zip(x + width / 2 + 0.01, rnk_s):
        ax2.text(xi, v + 0.04, f"{v:.2f}", ha="center", fontsize=9.5, color=TEAL)

    fig.text(0.08, 0.105,
             "最终组合规则：读分数（收缩+中性化+情绪偏置）→ 排序截取（带换手缓冲）→ 逆波动加权 → "
             "风险预算 → 整手与现金检查。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：reports/v2-final-backtest-modes-neutral-50k.json（同一快照、5 万整手、中性化、46 次调仓）")
    save(fig, "09b_portfolio_choice")


# --------------------------------------------------------------------------- #
# 10 风险阶梯
# --------------------------------------------------------------------------- #
def fig_risk_ladder() -> None:
    df = pd.read_csv(DATA / "risk_ladder.csv")
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "四档风险阶梯：收益、回撤与持仓数一起看",
         "同一套信号，按波动目标、单票上限和现金下限切成四档；8.5 档是汇报主档")
    grid = fig.add_gridspec(1, 2, left=0.08, right=0.965, top=0.80, bottom=0.18,
                            wspace=0.26, width_ratios=[1.25, 1.0])

    labels = [f"{tier}\n{r:g}" for tier, r in zip(df["tier"], df["risk"])]
    ax = fig.add_subplot(grid[0, 0])
    bars = ax.bar(labels, df["annual_return"] * 100, color=[BLUE, "#5EAAA3", TEAL, GOLD], width=0.55)
    ax.axhline(df["benchmark_annual_return"].iloc[0] * 100, color=GRAY, linestyle="--", linewidth=1.2)
    ax.text(len(df) - 0.58, df["benchmark_annual_return"].iloc[0] * 100 + 1.0,
            f"等权基准 {df['benchmark_annual_return'].iloc[0] * 100:.1f}%",
            ha="right", fontsize=9, color=MUTED)
    ax.set_ylabel("年化收益（%，历史模拟）")
    ax.set_title("(a) 年化收益", loc="left")
    ax.set_ylim(0, df["annual_return"].max() * 100 * 1.30)
    cc.tidy(ax, axis="y")
    for bar, value in zip(bars, df["annual_return"] * 100):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1.0, f"{value:.1f}%",
                ha="center", fontsize=9.5, color=INK)

    ax2 = fig.add_subplot(grid[0, 1])
    x = np.arange(len(df))
    ax2.bar(x, df["max_drawdown"] * 100, color=RED, width=0.5)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("最大回撤（%）")
    ax2.set_title("(b) 最大回撤", loc="left")
    ax2.set_ylim(df["max_drawdown"].min() * 100 * 1.30, 0)
    cc.tidy(ax2, axis="y")
    for xi, value in zip(x, df["max_drawdown"] * 100):
        ax2.text(xi, value - 1.2, f"{value:.1f}%", ha="center", fontsize=9.5,
                 color=INK, va="top")

    fig.text(0.08, 0.105,
             "持仓数随档位变化：5.5/7/8.5 档各 8 只，10 档 6 只；换手 4.9–5.4 倍，成本拖累 1.2–1.5%/年。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：v2/docs/reports/ppt-data/risk_ladder.csv")
    save(fig, "10_risk_ladder")


# --------------------------------------------------------------------------- #
# 11 净值曲线
# --------------------------------------------------------------------------- #
def fig_equity() -> None:
    curve = pd.read_csv(DATA / "equity_curve_daily.csv", parse_dates=["date"])
    yearly = pd.read_csv(DATA / "yearly_returns.csv", keep_default_na=False)
    equity = curve["net_value"] * 50_000
    peak = equity.cummax()
    drawdown = (equity / peak - 1) * 100

    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "5 万元、8 只持仓的历史净值与逐年收益",
         "已计入 100 股整手、佣金、印花税与滑点；2026 年截至 11-10，收益为历史样本外模拟")
    grid = fig.add_gridspec(2, 2, left=0.075, right=0.965, top=0.80, bottom=0.15,
                            height_ratios=[1.0, 0.85], hspace=0.45, wspace=0.22)

    ax = fig.add_subplot(grid[0, :])
    ax.plot(curve["date"], equity, color=TEAL, linewidth=2.0)
    ax.set_ylabel("账户权益（元）")
    ax.set_title("(a) 账户净值（扣费后）", loc="left")
    cc.tidy(ax, axis="y")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax.set_ylim(equity.min() * 0.92, equity.max() * 1.13)
    ax.annotate(f"期末 {equity.iloc[-1]:,.0f} 元",
                xy=(curve["date"].iloc[-1], equity.iloc[-1]),
                xytext=(-130, 4), textcoords="offset points", fontsize=9.5, color=TEAL)

    ax2 = fig.add_subplot(grid[1, 0])
    ax2.fill_between(curve["date"], drawdown, 0, color=RED, alpha=0.22)
    ax2.plot(curve["date"], drawdown, color=RED, linewidth=1.0)
    ax2.set_ylabel("回撤（%）")
    ax2.set_title("(b) 回撤", loc="left")
    cc.tidy(ax2, axis="y")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax2.set_ylim(drawdown.min() * 1.12, 2)
    worst = drawdown.min()
    worst_date = curve["date"].iloc[int(drawdown.idxmin())]
    ax2.annotate(f"最深 {worst:.2f}%\n{worst_date:%Y-%m}", xy=(worst_date, worst),
                 xytext=(18, 16), textcoords="offset points", fontsize=9, color=RED,
                 arrowprops=dict(arrowstyle="-", color=RED, linewidth=0.8))

    ax3 = fig.add_subplot(grid[1, 1])
    colors = [TEAL if v > 0 else RED for v in yearly["return"]]
    bars = ax3.bar(yearly["year"], yearly["return"], color=colors, width=0.55)
    ax3.axhline(0, color=GRAY, linewidth=0.9)
    ax3.set_ylabel("年度收益（%）")
    ax3.set_title("(c) 逐年收益", loc="left")
    ax3.set_ylim(min(0, yearly["return"].min() * 1.25), yearly["return"].max() * 1.28)
    cc.tidy(ax3, axis="y")
    for bar, value in zip(bars, yearly["return"]):
        ax3.text(bar.get_x() + bar.get_width() / 2, value + 2.0, f"{value:.1f}%",
                 ha="center", fontsize=9.5, color=INK)

    foot(fig, "来源：v2/docs/reports/ppt-data/equity_curve_daily.csv、yearly_returns.csv")
    save(fig, "11_equity_curve")


# --------------------------------------------------------------------------- #
# 13 十年压力测试
# --------------------------------------------------------------------------- #
def fig_stress() -> None:
    df = pd.read_csv(DATA / "long_horizon_stress_test.csv")
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "十年弱化配置压力测试：方法不是在所有区间都有效",
         "只用于观察长周期是否失效，不参与正式结论；正式回测仍是 1,045 个交易日那套快照")
    ax = fig.add_axes([0.07, 0.19, 0.55, 0.56])
    colors = [BLUE, "#5EAAA3", GRAY]
    bars = ax.bar(df["strategy"], df["annual_return"], color=colors, width=0.5)
    ax.set_ylabel("年化收益（%）")
    ax.set_ylim(0, df["annual_return"].max() * 1.30)
    ax.set_title("(a) 十年年化收益", loc="left")
    cc.tidy(ax, axis="y")
    for bar, row in zip(bars, df.itertuples()):
        ax.text(bar.get_x() + bar.get_width() / 2, row.annual_return + 0.6,
                f"{row.annual_return:.1f}%", ha="center", fontsize=10.5, color=INK)
        ax.text(bar.get_x() + bar.get_width() / 2, 1.0,
                f"Sharpe {row.sharpe:.2f}\n回撤 {row.max_drawdown:.1f}%",
                ha="center", fontsize=9, color="white")

    ax_right = fig.add_axes([0.69, 0.16, 0.27, 0.62])
    ax_right.axis("off")
    ax_right.set_xlim(0, 1)
    ax_right.set_ylim(0, 1)
    ax_right.set_title("(b) 主要局限", loc="left")
    limitations = [
        ("01", "幸存者偏差", "当前可见 2,983 只股票，\n退市股缺失。"),
        ("02", "行业映射回填", "用当前行业分类回溯早期，\n历史分类可能有偏差。"),
        ("03", "执行细节不足", "未完整模拟涨跌停排队、停牌、\n盘中冲击和大额资金容量。"),
        ("04", "AI 覆盖较低", "248 条报告、71 只股票，\n积极样本为 0。"),
        ("05", "持仓数敏感", "8 只年化 43.68%，\n恢复 9 只后降到 25.21%。"),
    ]
    for index, (number, title, detail) in enumerate(limitations):
        y = 0.86 - index * 0.19
        ax_right.text(0.00, y, number, fontsize=10.5, fontweight="bold", color=GOLD, va="top")
        ax_right.text(0.11, y, title, fontsize=11, fontweight="bold", color=INK, va="top")
        ax_right.text(0.11, y - 0.065, detail, fontsize=8.8, color=MUTED,
                        va="top", linespacing=1.45)

    fig.add_artist(Line2D([0.655, 0.655], [0.18, 0.77], color=GRID, linewidth=1.0))

    fig.text(0.07, 0.105,
             "结论：长周期里排序组合 9.5%–19.1%，低于等权基准 28.1%。所以本项目的定位是风险预算与持仓诊断工具，"
             "不是稳定 Alpha 产品。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：v2/docs/reports/ppt-data/long_horizon_stress_test.csv")
    save(fig, "13_stress_test")


# --------------------------------------------------------------------------- #
# 14 仓库结构
# --------------------------------------------------------------------------- #
def fig_repo_map() -> None:
    tree = [
        ("data/", "raw 快照 · derived 因子与情绪（不提交大文件）"),
        ("data_agent/", "采集服务、AI 报告接口、网页前端"),
        ("v2/research/", "features · scoring · backtest · portfolio"),
        ("v2/presentation/", "图表脚本与 manifest"),
        ("tools/", "cost_probe · cost_eval · cost_charts · build_figures"),
        ("reports/", "回测 JSON、成本与敏感性结果"),
        ("tests/", "采集、因子、回测与情绪测试"),
    ]
    fig = plt.figure(figsize=(16, 9), dpi=100)
    head(fig, "仓库结构：换个人接手也能跑起来、能核对",
         "v2 专项 45 项通过；全仓 121 项中 120 项通过、1 项既有日期测试失败")
    ax = fig.add_axes([0.05, 0.16, 0.52, 0.65])
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, len(tree))
    for index, (name, note) in enumerate(tree):
        y = len(tree) - index - 0.5
        ax.add_patch(Rectangle((0.005, y - 0.34), 0.235, 0.68,
                               facecolor="#F3F6F4", edgecolor=GRID, linewidth=0.8))
        ax.text(0.018, y, name, fontsize=11, family="Consolas", color=TEAL,
                fontweight="bold", va="center")
        ax.text(0.26, y, note, fontsize=10.5, color=INK, va="center")

    ax_right = fig.add_axes([0.66, 0.16, 0.29, 0.65])
    ax_right.axis("off")
    ax_right.set_xlim(0, 1)
    ax_right.set_ylim(0, 1)
    ax_right.set_title("验收结论", loc="left")
    checks = [
        ("数据", "0 重复主键，0 非法价格"),
        ("模型", "三折 walk-forward；泄漏检查通过"),
        ("图表", "17 张，文字重叠与越界检查均为 0"),
        ("测试", "121 项：120 通过，1 项既有日期失败"),
        ("复现", "快照、脚本、结果和说明文档齐全"),
    ]
    for index, (label, detail) in enumerate(checks):
        y = 0.82 - index * 0.15
        ax_right.text(0.00, y, "●", fontsize=9, color=GOLD, va="top")
        ax_right.text(0.08, y, label, fontsize=11, fontweight="bold", color=TEAL, va="top")
        ax_right.text(0.08, y - 0.055, detail, fontsize=9.3, color=INK, va="top")
    ax_right.text(0.00, 0.03, "欢迎提问与交流", fontsize=15, fontweight="bold", color=GOLD)
    fig.add_artist(Line2D([0.615, 0.615], [0.18, 0.77], color=GRID, linewidth=1.0))

    fig.text(0.07, 0.105,
             "验收要点：pip install -r requirements.txt → pytest → python v2/cli.py run → 网页打开 v2 页面；"
             "所有图表用 python tools/build_figures.py 重生成。",
             fontsize=10, color=MUTED)
    foot(fig, "来源：仓库目录、v2/README.md")
    save(fig, "14_repo_map")


# --------------------------------------------------------------------------- #
# 入口
# --------------------------------------------------------------------------- #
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


def cost_figures() -> None:
    cc.save = save  # 让成本图也走同一套检查
    cc.fig_cost_tradeoff(cc.load("cost-benefit.json"))
    cc.fig_cost_sensitivity(cc.load("cost-sensitivity.json"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="只出匹配前缀的图，逗号分隔")
    args = parser.parse_args()
    wanted = [item.strip() for item in args.only.split(",") if item.strip()]

    for prefix, func in ALL:
        if wanted and not any(prefix.startswith(w) for w in wanted):
            continue
        func()
    if not wanted or any(w in ("12", "cost") for w in wanted):
        cost_figures()

    total = 0
    print("\n版面检查")
    for stem in sorted(ISSUES):
        problems = ISSUES[stem]
        total += len(problems)
        flag = "OK" if not problems else f"{len(problems)} 处"
        print(f"  {stem:26s} {flag}")
        for problem in problems[:8]:
            print(f"      - {problem}")
    print(f"\n共 {len(ISSUES)} 张图，{total} 处版面问题")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
