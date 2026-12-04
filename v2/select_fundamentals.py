"""基本面变量选择：在价量 + 基本面合并候选上做 IC 与相关性分析。

产出：
1. 每个特征的 20 日 Rank IC、ICIR、覆盖率；
2. 两两截面相关系数（按日平均）；
3. 贪心选择结果：|IC| 优先、与已选特征相关性 < 阈值的子集。

用法：
    python v2/select_fundamentals.py RAW-20261121-182536-31BABE --horizon 20 --corr-cap 0.6 --max-k 14
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "v2"))

from research import features as features_mod  # noqa: E402
from research import fundamentals as fundamentals_mod  # noqa: E402
from research import panel as panel_mod  # noqa: E402
from research import pipeline as pipeline_mod  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--horizon", type=int, default=20)
    parser.add_argument("--corr-cap", type=float, default=0.6)
    parser.add_argument("--max-k", type=int, default=14)
    args = parser.parse_args(argv)

    panels = panel_mod.load_snapshot(args.run_id)
    pipeline_mod.apply_industry_map(panels, pipeline_mod.load_industry_map())
    industry = panel_mod.industry_proxy(panels)

    raw = features_mod.build_features(
        panels.close, panels.amount, panels.volume, panels.turnover,
        open_price=panels.open, change_pct=panels.change_pct, industry=industry,
    )
    fund = fundamentals_mod.load_fundamental_factors(args.run_id)
    raw.update(fund)
    if not fund:
        print("未找到基本面因子面板（请先采集基本面并构建因子面板）", file=sys.stderr)
        return 1

    size = features_mod.size_proxy(panels.amount)
    stock_pool = features_mod.eligible_features(args.horizon, len(panels.dates))
    fund_pool = [n for n in fundamentals_mod.FUNDAMENTAL_CANDIDATES if n in fund]
    combined, _ = features_mod.drop_constant(raw, stock_pool + fund_pool, lookback=250, min_unique=2)

    # 中性化（与建模一致）
    neutral = {
        name: features_mod.neutralize(raw[name], industry, size) for name in combined
    }

    # 20 日 Rank IC
    summary = features_mod.factor_ic_summary(neutral, panels.close, horizon=args.horizon)

    # 截面相关系数（按日平均，降采样到每 5 日）
    names = sorted(neutral)
    frames = [neutral[n] for n in names]
    common_dates = sorted(set.intersection(*(set(f.index) for f in frames)))
    common_dates = common_dates[::5]
    corr = np.zeros((len(names), len(names)))
    for i, j in [(i, j) for i in range(len(names)) for j in range(i, len(names))]:
        if i == j:
            corr[i, j] = 1.0
            continue
        vals = []
        for d in common_dates:
            a = neutral[names[i]].loc[d]
            b = neutral[names[j]].loc[d]
            mask = a.notna() & b.notna()
            if mask.sum() >= 30:
                vals.append(a[mask].corr(b[mask], method="spearman"))
        corr[i, j] = corr[j, i] = float(np.nanmean(vals)) if vals else np.nan

    corr_df = pd.DataFrame(corr, index=names, columns=names)

    # 贪心选择
    ic_abs = summary.set_index("name")["ic_mean"].abs()
    selected: list[str] = []
    for name in ic_abs.sort_values(ascending=False).index:
        if len(selected) >= args.max_k:
            break
        if name not in names:
            continue
        if any(abs(corr_df.loc[name, s]) > args.corr_cap for s in selected):
            continue
        selected.append(name)

    print("== 特征 IC（20 日）==")
    print(summary.sort_values("ic_mean", key=abs, ascending=False).to_string(index=False))
    print()
    print("== 两两截面相关（>0.5 的强相关对）==")
    pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            c = corr_df.iloc[i, j]
            if np.isfinite(c) and abs(c) > 0.5:
                pairs.append((names[i], names[j], round(c, 2)))
    for a, b, c in sorted(pairs, key=lambda x: -abs(x[2])):
        print(f"  {a:24} ~ {b:24} r={c}")
    print()
    print("== 贪心选择（|IC| 优先，corr <", args.corr_cap, "）==")
    print(", ".join(selected))
    print()
    print("价量:", [n for n in selected if n in features_mod.WHITELIST])
    print("基本面:", [n for n in selected if n in fundamentals_mod.FUNDAMENTAL_CANDIDATES])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
