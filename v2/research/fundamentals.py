"""基本面因子加载：读取协作者因子面板的 Hive 分区 parquet。

设计：v2 只读不写，复用 data_agent.factor_panel 已经做好的"公告日对齐"因子，
把它转成与价量特征一致的宽表（index=date, columns=symbol），再交给同一套
中性化 / 去常量 / 变量选择流程。

因子值均为截面比率（EP、ROE 等），无需再按规模中性化 ln(市值)——
规模已由 pipeline 的 size_proxy 统一处理。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

# 基本面候选：估值 / 质量 / 成长 / 杠杆 / 分红。ln_cap 不纳入（规模已由中性化处理）。
FUNDAMENTAL_CANDIDATES: tuple[str, ...] = (
    "ep_ttm",          # 盈利收益率 = 净利 TTM / 总市值
    "bp_ttm",          # 账面市值比 = 净资产 / 总市值
    "sp_ttm",          # 营收市值比 = 营收 TTM / 总市值
    "cfp_ttm",         # 现金流市值比 = 经营现金流 TTM / 总市值
    "div_yield",       # 股息率
    "roe_ttm",         # 净资产收益率 TTM
    "roa_ttm",         # 总资产收益率 TTM
    "gross_margin",    # 毛利率 TTM
    "net_margin",      # 净利率 TTM
    "ocf_ni_ratio",    # 经营现金流 / 净利
    "ni_growth_q",     # 净利润同比
    "rev_growth_q",    # 营收同比
    "leverage",        # 杠杆率 = 总负债 / 总资产
)

# 变量选择结果（20 日 Rank IC + 截面相关性，见 select_fundamentals.py）：
# 每族留一个 IC 正、彼此低相关的代表：
#   价值 bp_ttm(+0.041，全族最高)  现金流 cfp_ttm(+0.022)
#   成长 rev_growth_q(+0.024)      质量 gross_margin(+0.012)
# 剔除：ep（与 roe/roa/net_margin 相关 0.65–0.68，且 IC 低于 bp）、
#       sp（与 bp 相关 0.59）、div_yield（与 ep 相关 0.59）、leverage（IC 为负）。
FUNDAMENTAL_DEFAULT: tuple[str, ...] = (
    "bp_ttm", "cfp_ttm", "rev_growth_q", "gross_margin",
)


def factor_panel_dir(run_id: str, derived_dir: str | Path | None = None) -> Path:
    base = Path(derived_dir) if derived_dir else ROOT / "data" / "derived"
    return base / str(run_id) / "factors" / "factor_panel"


def load_fundamental_factors(
    run_id: str,
    derived_dir: str | Path | None = None,
    names: tuple[str, ...] = FUNDAMENTAL_CANDIDATES,
) -> dict[str, pd.DataFrame]:
    """读取因子面板，返回 {因子名: 宽表(index=date, columns=symbol)}。

    没有因子面板时返回空字典（pipeline 会自动退回纯价量）。
    """
    panel_dir = factor_panel_dir(run_id, derived_dir)
    if not panel_dir.exists():
        return {}

    frame = pd.read_parquet(panel_dir, columns=["date", "symbol", *names])
    if frame.empty:
        return {}

    frame["date"] = pd.to_datetime(frame["date"])
    frame["symbol"] = frame["symbol"].astype(str).str.zfill(6)

    out: dict[str, pd.DataFrame] = {}
    for name in names:
        if name not in frame.columns:
            continue
        wide = frame.pivot_table(
            index="date", columns="symbol", values=name, aggfunc="first"
        )
        wide = wide.astype("float32")
        out[name] = wide
    return out
