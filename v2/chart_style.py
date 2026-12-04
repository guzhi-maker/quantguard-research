"""Shared native matplotlib styling for the v2 report figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

INK = "#17211f"
MUTED = "#5f6b68"
GRID = "#dfe5e2"
TEAL = "#0f766e"
TEAL_LIGHT = "#78aaa3"
RED = "#bf3f38"
GOLD = "#c17a24"
BLUE = "#4d6f86"
GRAY = "#9aa6a2"


def configure() -> None:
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
            "svg.fonttype": "none",
        }
    )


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
    for patch in ax.patches:
        box = patch.get_window_extent(renderer)
        overlap_x = min(box.x1, legend_box.x1) - max(box.x0, legend_box.x0)
        overlap_y = min(box.y1, legend_box.y1) - max(box.y0, legend_box.y0)
        if overlap_x > 3 and overlap_y > 3:
            return ["legend overlaps bar or patch"]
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
            return ["legend overlaps line data"]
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
            return ["legend overlaps scatter data"]
    return []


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

    boxes = [(text.get_text().strip(), text.get_window_extent(renderer)) for text in items]
    unique = {}
    for label, box in boxes:
        signature = (label, round(box.x0, 1), round(box.y0, 1), round(box.x1, 1), round(box.y1, 1))
        unique[signature] = (label, box)
    boxes = list(unique.values())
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


def save(fig, path: Path, issues: dict[str, list[str]]) -> None:
    if not getattr(fig, "_native_manual_layout", False):
        fig.tight_layout(pad=0.8)
    issues[path.name] = layout_issues(fig)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="png", dpi=220, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def print_check(issues: dict[str, list[str]]) -> int:
    total = 0
    print("layout check")
    for name in sorted(issues):
        problems = issues[name]
        total += len(problems)
        print(f"  {name:30s} {'OK' if not problems else f'{len(problems)} issue(s)'}")
        for problem in problems[:8]:
            print(f"      - {problem}")
    print(f"\n{len(issues)} figures, {total} layout issue(s)")
    return 1 if total else 0
