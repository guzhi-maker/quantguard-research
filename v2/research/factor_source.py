"""读取成员 C 要求的标准 24 因子面板（data/derived/<run_id>/factors/factors.duckdb）。

因子面板由 ``tools/build_factor_panel.py`` 独立构建，口径为：

- 行情：前复权；
- 财务：单季数据按公告日（ann_date）对齐，TTM 滚动 12 个月；
- 标签：不含未来函数，财报在公告日之后才进入因子。

本模块只读，不写任何数据；缺文件时返回空字典，让流水线退回价量特征。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from config.settings import DATA_DIR

VALUE_FACTORS = ("ep_ttm", "bp_ttm", "sp_ttm", "cfp_ttm", "div_yield")
QUALITY_FACTORS = ("roe_ttm", "roa_ttm", "gross_margin", "net_margin", "ocf_ni_ratio")
GROWTH_FACTORS = ("ni_growth_q", "rev_growth_q")
PRICE_FACTORS = ("mom_20d", "vol_20d", "turn_20d", "rs_20d")
RISK_FACTORS = ("ln_cap", "beta_20d", "residual_vol", "leverage")

FUNDAMENTAL_FACTORS = VALUE_FACTORS + QUALITY_FACTORS + GROWTH_FACTORS
STYLE_FACTORS = ("beta_20d", "ln_cap")
MODEL_FACTORS = FUNDAMENTAL_FACTORS + ("leverage", "residual_vol")
PANEL_FACTORS = FUNDAMENTAL_FACTORS + RISK_FACTORS

MIN_FACTOR_COVERAGE = 0.35


def factor_db_path(run_id: str, derived_dir: Path | None = None) -> Path:
    root = Path(derived_dir) if derived_dir else DATA_DIR / "derived"
    return root / run_id / "factors" / "factors.duckdb"


def available(run_id: str, derived_dir: Path | None = None) -> bool:
    return factor_db_path(run_id, derived_dir).exists()


def _connect(path: Path):
    import duckdb

    return duckdb.connect(str(path), read_only=True)


def load_wide(
    run_id: str,
    columns: tuple[str, ...] = PANEL_FACTORS,
    derived_dir: Path | None = None,
    symbols: list[str] | None = None,
    dates: pd.DatetimeIndex | None = None,
) -> tuple[dict[str, pd.DataFrame], dict]:
    """把长表因子转成 name -> 宽表（index=日期, columns=代码）。"""
    path = factor_db_path(run_id, derived_dir)
    if not path.exists():
        return {}, {"status": "missing", "path": str(path), "factors": {}}

    frames: dict[str, pd.DataFrame] = {}
    coverage: dict[str, float] = {}
    rows = 0
    connection = _connect(path)
    try:
        table = connection.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'factor_panel'"
        ).fetchone()
        if not table or not table[0]:
            return {}, {"status": "missing_table", "path": str(path), "factors": {}}
        for name in columns:
            try:
                frame = connection.execute(
                    f'SELECT date, symbol, "{name}" AS value FROM factor_panel'
                ).df()
            except Exception as exc:  # noqa: BLE001
                coverage[name] = 0.0
                continue
            if frame.empty:
                continue
            frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
            frame["symbol"] = frame["symbol"].astype(str).str.zfill(6)
            frame = frame.dropna(subset=["date", "value"])
            if symbols is not None:
                frame = frame[frame["symbol"].isin(set(symbols))]
            if dates is not None:
                frame = frame[frame["date"].isin(set(pd.DatetimeIndex(dates)))]
            if frame.empty:
                coverage[name] = 0.0
                continue
            wide = frame.pivot(index="date", columns="symbol", values="value").sort_index()
            frames[name] = wide
            coverage[name] = float(wide.notna().to_numpy().mean())
            rows = max(rows, len(frame))
    finally:
        connection.close()

    kept = {name: frame for name, frame in frames.items() if coverage.get(name, 0.0) >= MIN_FACTOR_COVERAGE}
    stats = {
        "status": "ok",
        "path": str(path),
        "rows": int(rows),
        "factors": {name: round(coverage.get(name, 0.0), 4) for name in columns},
        "kept": sorted(kept),
        "dropped": sorted(set(columns) - set(kept)),
        "min_coverage": MIN_FACTOR_COVERAGE,
    }
    return kept, stats


def align_to(
    frames: dict[str, pd.DataFrame],
    index: pd.DatetimeIndex,
    columns: pd.Index,
) -> dict[str, pd.DataFrame]:
    """把因子宽表对齐到行情面板的日期与股票池。"""
    return {
        name: frame.reindex(index=index, columns=columns)
        for name, frame in frames.items()
    }
